"""Evaluate distribution changes per service on pinned RCAEval metric files."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import time
from urllib.request import urlopen

import numpy as np
import pyarrow.parquet as pq

REPO = "https://huggingface.co/datasets/phamquiluan/RCAEval"
OFFSETS = (-60, 0, 60)


def download(url):
    for attempt in range(5):
        try:
            with urlopen(url, timeout=90) as response:
                return response.read()
        except OSError:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def download_case(item, base, cache):
    destination = cache / (item["case"] + ".parquet")
    if not destination.exists():
        payload = download(f"{base}/{item['case']}/metrics.parquet")
        temporary = destination.with_suffix(".tmp")
        temporary.write_bytes(payload)
        temporary.replace(destination)
    return destination


def distances(before, after):
    """Empirical KS distance and dimensionless absolute change in median."""
    before = np.sort(before[np.isfinite(before)])
    after = np.sort(after[np.isfinite(after)])
    if min(len(before), len(after)) < 3:
        return None
    if before[0] == before[-1] == after[0] == after[-1]:
        return 0., 0.
    grid = np.unique(np.concatenate((before, after)))
    ks = np.abs(np.searchsorted(before, grid, side="right") / len(before) -
                np.searchsorted(after, grid, side="right") / len(after)).max()
    m1, m2 = np.median(before), np.median(after)
    relative = abs(m2-m1) / max(abs(m1), abs(m2), 1e-12)
    return float(ks), float(relative)


def rank(scores, label):
    score = scores.get(label, 0)
    return int(sum(v >= score for v in scores.values())) if score > 0 else None


def analyze(table, boundary):
    timestamp = table["time"].to_numpy()
    before = (timestamp >= boundary - 300) & (timestamp < boundary)
    after = (timestamp >= boundary) & (timestamp < boundary + 300)
    scores = defaultdict(dict)
    skipped = []
    schema = defaultdict(list)
    for name in table.column_names:
        if name == "time":
            continue
        service, split, metric = name.partition("_")
        if not split or not metric:
            skipped.append(name)
            continue
        schema[service].append(metric)
        v = table[name].to_numpy()
        d = distances(v[before], v[after])
        if d is not None:
            scores[service][metric] = d
    channels = {method: {} for method in ("max_ks", "top3_mean_ks", "max_median_change")}
    evidence = {}
    for service, metrics in scores.items():
        by_ks = sorted(metrics, key=lambda m: (-metrics[m][0], m))
        evidence[service] = [by_ks[0], round(metrics[by_ks[0]][0], 5), len(metrics)]
        channels["max_ks"][service] = metrics[by_ks[0]][0]
        channels["top3_mean_ks"][service] = np.mean([metrics[m][0] for m in by_ks[:3]])
        channels["max_median_change"][service] = max(d[1] for d in metrics.values())
    return channels, evidence, dict(schema), skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset")
    parser.add_argument("revision")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    base = f"{REPO}/resolve/{args.revision}"
    index = pq.read_table(io.BytesIO(download(f"{base}/cases.parquet"))).to_pylist()
    cases = [r for r in index if r["dataset"] == args.dataset]
    expected = {"RE1": 125, "RE2": 90, "RE3": 30}[args.dataset[:3]]
    if len(cases) != expected or len({c["case"] for c in cases}) != expected:
        raise ValueError(f"Unexpected cohort size for {args.dataset}: {len(cases)}")
    args.cache = args.cache / args.revision
    args.cache.mkdir(parents=True, exist_ok=True)
    args.out.mkdir(parents=True, exist_ok=True)
    rows = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for case, path in zip(cases, pool.map(lambda r: download_case(r, base, args.cache), cases)):
            table = pq.read_table(path)
            label = case["root_cause_service"]
            prior = Counter(r["root_cause_service"] for r in cases if r["fault"] != case["fault"])
            for offset in OFFSETS:
                channels, evidence, schema, skipped = analyze(table, case["inject_time"] + offset)
                channels["service_frequency_other_faults"] = prior
                rows.append({"case": case["case"], "offset": offset, "label": label,
                             "fault": case["fault"], "services_with_metrics": len(evidence),
                             "label_has_metrics": label in evidence, "evidence": evidence,
                             "scores": channels, "schema": schema, "unparsed": skipped,
                             "ranks": {m: rank(s, label) for m,s in channels.items()}})
            if len(rows) % 30 == 0:
                print(f"{args.dataset} processed {len(rows)//3}/{expected}", flush=True)
    summary = {}
    for offset in OFFSETS:
        sample = [r for r in rows if r["offset"] == offset]
        summary[offset] = {m: [sum(0 < (r["ranks"][m] or 9999) <= k for r in sample) for k in (1,3)]
                           for m in rows[0]["ranks"]}
        summary[offset]["label_observed"] = sum(r["label_has_metrics"] for r in sample)
    output = {"revision": args.revision, "dataset": args.dataset, "cases": len(cases),
              "sha256_inputs": {c["case"]: hashlib.sha256((args.cache / (c["case"]+".parquet")).read_bytes()).hexdigest() for c in cases},
              "summary_top1_top3": summary, "rows": rows}
    (args.out / (args.dataset+".json")).write_text(json.dumps(output, separators=(",",":")))
    print("RCA_METRICS_RESULT", json.dumps({"dataset": args.dataset, "n":len(cases), "summary":summary}))


if __name__ == "__main__":
    main()
