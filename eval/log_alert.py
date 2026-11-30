"""Chronological log alert and localization. No injection timestamp enters detection."""

import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics

import pyarrow.parquet as pq

from eval.log_mix import site, rank
from eval.lifecycle import START

STEP = 30
REFERENCE = 240
RECENT = 60
EARLY_CALIBRATION = 480


def update(counter, delta, sign):
    for k, v in delta.items():
        counter[k] += sign * v
        if not counter[k]:
            del counter[k]


def compare(ref, cur):
    parent = Counter()
    child = Counter()
    for (s, k), n in ref.items():
        parent[s] += n
    for (s, k), n in cur.items():
        child[s] += n
    vol = {}
    mix = {}
    evidence = {}
    for s in parent.keys() | child.keys():
        n, m = child[s], parent[s]
        if n + m >= 20:
            vol[s] = abs(n - m / 4) / math.sqrt(max(1, n + m / 16))
    for s, k in sorted(ref.keys() | cur.keys()):
        b, a = ref[s, k], cur[s, k]
        m, n = parent[s], child[s]
        if min(m / 4, n) < 10 or a + b < 5:
            continue
        p = (a + b) / (m + n)
        if p in (0, 1):
            continue
        z = abs(a / n - b / m) / math.sqrt(p * (1 - p) * (1 / m + 1 / n))
        if z > mix.get(s, 0):
            mix[s] = z
            evidence[s] = [hashlib.sha256(k.encode()).hexdigest()[:16], b, m, a, n]
    return {"volume": vol, "mix": mix}, evidence


def snapshot(path):
    table = pq.read_table(path, columns=["timestamp", "container_name", "message"])
    start = int(min(table["timestamp"].to_pylist()) // STEP + 1) * STEP
    end = int(max(table["timestamp"].to_pylist()) // STEP) * STEP
    bins = [Counter() for _ in range((end - start) // STEP)]
    boot = [Counter() for _ in bins]
    cache = {}
    for ts, s, msg in zip(*(table[c].to_pylist() for c in table.column_names)):
        if not s or ts < start or ts >= end:
            continue
        msg = msg or ""
        if msg not in cache:
            cache[msg] = (site(msg), bool(START.search(msg.split("\n", 1)[0])))
        k, b = cache[msg]
        i = (ts - start) // STEP
        bins[i][s, k] += 1
        if b:
            boot[i][s] += 1
    ref, cur = Counter(), Counter()
    ref_steps = REFERENCE // STEP
    cur_steps = RECENT // STEP
    total = ref_steps + cur_steps
    for b in bins[:ref_steps]:
        ref.update(b)
    for b in bins[ref_steps:total]:
        cur.update(b)
    out = []
    for i in range(total, len(bins) + 1):
        finish = start + i * STEP
        scores, evidence = compare(ref, cur)
        recent_starts = sum(boot[i - cur_steps : i], Counter())
        out.append(
            {
                "end": finish,
                "age": i * STEP,
                "scores": scores,
                "recent_starts": dict(recent_starts),
                "evidence": evidence,
            }
        )
        if i < len(bins):
            update(ref, bins[i - total], -1)
            ref.update(bins[i - cur_steps])
            update(cur, bins[i - cur_steps], -1)
            cur.update(bins[i])
    return out


def thresholds(training, quantile):
    cuts = {}
    for name in ("mix", "volume"):
        sample = []
        for r in training:
            early = [w for w in r["points"] if w["age"] <= EARLY_CALIBRATION]
            sample.extend(max(w["scores"][name].values(), default=0) for w in early)
        cuts[name] = sorted(sample)[max(0, math.ceil(quantile * len(sample)) - 1)]
    return cuts


def alert(points, cuts, method, persist):
    previous = {}
    for w in points:
        if w["age"] <= EARLY_CALIBRATION:
            continue
        names = ("mix", "volume") if method == "either" else (method,)
        services = set().union(*(w["scores"][name] for name in names))
        scored = {
            s: max(w["scores"][m].get(s, 0) / max(cuts[m], 1e-10) for m in names)
            for s in services
        }
        active = {s: v for s, v in scored.items() if v > 1}
        confirmed = {s: v for s, v in active.items() if not persist or s in previous}
        if confirmed:
            return w, scored, confirmed
        previous = active
    return None


def classify(result, cut, target):
    if not result:
        return {"outcome": "no_alert"}
    w, scores, confirmed = result
    delay = w["end"] - cut
    order = sorted(confirmed, key=lambda s: (-confirmed[s], s))
    leader = order[0]
    # Package just counts and the opaque template digest. Does not expose log payloads.
    packet = {
        "timestamp": w["end"],
        "candidate": leader,
        "relative_strength": round(confirmed[leader], 3),
        "recent_process_start_lines": w["recent_starts"].get(leader, 0),
        "mix_evidence": w["evidence"].get(leader),
    }
    return {
        "delay": delay,
        "outcome": "early" if delay < 0 else "in_window" if delay <= 300 else "late",
        "rank": rank(confirmed, target),
        "candidate_count": len(confirmed),
        "packet_bytes": len(json.dumps(packet, separators=(",", ":")).encode()),
        "packet": packet,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = []
    for c in csv.DictReader(open(args.data / "cases.csv")):
        points = snapshot(args.data / c["case"] / "logs.parquet")
        raw.append(
            {
                "case": c["case"],
                "dataset": c["dataset"],
                "label": c["root_cause_service"],
                "fault": c["fault"],
                "cut": int(c["inject_time"]),
                "points": points,
            }
        )
    rows = []
    for r in raw:
        # Only other recordings' first eight minutes are used. Incident labels and
        # injection times play no role in the choice of threshold or alert.
        train = [c for c in raw if c is not r and c["dataset"] == r["dataset"]]
        cuts = thresholds(train, 0.99)
        record = {k: r[k] for k in ("case", "dataset", "label", "fault")}
        record["thresholds"] = cuts
        record["results"] = {}
        for method in ("mix", "volume", "either"):
            for persist in (False, True):
                ret = alert(r["points"], cuts, method, persist)
                record["results"][f"{method}/{int(persist)}"] = classify(
                    ret, r["cut"], r["label"]
                )
        rows.append(record)
    summary = {}
    for ds in sorted({r["dataset"] for r in rows}):
        cases = [r for r in rows if r["dataset"] == ds]
        summary[ds] = {}
        for m in cases[0]["results"]:
            outcomes = [r["results"][m] for r in cases]
            timely = [o for o in outcomes if o["outcome"] == "in_window"]
            z = dict(Counter(o["outcome"] for o in outcomes))
            z.update(
                timely_top1=sum(o["rank"] == 1 for o in timely),
                timely_top3=sum(0 < (o["rank"] or 0) <= 3 for o in timely),
                median_delay=statistics.median([o["delay"] for o in timely])
                if timely
                else None,
            )
            summary[ds][m] = z
    args.output.write_text(
        json.dumps({"summary": summary, "cases": rows}, sort_keys=True, indent=2)
    )
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
