"""Delete each observable container exhaustively before consulting the injected label."""
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

from fit_audit import ROOT, sign, table

METHODS = ("logs", "all", "scope", "words")
SIDES = ("before", "after", "both")
DEST = ROOT / "service-quality"


def replay(root, proto):
    import duckdb
    from stack_marker import PINS
    for name, pin in {**PINS, "stress.py": "c5aa81b512b5f15fb81ec1b5dd36121397a31b87f3547132835b115a8bce460a"}.items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == pin
    assert hashlib.sha256(proto.read_bytes()).hexdigest() == "b1f2fa42c0a9305211bf51fba7d8b5832cd3defd7b8855c327ebd5b1f0f86884"
    sys.path.insert(0, str(root.resolve()))
    from stress import evidence
    from eval.rca_rank import SIGNALS, profiles, log_scores, rank_bounds, fuse
    from eval.rca_flow_projection import graph_scores
    rpc = {}
    for line in proto.read_text().splitlines():
        if line.startswith("service "):
            service = line.split()[1].lower()
        match = re.match(r"\s*rpc\s+(\w+)", line)
        if match:
            name = match[1]
            rpc[name] = service, {w.lower() for w in re.findall("[A-Z][a-z]+", name)}
    db = duckdb.connect(config={"threads": 1})
    times = dict(db.execute('SELECT "case", inject_time FROM read_parquet(?)',
                            [str(root / next(x for x in PINS if x.endswith(".parquet")))]).fetchall())
    cat = json.loads((root / "cat.json").read_text())
    entries = json.loads((root / "ob.json").read_text())
    assert len(entries) == 30
    for entry in entries:
        k = entry["case"]
        path = root / (k + ".parquet")
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["input_sha256"]
        t = times[k]
        data = db.execute("""SELECT timestamp>=?,container_name,coalesce(message,''),count(*)
            FROM read_parquet(?) WHERE timestamp>=? AND timestamp<? GROUP BY ALL ORDER BY ALL""",
                          [t, str(path), t-300, t+300]).fetchall()
        containers = sorted({s for _, s, _, _ in data})
        assert len(containers) == 10
        for side, missing in [("full", "")] + [(mode, s) for mode in SIDES for s in containers]:
            windows = [[], []]
            for post, s, msg, n in data:
                if missing == s and side in ("both", "after" if post else "before"):
                    continue
                windows[post].append((s, msg, n))
            raw = log_scores(profiles(*windows))
            flat, scope, _ = graph_scores(cat, *windows)
            words = evidence(*windows, rpc)
            if side == "full":
                assert flat == entry["all_rpc"] and scope == entry["scoped_rpc"]
                assert {a: {s: v for s, v in vs.items() if v > 0} for a, vs in raw.items()} == entry["logs"]
            direct = [raw[a] for a in SIGNALS]
            scores = dict(logs=fuse(direct), all=fuse(direct + [flat]), scope=fuse(direct + [scope]),
                          words=fuse(direct + [words]))
            label = entry["label"]
            assert label in containers
            ranks = {a: (rank_bounds(scores[a], label) or (0, 0))[1] for a in METHODS}
            yield dict(case=k, scenario=k.rsplit("_", 1)[0], side=side, hidden=missing,
                       target=int(missing == label), before=sum(x[2] for x in windows[0]),
                       after=sum(x[2] for x in windows[1]), **ranks)
    db.close()


def summarize(rows):
    full = {r["case"]: r for r in rows if r["side"] == "full"}
    prior = {r["case"]: r for r in table(ROOT / "service-cuts41/ranks.csv")
             if r["mode"] == "observed" and r["seconds"] == "300"}
    assert len(rows) == 930 and len(full) == 30 and full.keys() == prior.keys()
    assert len({(r["case"], r["side"], r["hidden"]) for r in rows}) == len(rows)
    assert len({r["scenario"] for r in rows}) == 10
    for k, r in full.items():
        assert all(r[c] == prior[k][c] for c in (*METHODS, "before", "after"))
    for mode in ("full", *SIDES):
        all_rows = [r for r in rows if r["side"] == mode]
        for group in (("all",) if mode == "full" else ("all", "target", "other")):
            part = [r for r in all_rows if group == "all" or (group == "target") == bool(int(r["target"]))]
            count = 1 if mode == "full" or group == "target" else (10 if group == "all" else 9)
            assert Counter(r["case"] for r in part) == Counter({k: count for k in full})
            for method in METHODS:
                up = down = changed = hits = 0
                rr = 0
                delta = Counter()
                for r in part:
                    k = r["case"]
                    a, b = int(full[k][method]), int(r[method])
                    hits += b == 1
                    up += b == 1 and a != 1
                    down += b != 1 and a == 1
                    changed += a != b
                    rr += 1 / b if b else 0
                    delta[r["scenario"]] += (b == 1) - (a == 1)
                yield dict(side=mode, excluded=group, model=method, runs=30, masks_per_run=count,
                           top1=hits, total=len(part), mrr=rr / len(part), gains=up, losses=down,
                           ranks_changed=changed, p_scenario=sign(delta),
                           vs_scope=sum(r[method] != r["scope"] for r in part))


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) in (1, 3)
    results = (list(summarize(table(DEST / "loss43.csv"))) if len(sys.argv) == 1
               else replay(*map(Path, sys.argv[1:])))
    for i, record in enumerate(results):
        if i == 0:
            writer = csv.DictWriter(sys.stdout, fieldnames=record, lineterminator="\n")
            writer.writeheader()
        writer.writerow(record)
    assert i == (39 if len(sys.argv) == 1 else 929)
