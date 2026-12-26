"""The registered questions of the recount on Apache: python recount_eval.py DATA RANKS. Written before the training; the rules are in PROTOCOL.md and papers/RANKER_RULES.md."""

import sys
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "scale"))

import evaluate
import train

LAST = 10 ** 6


def compare(ranks, a, b, cases, project, k=10):
    """Bugs with the cause in the first k: only a, only b, exact McNemar, sign flips by project."""
    x, y = (np.array([ranks[v].get(c, LAST) <= k for c in cases]) for v in (a, b))
    win, loss = int((x & ~y).sum()), int((y & ~x).sum())
    names = np.array([project[c] for c in cases])
    sums = np.array([x[names == n].sum() - y[names == n].sum() for n in np.unique(names)], float)
    sums = sums[sums != 0]
    rng, more, flips = np.random.default_rng(0), 0, 200000
    for _ in range(20):
        more += int((np.abs(rng.choice([-1, 1], (flips // 20, len(sums))) @ sums) >= abs(sums.sum()) - 1e-9).sum())
    return dict(a=int(x.sum()), b=int(y.sum()), win=win, loss=loss, p=stats.binomtest(win, win + loss).pvalue if win + loss else 1.0,
                by=(more + 1) / (flips + 1) if len(sums) else 1.0, better=int((sums > 0).sum()), worse=int((sums < 0).sum()))


def line(name, r, n):
    return (f"{name}: {r['b']} -> {r['a']} of {n}, +{r['win']} -{r['loss']}, McNemar p {r['p']:.2g}, by project p {r['by']:.2g}, "
            f"projects better {r['better']} worse {r['worse']}")


def main():
    data, folder = map(Path, sys.argv[1:3])
    held = set((HERE / "HELDOUT.txt").read_text().split())
    truth = {k: r for k, r in train.labels(data, {train.owner(f) for f in data.rglob("labels-*.jsonl")}).items() if k in held}
    ranks = evaluate.read(folder)
    missing = [v for v in ("flat", "full", "flow", "turn", "turnflow", "flowqueue", "turnqueue") if v not in ranks]
    if missing or len(truth) < 0.998 * len(held):
        sys.exit(f"ranks are missing: {missing}, bugs {len(truth)} of {len(held)}")
    project = {k: r["project"] for k, r in truth.items()}
    cases = sorted(truth)
    print("test bugs", len(cases), "of", len(held), "projects", len(set(project.values())), "not hard or not eligible", sum(not (train.hard(r) and train.eligible(r)) for r in truth.values()))
    distance = {k: min(t["distance"] for t in r["truth"]) for k, r in truth.items()}
    far = [k for k in cases if distance[k] >= 2]                                # no path counts as far
    logs = [k for k in cases if not truth[k]["info"]["frames"] and truth[k]["info"]["emitters"]]
    ask = lambda name, a, b, names, k=10: (lambda r: (print(line(name, r, len(names))), r)[1])(compare(ranks, a, b, names, project, k))

    print("\nRegistered, cause in the first 10")
    one = ask("1. full against flat", "full", "flat", cases)
    print("   larger than the +88 before the repair:", one["a"] - one["b"] > 88)
    two = ask("2. PRIMARY flow against full", "flow", "full", cases)
    print("   holds:", two["a"] > two["b"] and max(two["p"], two["by"]) < 0.05)
    three = ask("3. turnflow against turn", "turnflow", "turn", cases)
    print("   holds:", three["a"] > three["b"] and three["p"] < 0.05)
    four = ask("4. two or more calls away: flow against flat", "flow", "flat", far)
    print("   holds:", four["a"] > four["b"] and four["p"] < 0.05)
    five = ask("5. no stack trace, a known log line: flow against flat", "flow", "flat", logs)
    print("   holds:", five["a"] > five["b"] and five["p"] < 0.05)
    new = {v: ask(f"{n}. {v} against flow", v, "flow", cases) for n, v in (("E1", "flowqueue"), ("E2", "turnqueue"))}
    order = sorted(new, key=lambda v: new[v]["p"])
    worst = 0
    for i, v in enumerate(order):
        worst = max(worst, min(1.0, (len(order) - i) * new[v]["p"]))
        print(f"   {v}: McNemar with Holm {worst:.2g}, holds:", new[v]["a"] > new[v]["b"] and max(worst, new[v]["by"]) < 0.05)

    print("\nDescription, not registered")
    for k in (1, 5, 10):
        ask(f"flow against flat, first {k}", "flow", "flat", cases, k)
    ask("two or more calls away and there is a way: flow against flat", "flow", "flat", [c for c in far if distance[c] < 9])
    ask("one call away: flow against flat", "flow", "flat", [c for c in cases if distance[c] < 2])
    ask("two or more calls away: full against flat", "full", "flat", far)
    for v, r in sorted(ranks.items(), key=lambda x: -sum(x[1].get(c, LAST) <= 10 for c in cases)):
        x = np.array([r.get(c, LAST) for c in cases])
        print(f"{v:12s} first 1, 5, 10, 20: {(x <= 1).sum():4d} {(x <= 5).sum():4d} {(x <= 10).sum():4d} {(x <= 20).sum():4d}")


if __name__ == "__main__":
    main()
