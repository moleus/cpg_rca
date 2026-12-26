"""The bugs of COCA (ICSE 2025, 106 reports of the DBugSet study) at the level of classes: python coca_eval.py DATA OUT. Rules in PROTOCOL.md."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "scale"))

import train

PAPER = {"Base GPT-4o": (32, 58, 79), "RCACopilot": (39, 68, 93), "ReAct": (44, 65, 89), "COCA": (50, 82, 97)}


def outer(name):
    """The class of a method without the classes inside it."""
    return name.rsplit(".", 1)[0].split("$")[0]


def main():
    data, folder = map(Path, sys.argv[1:3])
    keys = (HERE / "COCA.txt").read_text().split()
    names = {train.owner(f) for f in data.rglob("labels-*.jsonl")}
    truth = {k: r for k, r in train.labels(data, names).items() if k in keys and train.eligible(r)}
    called = {}
    for f in sorted(data.rglob("features-*.parquet")):
        try:
            pf = pq.ParquetFile(f)
        except pa.ArrowInvalid:
            continue
        for g in range(pf.num_row_groups):
            key = pf.read_row_group(g, columns=["case"]).column("case")[0].as_py()
            if key in truth:
                t = pf.read_row_group(g, columns=["method", "name"])
                called[key] = dict(zip(t.column("method").to_pylist(), t.column("name").to_pylist()))
    lists = defaultdict(dict)
    for f in folder.rglob("top-*.jsonl"):
        for x in f.open():
            r = json.loads(x)
            if r["case"] in truth:
                lists[r["variant"]][r["case"]] = r["top"]
    print(len(keys), "bugs of COCA;", len(truth), "have lines of a log or a stack that our tables read, and 1 to 10 corrected methods:", dict(Counter(k.split("-")[0] for k in truth)))
    for v, tops in lists.items():
        some, every, method = [], [], []
        for k, r in truth.items():
            order = list(dict.fromkeys(outer(called[k][m]) for m in tops.get(k, ()) if m in called[k]))
            want = {outer(t["name"]) for t in r["truth"]}
            at = sorted(order.index(c) + 1 if c in order else 10 ** 6 for c in want)
            some.append(at[0])
            every.append(at[-1])
            hits = [tops[k].index(t["method"]) + 1 for t in r["truth"] if t["method"] in tops.get(k, ())]
            method.append(min(hits, default=10 ** 6))
        for title, x in (("a corrected class", some), ("every corrected class", every), ("a corrected method", method)):
            x = np.array(x)
            print(f"{v:6s} {title:22s} first 1, 3, 5: {(x <= 1).sum()} {(x <= 3).sum()} {(x <= 5).sum()} of {len(x)}  ({100 * (x <= 1).mean():.0f} {100 * (x <= 3).mean():.0f} {100 * (x <= 5).mean():.0f} %)")
    print("\nTable II of the paper, component, exact match / first 3 / first 5 of 106:")
    for k, v in PAPER.items():
        print(f"{k:12s}", *v, "(" + " ".join(f"{100 * x / 106:.0f}" for x in v) + " %)")


if __name__ == "__main__":
    main()
