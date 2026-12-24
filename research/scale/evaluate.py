"""Tables and paired tests from the rank files."""

import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

import train


def read(path):
    ranks = defaultdict(dict)
    for f in sorted(Path(path).rglob("ranks-*.csv")):
        for r in csv.DictReader(f.open()):
            ranks[r["variant"]][r["case"]] = int(r["rank"]) if r["rank"] else 10 ** 6
    return ranks


def strata(truth):
    """Case -> set of names. Uses labels, so only for reporting."""
    out = {}
    for k, r in truth.items():
        if not train.eligible(r):
            continue
        seen = any(t["observed"] for t in r["truth"])
        d = min(t["distance"] for t in r["truth"])
        s = {"all", "observed" if seen else "hard"}
        i = r["info"]
        if not seen:
            s.add("hard d=%d" % d if d <= 3 else "hard d=4-6" if d < 9 else "hard no path")
            near = i["frames"] + i["emitters"] > 0
            s.add("hard, some method seen" if near else "hard, nothing seen")
            s.add("hard, stack" if i["frames"] else "hard, logs only" if i["emitters"] else "hard, text only")
        out[k] = s
    return out


def paired(a, b, cases, project, k=10, draws=4000, seed=0):
    """Hits of a minus hits of b."""
    ha = np.array([a.get(c, 10 ** 6) <= k for c in cases])
    hb = np.array([b.get(c, 10 ** 6) <= k for c in cases])
    win, loss = int((ha & ~hb).sum()), int((hb & ~ha).sum())
    p = stats.binomtest(win, win + loss, 0.5).pvalue if win + loss else 1.0
    names = np.array([project[c] for c in cases])
    diff = (ha.astype(float) - hb)
    by = {x: diff[names == x] for x in np.unique(names)}
    rng = np.random.default_rng(seed)
    keys = list(by)
    sums, sizes = np.array([by[x].sum() for x in keys]), np.array([len(by[x]) for x in keys])
    pick = rng.integers(0, len(keys), (draws, len(keys)))
    boot = sums[pick].sum(1) / sizes[pick].sum(1)
    signs = rng.choice([-1, 1], (20000, len(keys))) if len(keys) > 14 else np.array(np.meshgrid(*[[-1, 1]] * len(keys))).reshape(len(keys), -1).T
    p_project = float((np.abs(signs @ sums) >= abs(sums.sum()) - 1e-9).mean())
    return dict(n=len(cases), a=int(ha.sum()), b=int(hb.sum()), win=win, loss=loss, p=p, diff=diff.mean(), low=np.quantile(boot, 0.025),
                high=np.quantile(boot, 0.975), p_project=p_project, better=int((sums > 0).sum()), worse=int((sums < 0).sum()), projects=len(keys))


def bits(ranks, methods):
    """Search effort removed: log2(methods in the project / rank). A true method outside the pool brings nothing."""
    return np.log2(methods / np.minimum(np.where(ranks >= 10 ** 6, methods, ranks), methods))


def paired_bits(a, b, cases, project, methods, draws=4000, seed=0):
    d = bits(np.array([a.get(c, 10 ** 6) for c in cases], float), methods) - bits(np.array([b.get(c, 10 ** 6) for c in cases], float), methods)
    names = np.array([project[c] for c in cases])
    keys = np.unique(names)
    sums, sizes = np.array([d[names == x].sum() for x in keys]), np.array([(names == x).sum() for x in keys])
    pick = np.random.default_rng(seed).integers(0, len(keys), (draws, len(keys)))
    boot = sums[pick].sum(1) / sizes[pick].sum(1)
    return d.mean(), np.quantile(boot, 0.025), np.quantile(boot, 0.975), stats.wilcoxon(d).pvalue if np.any(d) else 1.0


def hill(ranks, share=0.2):
    """Tail index of ranks: P(rank > x) ~ x^-alpha. Smaller alpha, heavier tail."""
    x = np.sort(np.minimum(ranks, 10 ** 5).astype(float))[::-1]
    k = max(5, int(len(x) * share))
    return k / np.log(x[:k] / x[k]).sum() if x[0] > x[k] else math.inf


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--ranks", type=Path, required=True)
    p.add_argument("--part", default="dev")
    p.add_argument("--base", default="flat")
    p.add_argument("--k", type=int, default=10)
    p.add_argument("--only", nargs="*", help="strata to print")
    p.add_argument("--variants", nargs="*")
    a = p.parse_args()
    names = set(train.projects(a.part))
    old = train.panel()
    truth = {k: r for k, r in train.labels(a.data, names).items() if train.eligible(r) and not (a.part == "sealed" and k in old)}
    ranks = {v: r for v, r in read(a.ranks).items() if not a.variants or v in a.variants}
    s = strata(truth)
    project = {k: r["project"] for k, r in truth.items()}
    order = ["all", "observed", "hard", "hard, stack", "hard, logs only", "hard, text only", "hard d=1", "hard d=2", "hard d=3", "hard d=4-6", "hard no path"]
    for name in order:
        cases = sorted(k for k in truth if name in s[k])
        if not cases or a.only and name not in a.only:
            continue
        methods = np.array([truth[c]["info"]["methods"] for c in cases], float)
        print(f"\n== {name}: {len(cases)} cases, {len({project[c] for c in cases})} projects")
        print(f"{'variant':16s} top1  top5  top10 top10%  MRR   median  p90    bits")
        for v, r in ranks.items():
            x = np.array([r.get(c, 10 ** 6) for c in cases])
            print(f"{v:16s} {(x <= 1).sum():4d}  {(x <= 5).sum():4d}  {(x <= 10).sum():4d}  {100 * (x <= 10).mean():5.1f}  {np.where(x < 10 ** 6, 1 / x, 0).mean():.3f}"
                  f"  {np.median(x):6.0f} {np.quantile(x, 0.9):7.0f}  {bits(x.astype(float), methods).mean():.2f}")
        for v in ranks:
            if v != a.base and a.base in ranks:
                t = paired(ranks[v], ranks[a.base], cases, project, a.k)
                print(f"  {v} vs {a.base}: +{t['win']}/-{t['loss']}  diff {100 * t['diff']:+.1f} pp [{100 * t['low']:+.1f}; {100 * t['high']:+.1f}]  p={t['p']:.2g}"
                      f"  projects +{t['better']}/-{t['worse']} of {t['projects']} p={t['p_project']:.3g}")
                m, lo, hi, pw = paired_bits(ranks[v], ranks[a.base], cases, project, methods)
                print(f"      bits {m:+.2f} [{lo:+.2f}; {hi:+.2f}] p={pw:.2g}")


if __name__ == "__main__":
    main()
