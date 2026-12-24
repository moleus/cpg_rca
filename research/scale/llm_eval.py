"""Score the language model answers. python llm_eval.py --input INPUT.jsonl --answers A.jsonl B.jsonl ..."""

import argparse
import json
from pathlib import Path

import numpy as np

import evaluate

MISS = 10 ** 6


def simple(name):
    """Outer$Inner.method -> inner.method, without case."""
    cls, _, method = name.replace("::", ".").replace("#", ".").split("(")[0].rpartition(".")
    cls = cls.split(".")[-1].split("$")[-1]
    return (cls + "." + (cls if method == "<init>" else method)).lower()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--answers", type=Path, nargs="+", required=True)
    p.add_argument("--size", type=int, default=30)
    p.add_argument("--near", type=int, choices=[0, 1], help="1: true method one call away, 0: farther")
    a = p.parse_args()
    rows = {r["case"]: r for r in map(json.loads, a.input.open())}
    ranks = {}
    if a.near is not None:
        rows = {k: r for k, r in rows.items() if (r["distance"] <= 1) == bool(a.near)}
    for arm in next(iter(rows.values()))["tops"]:
        ranks["rank:" + arm] = {k: next((i + 1 for i, m in enumerate(r["tops"][arm][:a.size]) if m in r["truth"]), MISS) for k, r in rows.items()}
    cost = 0
    for f in a.answers:
        got = {}
        errors = 0
        for x in map(json.loads, f.open()):
            r = rows.get(x["case"])
            if r is None:
                continue
            cost += x["cost"]
            errors += bool(x["error"])
            if x["arm"] == "none":
                names = {simple(n) for n in r["truth_names"]}
                got[x["case"]] = next((i + 1 for i, n in enumerate(x["methods"]) if simple(n) in names), MISS)
            else:
                order = x["order"] + [m for m in r["tops"][x["list"]][:a.size] if m not in x["order"]]
                got[x["case"]] = next((i + 1 for i, m in enumerate(order) if m in r["truth"]), MISS)
        ranks["llm:" + f.stem] = got
        if errors:
            print(f.stem, "errors", errors)
    cases = sorted(k for k in rows if all(k in r for r in ranks.values()))
    project = {k: rows[k]["project"] for k in cases}
    print(f"{len(cases)} cases, {len(set(project.values()))} projects, cost ${cost:.2f}")
    for v, r in ranks.items():
        x = np.array([r[c] for c in cases])
        print(f"{v:24s} top1 {(x <= 1).sum():4d}  top3 {(x <= 3).sum():4d}  top5 {(x <= 5).sum():4d}  top10 {(x <= 10).sum():4d}  in list {(x < MISS).sum():4d}  MRR {np.where(x < MISS, 1 / x, 0).mean():.3f}")
    names = list(ranks)
    for i, v in enumerate(names):
        for u in names[:i]:
            for k in (1, 5, 10):
                t = evaluate.paired(ranks[v], ranks[u], cases, project, k)
                if t["p"] < 0.1:
                    print(f"  {v} vs {u} top{k}: +{t['win']}/-{t['loss']} p={t['p']:.2g} [{100 * t['low']:+.1f}; {100 * t['high']:+.1f}] pp, projects p={t['p_project']:.2g}")


if __name__ == "__main__":
    main()
