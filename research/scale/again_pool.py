"""The registered pooled test of PROTOCOL.md 31. python again_pool.py --labels DIR [DIR ...]"""

import argparse
import gzip
import json
from pathlib import Path

import numpy as np

import evaluate

HERE, MISS = Path(__file__).parent, 10 ** 6


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--labels", type=Path, nargs="+", required=True)
    a = p.parse_args()
    truth, project = {}, {}
    for d in a.labels:
        for f in sorted(d.rglob("labels-*.jsonl*")):
            for r in map(json.loads, gzip.open(f, "rt") if f.suffix == ".gz" else f.open()):
                truth[r["key"]], project[r["key"]] = {t["method"] for t in r["truth"]}, r["project"]
    sets = {"test 21": ("part3", "LLM_CASES_3.txt"), "fresh": ("fresh", "LLM_CASES_FRESH.txt")}
    rank, cases = {v: {} for v in ("first", "words", "all")}, {}
    for name, (part, listing) in sets.items():
        cases[name] = (HERE / listing).read_text().split()
        for v, f in (("first", f"{part}/flat.jsonl"), ("words", f"again/{part}-words.jsonl"), ("all", f"again/{part}-all.jsonl")):
            for x in map(json.loads, (HERE / "llm" / f).open()):
                rank[v][x["case"]] = next((i + 1 for i, m in enumerate(x["order"]) if m in truth[x["case"]]), MISS)
    cases["pooled"] = cases["test 21"] + cases["fresh"]
    for name, cs in cases.items():
        print(f"{name}: {len(cs)} bugs, {len({project[c] for c in cs})} projects")
        for v, r in rank.items():
            print(f"  {v:6s}" + "".join(f" top{k} {sum(r[c] <= k for c in cs)}" for k in (1, 3, 5, 10)))
        for x, y in (("all", "words"), ("all", "first"), ("words", "first")):
            for k in (1, 5, 10):
                t = evaluate.paired(rank[x], rank[y], cs, project, k)
                print(f"    {x} vs {y} top{k}: +{t['win']}/-{t['loss']} p={t['p']:.2g} {100 * t['diff']:+.1f} [{100 * t['low']:+.1f}; {100 * t['high']:+.1f}] points, projects {t['better']}-{t['worse']}, by project p={t['p_project']:.2g}")


if __name__ == "__main__":
    main()
