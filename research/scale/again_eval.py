"""The registered tests of PROTOCOL.md 21 and 23: second reading with the graph (all) against without it (words); graph in both steps (both).

python again_eval.py --input rank.jsonl --answers PREFIX --first llm/part3
"""

import argparse
import json
from pathlib import Path

import numpy as np

import evaluate

MISS = 10 ** 6


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--answers", required=True, help="path prefix of -words.jsonl and -all.jsonl")
    p.add_argument("--first", type=Path, required=True, help="folder with the first reading, flat.jsonl and turn.jsonl")
    a = p.parse_args()
    rows, order = {}, {}
    for r in map(json.loads, a.input.open()):
        rows[r["case"]] = (r["project"], set(r["truth"]), r["distance"], r["tops"])
    for name, f in (("words", f"{a.answers}-words.jsonl"), ("all", f"{a.answers}-all.jsonl"), ("first flat", a.first / "flat.jsonl"), ("first turn", a.first / "turn.jsonl")):
        order[name] = {x["case"]: x["order"] for x in map(json.loads, open(f))}
    more = Path(f"{a.answers}-turnall.jsonl")
    if more.exists():
        order["both"] = {x["case"]: x["order"] for x in map(json.loads, more.open())}
    cases = sorted(c for c in rows if all(c in o for o in order.values()))
    print(len(cases), "of", len(rows), "bugs; empty answers:", {n: sum(not o[c] for c in cases) for n, o in order.items()})
    rank = {n: {c: next((i + 1 for i, m in enumerate(o[c]) if m in rows[c][1]), MISS) for c in cases} for n, o in order.items()}
    project = {c: rows[c][0] for c in cases}
    for label, keep in (("all bugs", lambda d: True), ("cause one call away", lambda d: d == 1), ("farther", lambda d: d != 1)):
        cs = [c for c in cases if keep(rows[c][2])]
        print(f"\n{label}: {len(cs)}")
        for v in ("words", "all"):
            print(f"  cause among the 40 methods of the second reading, {v}: {sum(bool(rows[c][1] & set(rows[c][3]['flat-' + v])) for c in cs)}")
        for n, r in rank.items():
            x = np.array([r[c] for c in cs])
            print(f"  {n:11s} " + "  ".join(f"top{k} {(x <= k).sum()} ({100 * (x <= k).mean():.1f}%)" for k in (1, 3, 5, 10)))
        for x, y in ((("both", "words"), ("both", "all"), ("both", "first turn"), ("both", "first flat")) if "both" in rank else ()) + (("all", "words"), ("all", "first flat"), ("words", "first flat"), ("all", "first turn")):
            for k in (1, 3, 5, 10):
                t = evaluate.paired(rank[x], rank[y], cs, project, k)
                print(f"    {x} vs {y} top{k}: +{t['win']}/-{t['loss']} p={t['p']:.2g} [{100 * t['low']:+.1f}; {100 * t['high']:+.1f}] points, projects {t['better']}-{t['worse']}, by project p={t['p_project']:.2g}")


if __name__ == "__main__":
    main()
