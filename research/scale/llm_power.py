"""The registered test of PROTOCOL.md 14: list `turn` against list `flat`, both read by the same model.

python llm_power.py --half INPUT.jsonl ANSWERS_DIR [--half ...]   the first --half is shown alone and left out of the primary test
"""

import argparse
import json
from pathlib import Path

import evaluate

MISS = 10 ** 6


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--half", nargs=2, action="append", required=True, metavar=("INPUT", "ANSWERS"))
    p.add_argument("--arms", nargs=2, default=["turn", "flat"])
    a = p.parse_args()
    parts = []
    for source, folder in a.half:
        bugs = {}
        for line in open(source):
            r = json.loads(line)
            bugs[r["case"]] = (r["project"], set(r["truth"]), r["distance"], {v: r["tops"][v][:30] for v in a.arms})
        rank = {}
        for arm in a.arms:
            rank[arm] = {}
            for line in (Path(folder) / f"{arm}.jsonl").open():
                r = json.loads(line)
                rank[arm][r["case"]] = next((i + 1 for i, m in enumerate(r["order"]) if m in bugs[r["case"]][1]), MISS)
        parts.append((bugs, rank))
    groups = [("part %d" % (i + 1), [i]) for i in range(len(parts))] + [("PRIMARY, all but the first part", list(range(1, len(parts)))), ("everything", list(range(len(parts))))]
    x, y = a.arms
    for name, index in groups:
        bugs = {k: v for i in index for k, v in parts[i][0].items()}
        rank = {arm: {k: v for i in index for k, v in parts[i][1][arm].items()} for arm in a.arms}
        for label, keep in (("", lambda d: True), (", one call away", lambda d: d == 1), (", farther", lambda d: d != 1)):
            ks = sorted(k for k, v in bugs.items() if keep(v[2]))
            cover = [sum(bool(bugs[k][1] & set(bugs[k][3][arm])) for k in ks) for arm in a.arms]
            print(f"{name}{label}: {len(ks)} bugs, cause among the 30: {x} {cover[0]}, {y} {cover[1]}")
            for k in (1, 3, 5, 10):
                t = evaluate.paired(rank[x], rank[y], ks, {c: v[0] for c, v in bugs.items()}, k)
                print(f"   top{k}: {y} {t['b']} -> {x} {t['a']}  +{t['win']}/-{t['loss']} p={t['p']:.2g} [{100 * t['low']:+.1f}; {100 * t['high']:+.1f}] points, projects {t['better']}-{t['worse']}")


if __name__ == "__main__":
    main()
