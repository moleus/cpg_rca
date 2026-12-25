"""PROTOCOL.md 37: a stronger model on the second lists. python strong_eval.py --labels DIR [DIR ...]"""

import argparse
import gzip
import json
from pathlib import Path

import numpy as np
from scipy import stats

HERE, BUGS, BOTH, MISS = Path(__file__).parent, 1923, 866, 99


def read(path):
    return {x["case"]: x["order"] for x in map(json.loads, path.open())}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--labels", type=Path, nargs="+", required=True)
    a = p.parse_args()
    truth = {}
    for d in a.labels:
        for f in sorted(d.rglob("labels-*.jsonl*")):
            truth |= {r["key"]: {t["method"] for t in r["truth"]} for r in map(json.loads, gzip.open(f, "rt") if f.suffix == ".gz" else f.open())}
    rank = lambda o, c: next((i + 1 for i, m in enumerate(o) if m in truth[c]), MISS)
    strong = {(s, v): {c: rank(o, c) for c, o in read(HERE / "llm" / "strong" / f"{s}-{v}.jsonl").items()} for s in "AB" for v in ("all", "words")}
    small = {v: {c: rank(o, c) for q in ("part3", "fresh") for c, o in read(HERE / "llm" / "again" / f"{q}-{v}.jsonl").items()} for v in ("all", "words")}
    rng = np.random.default_rng(0)
    both = sorted(set(strong["B", "all"]) & set(strong["B", "words"]))
    for k in (1, 3, 5, 10):
        x = [(strong["A", v][c] <= k, small[v][c] <= k) for v in ("all", "words") for c in strong["A", v]]
        win, loss = sum(s and not h for s, h in x), sum(h and not s for s, h in x)
        g, w = (np.array([r <= k for r in strong["A", v].values()], float) for v in ("all", "words"))
        d = np.array([(strong["B", "all"][c] <= k) * 1.0 - (strong["B", "words"][c] <= k) for c in both])
        gain = g.sum() - w.sum() + BOTH * d.mean()
        # bugs of the strata are drawn again; the size of the exclusive strata varies too
        n = len(g) + len(w)
        draw = []
        for _ in range(4000):
            m = rng.binomial(BUGS, n / BUGS)
            e = np.concatenate([g, -w])[rng.integers(0, n, m)]
            draw.append(e.sum() + BOTH * d[rng.integers(0, len(d), len(d))].mean())
        lo, hi = np.quantile(draw, [0.025, 0.975])
        e = (int(g.sum()), int(w.sum()))
        print(f"top{k}: 177 decisive bugs, small {sum(h for _, h in x)} -> strong {sum(s for s, _ in x)}, +{win}/-{loss} p={stats.binomtest(win, win + loss).pvalue:.2g}; "
              f"graph only {e[0]} of {len(g)}, other only {e[1]} of {len(w)}, p={stats.binomtest(e[0], sum(e)).pvalue:.2g}; both lists, sample of {len(both)}: "
              f"+{int((d > 0).sum())}/-{int((d < 0).sum())}, hits {sum(strong['B', 'all'][c] <= k for c in both)} and {sum(strong['B', 'words'][c] <= k for c in both)} "
              f"(small {sum(small['all'][c] <= k for c in both)} and {sum(small['words'][c] <= k for c in both)}); gain of the graph {gain:+.0f} of {BUGS} = {100 * gain / BUGS:+.1f} points [{100 * lo / BUGS:+.1f}; {100 * hi / BUGS:+.1f}]")


if __name__ == "__main__":
    main()
