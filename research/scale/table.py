"""Short table of hits: python table.py --data LABELS --ranks DIR|FILE... --base VARIANT [--near] [--part dev]. Prefix = name of the folder below DIR."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

import train


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--ranks", type=Path, nargs="+", required=True)
    p.add_argument("--base", required=True)
    p.add_argument("--part", default="dev")
    p.add_argument("--k", type=int, nargs="+", default=[1, 3, 5, 10])
    p.add_argument("--show", nargs="*")
    a = p.parse_args()
    old = train.panel()
    truth = {k: r for k, r in train.labels(a.data, set(train.projects(a.part))).items() if train.eligible(r) and not (a.part == "sealed" and k in old) and train.hard(r)}
    ranks = defaultdict(dict)
    for root in a.ranks:
        for f in sorted(root.rglob("ranks-*.csv")) if root.is_dir() else [root]:
            top = f.relative_to(root).parts[0] if root.is_dir() and len(f.relative_to(root).parts) > 1 else ""
            for r in csv.DictReader(f.open()):
                if r["case"] in truth:
                    ranks[(top + ":" if top and not top.startswith("ranks-") else "") + r["variant"]][r["case"]] = int(r["rank"]) if r["rank"] else 10 ** 6
    keys = sorted(truth)
    d = np.array([min(t["distance"] for t in truth[k]["truth"]) for k in keys])
    project = np.array([truth[k]["project"] for k in keys])
    names = np.unique(project)
    table = {v: np.array([r.get(k, 10 ** 6) for k in keys]) for v, r in ranks.items()}
    base = table[a.base]
    print(f"{len(keys)} hard bugs, {(d == 1).sum()} at distance 1; hits, near/far, won-lost p against {a.base}, projects better-worse")
    for v, x in table.items():
        if a.show and v not in a.show:
            continue
        out = [f"{v:26s} {sum(k in ranks[v] for k in keys):5d}"]
        for k in a.k:
            h, b = x <= k, base <= k
            w, l = int((h & ~b).sum()), int((b & ~h).sum())
            pr = stats.binomtest(w, w + l).pvalue if w + l else 1
            by = [int((h & (project == q)).sum()) - int((b & (project == q)).sum()) for q in names]
            out.append(f"@{k}: {h.sum()} ({(h & (d == 1)).sum()}/{(h & (d != 1)).sum()}) +{w}-{l} p={pr:.2g} {sum(z > 0 for z in by)}-{sum(z < 0 for z in by)}")
        m = np.array([truth[k]["info"]["methods"] for k in keys], float)
        bits = lambda y: np.log2(m / np.minimum(np.where(y >= 10 ** 6, m, y), m))
        out.append(f"bits {bits(x).mean():.2f} ({(bits(x) - bits(base)).mean():+.2f})")
        print(" | ".join(out))


if __name__ == "__main__":
    main()
