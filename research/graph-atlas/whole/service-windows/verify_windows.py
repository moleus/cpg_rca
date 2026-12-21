"""Audit the local original Online Boutique dataset. No downloads or applications."""
import csv
import hashlib
import itertools
import json
import sys
from collections import Counter
from pathlib import Path

import duckdb

if not __debug__:
    raise RuntimeError("Enable assertions")
if len(sys.argv) != 2:
    raise SystemExit("Pass the local research/rca-evidence/ob folder with the 31 data files.")
root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
from eval.rca_rank import FRAME, SIGNALS, profiles, log_scores, fuse
from eval.rca_flow_projection import graph_scores

con = duckdb.connect(":memory:")
con.execute("SET threads=1")
meta, = root.glob("8*.parquet")
spec = {i["path"]: i for i in json.loads((root / "inputs.json").read_bytes())}
assert hashlib.sha256(meta.read_bytes()).hexdigest() == spec["cases.parquet"]["sha256"]
times = dict(con.execute('SELECT "case", inject_time FROM read_parquet(?)', [str(meta)]).fetchall())
rows = {r["case"]: r for r in csv.DictReader((root / "results.csv").open())}
cat = json.loads((root / "cat.json").read_bytes())
cases = json.loads((root / "ob.json").read_bytes())
services = Counter()
positive = set()
all_pairs = {"pre": set(), "post": set()}
output = []


def worst(scores, label):
    val = scores.get(label, 0)
    return sum(v >= val for v in scores.values()) if val > 0 else 0


for case in cases:
    key = case["case"]
    t = times[key]
    path = root / (key + ".parquet")
    label = case["label"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == case["input_sha256"] == spec[key + "/logs.parquet"]["sha256"]
    data = con.execute(
        """SELECT timestamp >= ?, container_name, message, count(*)
        FROM read_parquet(?) WHERE timestamp >= ? AND timestamp < ? GROUP BY ALL""",
        [t, str(path), t-300, t+300],
    ).fetchall()
    windows = [[(s, m or "", n) for z, s, m, n in data if z == side] for side in (False, True)]
    r = dict(case=key, group=key.rsplit("_", 1)[0], service=label)
    for side, win in zip(("pre", "post"), windows):
        matches = [(s, m, n) for s, m, n in win if FRAME.search(m)]
        r[side + "_records"] = sum(n for s, m, n in win)
        r[side + "_with_frame"] = sum(n for s, m, n in matches)
        r[side + "_frame_matches"] = sum(n * len(FRAME.findall(m)) for s, m, n in matches)
        r[side + "_in_target"] = sum(n for s, m, n in matches if s == label)
        assert r[side + "_with_frame"] == int(rows[key][side])
        all_pairs[side].update((s, m) for s, m, n in matches)
    for tag in ("", "noStack_"):
        b, a = [[(s, m, n) for s, m, n in w if not tag or not FRAME.search(m)] for w in windows]
        p = profiles(b, a)
        logs = log_scores(p)
        direct = [logs[k] for k in SIGNALS]
        flat, scope, _ = graph_scores(cat, b, a)
        if not tag:
            retained = [logs[k] for k in SIGNALS if k != "stack_change"]
            r["no_vote_logs"] = worst(fuse(retained), label)
            r["no_vote_scope"] = worst(fuse(retained + [scope]), label)
            services.update(p.keys())
            assert len(p) == 10 == int(rows[key]["n"])
            assert {k: {s: v for s, v in vs.items() if v > 0} for k, vs in logs.items()} == case["logs"]
            assert scope == case["scoped_rpc"] and flat == case["all_rpc"]
            positive.update(s for s, v in fuse(direct + [scope]).items() if v > 0)
        scores = dict(error_count=logs["error_count"], stack_change=logs["stack_change"],
                      logs=fuse(direct), all=fuse(direct + [flat]), scope=fuse(direct + [scope]))
        for name, vec in scores.items():
            pos = worst(vec, label)
            assert pos == int(rows[key][tag + name])
            r[tag + name] = pos
    assert r["scope"] == int(rows[key]["templatesLogs"])
    output.append(r)

assert len(output) == len(rows) == 30
groups = Counter(r["group"] for r in output)
assert len(groups) == 10 and set(groups.values()) == {3}
print("Containers seen", dict(sorted(services.items())))
print("At least one positive fused score", sorted(positive))
for side in ("pre", "post"):
    print(side, "unique service-message pairs matching FRAME", len(all_pairs[side]))
    for col in ("records", "with_frame", "frame_matches", "in_target"):
        vals = [r[side + "_" + col] for r in output]
        print(side, col, sum(vals), "runs", sum(v > 0 for v in vals))
for k in ("error_count", "stack_change", "logs", "all", "scope", "no_vote_logs",
          "no_vote_scope", "noStack_logs", "noStack_scope"):
    print(k, "Top 1", sum(r[k] == 1 for r in output), "MRR", sum(1 / r[k] for r in output if r[k]) / 30)
changes = Counter()
for r in output:
    changes[r["group"]] += (r["scope"] == 1) - (r["logs"] == 1)
n = sum(abs(sum(s*v for s,v in zip(signs, changes.values()))) >= abs(sum(changes.values()))
        for signs in itertools.product([-1, 1], repeat=10))
print("Paired Top 1 changes by service and fault", changes, "two-sided sign-flip p", n / 1024)
file = Path(__file__).with_name("windows.csv")
if not file.exists():
    with file.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=output[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
assert list(csv.DictReader(file.open())) == [{k: str(v) for k,v in x.items()} for x in output]
print("Verified all 30 cases")
