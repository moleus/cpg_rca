"""Check the predictions that the theory made before the sealed labels were read. Every line prints the measured value, the rule and the verdict.

python predictions.py --data LABELS --ranks DIR --part sealed
"""

import argparse
from pathlib import Path

import numpy as np
from scipy import stats

import evaluate
import train

MISS = 10 ** 6


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--ranks", type=Path, required=True)
    p.add_argument("--part", default="sealed")
    a = p.parse_args()
    old = train.panel()
    truth = {k: r for k, r in train.labels(a.data, set(train.projects(a.part))).items() if train.eligible(r) and train.hard(r) and not (a.part == "sealed" and k in old)}
    ranks = evaluate.read(a.ranks)
    keys = sorted(truth)
    rows = [truth[k] for k in keys]
    flat, full = (np.array([ranks[v].get(k, MISS) for k in keys]) for v in ("flat", "full"))
    turn = np.array([ranks["turn"].get(k, MISS) for k in keys]) if "turn" in ranks else np.minimum(2 * full - 1, 2 * flat)
    d = np.array([min(t["distance"] for t in r["truth"]) for r in rows])
    project = np.array([r["project"] for r in rows])
    n_methods = np.array([r["info"]["methods"] for r in rows], float)
    stack = np.array([r["info"]["frames"] > 0 for r in rows])
    logs = ~stack & np.array([r["info"]["emitters"] > 0 for r in rows])
    names = np.unique(project)
    near = d == 1
    print(f"{len(keys)} hard bugs in {len(names)} projects, {near.sum()} at distance 1")

    def say(name, value, rule, refuted, tested=True):
        print(f"{name:5s} {'not tested' if not tested else 'REFUTED' if refuted else 'holds':10s} {value}   [refuted if {rule}]")

    def by_project(diff, mask):
        """Mean difference in points with a Student interval; the standard error is taken over projects."""
        sums = np.array([diff[mask & (project == q)].sum() for q in names])
        size = np.array([(mask & (project == q)).sum() for q in names])
        sums, size = sums[size > 0], size[size > 0]
        mean, k = sums.sum() / size.sum(), len(size)
        se = np.sqrt(k / (k - 1) * ((sums - mean * size) ** 2).sum()) / size.sum()
        t = stats.t.ppf(0.975, k - 1)
        return 100 * mean, 100 * (mean - t * se), 100 * (mean + t * se), 100 * se

    gain = lambda k, x=full, y=flat: (x <= k).astype(float) - (y <= k)
    every = np.ones(len(keys), bool)

    m, lo, hi, _ = by_project(gain(10), every)
    w, l = int((gain(10) > 0).sum()), int((gain(10) < 0).sum())
    pv = stats.binomtest(w, w + l).pvalue
    say("MAIN", f"Top-10 {(flat <= 10).sum()} -> {(full <= 10).sum()}, +{w}/-{l}, p={pv:.2g}, {m:+.1f} [{lo:+.1f}; {hi:+.1f}] points", "p >= 0.05 or the interval over projects contains 0",
        pv >= 0.05 or lo <= 0)
    m, lo, hi, _ = by_project(gain(10), near)
    w, l = int((gain(10)[near] > 0).sum()), int((gain(10)[near] < 0).sum())
    pv = stats.binomtest(w, w + l).pvalue
    say("NEAR", f"distance 1: Top-10 {(flat[near] <= 10).sum()} -> {(full[near] <= 10).sum()} of {near.sum()}, +{w}/-{l}, p={pv:.2g}, {m:+.1f} [{lo:+.1f}; {hi:+.1f}]",
        "p >= 0.05 or the interval contains 0", pv >= 0.05 or lo <= 0)

    m1, lo1, hi1, _ = by_project(gain(1), ~near)
    m10, lo10, hi10, _ = by_project(gain(10), ~near)
    say("G1", f"far bugs: Top-1 {m1:+.1f} [{lo1:+.1f}; {hi1:+.1f}], Top-10 {m10:+.1f} [{lo10:+.1f}; {hi10:+.1f}] points",
        "low end of Top-1 above -1, or the Top-10 interval outside -2..2", lo1 > -1 or lo10 > 2 or hi10 < -2)
    share, n1, n0 = near.mean(), near.sum(), (~near).sum()
    sizes = np.array([(project == q).sum() for q in names], float)
    se = np.sqrt(share ** 2 * 4 * (1 + 496 / n1) + (1 - share) ** 2 * 0.62 ** 2 * (1 + 1958 / n0) + 4 * (0.19 + (sizes ** 2).sum() / len(keys) ** 2))
    total = 100 * gain(10).mean()
    expected = 15.3 * share - 0.8 * (1 - share)
    say("G2", f"overall gain {total:+.2f}, expected {expected:+.2f} from the shares, tolerance {1.96 * se:.2f}", "the difference exceeds the tolerance", abs(total - expected) > 1.96 * se)
    g = gain(10)
    var = g.var()
    each = np.array([g[project == q].mean() for q in names])
    q_stat = (sizes * (each - g.mean()) ** 2 / var).sum()
    c = sizes.sum() - (sizes ** 2).sum() / sizes.sum()
    tau = 100 * np.sqrt(max(0, (q_stat - (len(names) - 1)) / c * var))
    p_q = stats.chi2.sf(q_stat, len(names) - 1)
    say("G4", f"spread of the gain between projects {tau:.1f} points, Q={q_stat:.1f}, p={p_q:.2g}", "p < 0.05 and spread > 2", p_q < 0.05 and tau > 2)
    ks = [1, 3, 10, 30, 100, 300, 1000]
    worst = []
    for x in (flat, full):
        h = np.array([(x <= k).mean() for k in ks])
        for i in range(2, len(ks)):
            s = np.log(h[i - 1] / h[i - 2]) / np.log(ks[i - 1] / ks[i - 2])
            worst.append((h[i] - h[i - 1] * (ks[i] / ks[i - 1]) ** s) / np.sqrt(h[i] * (1 - h[i]) / len(x)))
    say("G5", f"largest excess over the previous slope {max(worst):.1f} standard errors", "above 2", max(worst) > 2)
    big = n_methods >= 20000
    pool = np.array([any(t["pool"] & 3 and not t["observed"] for t in r["truth"]) for r in rows])
    half = np.median(full[big])
    say("G6", f"projects with 20,000 methods and more ({big.sum()} bugs): pool recall {pool[big].mean():.2f}, median rank {half:.0f}", "recall >= 0.90 or the median outside 30..100",
        pool[big].mean() >= 0.9 or not 30 <= half <= 100, big.sum() >= 100)
    bad = []
    for k in (3, 5):
        x = max((flat, full), key=lambda r: (r <= k).sum())
        w, l = int(((turn <= k) & (x > k)).sum()), int(((turn > k) & (x <= k)).sum())
        bad.append(l > w and stats.binomtest(w, w + l).pvalue < 0.05)
        m, lo, hi, _ = by_project(gain(k, turn, flat), ~near)
        bad.append(m < -1 and hi < 0)
    say("G8", f"lists read in turn: Top-3 {(turn <= 3).sum()}, Top-5 {(turn <= 5).sum()} (flat {(flat <= 3).sum()}, {(flat <= 5).sum()}; full {(full <= 3).sum()}, {(full <= 5).sum()})",
        "worse than the best list with p < 0.05, or far bugs lose more than 1 point", any(bad))
    rng = np.random.default_rng(0)
    groups = [np.flatnonzero(project == q) for q in names]
    boot = []
    for _ in range(2000):
        i = np.concatenate([groups[j] for j in rng.integers(0, len(groups), len(groups))])
        boot.append(np.median(full[i]) / np.median(flat[i]))
    lo, hi = np.quantile(boot, [0.025, 0.975])
    say("G10", f"median depth full/flat {np.median(full) / np.median(flat):.2f} [{lo:.2f}; {hi:.2f}]", "the whole interval above 0.95", lo > 0.95)

    depth = []
    for k in (1, 2, 3):
        x = np.sort(flat[d == k])
        hits = int((full[d == k] <= 10).sum())
        depth.append(x[hits - 1] / 10 if hits else 0)
    say("C2", "depth of the text list with as many hits as the first ten of the graph list, divided by 10: " + ", ".join(f"{x:.1f}" for x in depth) + " at distance 1, 2, 3",
        "the first outside 1.5..3.5 or another outside 0.7..1.4", not 1.5 <= depth[0] <= 3.5 or any(not 0.7 <= x <= 1.4 for x in depth[1:]))
    size1 = np.array([r["info"]["sizes"]["g_any<=1"] for r in rows])
    small, large = near & (size1 <= 30), near & (size1 > 200)
    s1, s2 = gain(10)[small], gain(10)[large]
    say("C4", f"gain at distance 1: {100 * s1.mean():+.1f} with up to 30 neighbours ({small.sum()}), {100 * s2.mean():+.1f} with more than 200 ({large.sum()}), lost {(s1 < 0).sum()} of won {(s1 > 0).sum()}",
        "small not above large, or losses above a quarter of wins", s1.mean() <= s2.mean() or (s1 < 0).sum() > 0.25 * (s1 > 0).sum(), min(small.sum(), large.sum()) >= 20)

    def relation(mask, name, limit, label):
        r = [x for x, m in zip(rows, mask) if m]
        keep = np.array([any(t["graph"][name] < limit for t in x["truth"]) for x in r])
        part = np.array([x["info"]["sizes"].get(label, 0) / x["info"]["methods"] for x in r])
        return keep.mean(), keep.mean() / max(part[part > 0].mean(), 1e-12), keep, part

    sure = relation(stack, "g_dep_sure", 29.5, "g_dep_sure")
    late = relation(stack, "g_dep_later", 29.5, "g_dep_later")
    never = relation(stack, "g_dep_never", 29.5, "g_dep_never")
    dens = lambda ks, ps: sum(k.sum() for k in ks) / max(sum(q.sum() for q in ps), 1e-12)
    ratio = dens([sure[2]], [sure[3]]) / dens([late[2], never[2]], [late[3], never[3]])
    pr = project[stack]
    boot = []
    for _ in range(2000):
        i = np.concatenate([np.flatnonzero(pr == names[j]) for j in rng.integers(0, len(names), len(names))])
        boot.append(dens([sure[2][i]], [sure[3][i]]) - dens([late[2][i], never[2][i]], [late[3][i], never[3][i]]))
    lo, hi = np.quantile(boot, [0.025, 0.975])
    say("B1", f"density before the line / after it or in the other arm = {ratio:.1f}, interval of the difference [{lo:.1f}; {hi:.1f}]", "ratio < 1.5 or the interval contains 0", ratio < 1.5 or lo <= 0)
    between, down = relation(stack, "g_between", 17.5, "g_between"), relation(stack, "g_down_stack", 4.5, "g_down_stack<=4")
    say("B5", f"on a path between observed points {100 * between[0]:.1f}% of bugs, called from frames to depth 4 {100 * down[0]:.1f}%", "above 8%, or above a quarter of the second", between[0] > 0.08 or between[0] > down[0] / 4)
    only = relation(logs, "g_between", 17.5, "g_between")
    say("A-P5", f"only log lines ({logs.sum()} bugs): on a path between two logging methods {100 * only[0]:.1f}%", "above 8%", only[0] > 0.08)
    up, dn = relation(logs, "g_up_log", 1.5, "g_up_log<=1"), relation(logs, "g_down_log", 1.5, "g_down_log<=1")
    ups, dns = relation(stack, "g_up_stack", 1.5, "g_up_stack<=1"), relation(stack, "g_down_stack", 1.5, "g_down_stack<=1")
    a1, a2 = up[1] / dn[1], ups[1] / dns[1]
    say("E-P4", f"callers against callees, ratio of lifts: {a1:.1f} with logs only, {a2:.1f} with a stack", "first < 2, second > 2, or their quotient < 3", a1 < 2 or a2 > 2 or a1 / a2 < 3, up[2].sum() >= 10)


if __name__ == "__main__":
    main()
