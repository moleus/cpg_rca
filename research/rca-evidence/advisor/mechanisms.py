"""Exploratory controls after the original comparisons. Project clusters are the units for resampling."""

from common_a import AD, CACHE, read, write, by, indexed
from risk import hit, sections
from cv import matrix, c
from fsm_lab import build, Machine
from scipy.stats import beta
import gzip, numpy as np, json
from collections import Counter
import math


def matched():
    meta = indexed(read("casebook.csv"))
    out = []
    for repo in sorted(by(meta.values(), "repo")):
        x, y = matrix(repo)
        keys, bounds = json.loads((CACHE / (repo + ".json")).read_bytes())
        for k, i, j in zip(keys, bounds, bounds[1:]):
            if not int(meta[k]["hard_clean"]):
                continue
            u = x[i:j]
            gold = y[i:j]
            length = c(u, "end") - c(u, "start") + 1
            same_bin = np.floor(np.log2(length))
            for idx in np.where(gold)[0]:
                for label, mask in [
                    ("other", ~gold),
                    ("length", ~gold & (same_bin == same_bin[idx])),
                    (
                        "file_length",
                        ~gold & (same_bin == same_bin[idx]) & (u[:, 0] == u[idx, 0]),
                    ),
                ]:
                    if not mask.sum():
                        continue
                    rec = dict(
                        repo=repo,
                        issue=k,
                        file=u[idx, 0],
                        byte=u[idx, 1],
                        kind=label,
                        controls=mask.sum(),
                    )
                    for feature in ["todo", "writes", "conditions", "changes", "match"]:
                        z = c(u, feature) > 0
                        rec[feature] = int(z[idx])
                        rec[feature + "_other"] = round(float(z[mask].mean()), 7)
                    out.append(rec)
    write("matched.csv", out)


def ci(v):
    groups = sorted(v)
    a = np.array([v[g] for g in groups])
    idx = np.random.default_rng(42).integers(len(groups), size=(10000, len(groups)))
    agg = a[idx].sum(1)
    rates = agg[:, 0] / agg[:, 1]
    return [
        round(100 * t, 3)
        for t in (a[:, 0].sum() / a[:, 1].sum(), *np.quantile(rates, [0.025, 0.975]))
    ]


def describe():
    pairs = []
    fracs = []
    for cat, part in by(read("matched.csv"), "kind").items():
        for label in ["todo", "writes", "conditions", "changes", "match"]:
            t = {
                k: [
                    (np.mean([int(r[label]) for r in grp])),
                    np.mean([float(r[label + "_other"]) for r in grp]),
                ]
                for k, grp in by(part, "issue").items()
            }
            d = {
                repo: {r["issue"] for r in rs} for repo, rs in by(part, "repo").items()
            }
            diff, lo, hi = ci(
                {
                    repo: [math.fsum(t[k][0] - t[k][1] for k in g), len(g)]
                    for repo, g in d.items()
                }
            )
            pairs.append(
                dict(
                    matched=cat,
                    feature=label,
                    issues=len(t),
                    targets=len(part),
                    target_pct=round(100 * np.mean([a[0] for a in t.values()]), 3),
                    control_pct=round(100 * np.mean([a[1] for a in t.values()]), 3),
                    pp=diff,
                    lo=lo,
                    hi=hi,
                )
            )
    write("marker_effect.csv", pairs)
    for name, g in sections(read("casebook.csv")):
        if not g:
            continue
        for signal in [
            "text",
            "jvm",
            "graph",
            "gate",
            "fusion",
            "anchored",
            "ambiguous",
            "cut_hint",
            "timed",
            "request_hint",
            "thread_hint",
            "units",
            "can_graph",
        ]:

            def f(r):
                return (
                    hit(r, signal)
                    if signal in ["text", "jvm", "graph", "gate", "fusion"]
                    else int(int(r[signal]) > 0)
                )

            n = len(g)
            ok = sum(map(f, g))
            pct, lo, hi = ci(
                {repo: [sum(map(f, rs)), len(rs)] for repo, rs in by(g, "repo").items()}
            )
            lower = beta.ppf(0.025, ok, n - ok + 1) if ok else 0
            upper = beta.ppf(0.975, ok + 1, n - ok) if ok < n else 1
            fracs.append(
                dict(
                    group=name,
                    signal=signal,
                    n=n,
                    count=ok,
                    pct=pct,
                    lo=lo,
                    hi=hi,
                    iid_lo=round(100 * lower, 3),
                    iid_hi=round(100 * upper, 3),
                )
            )
    write("uncertainty.csv", fracs)


def order():
    # Keep one representative per (report,method). Compare constraints with the same bags of events.
    out = []
    with gzip.open(AD / "programs.jsonl.gz") as f:
        for r in map(json.loads, f):
            obs = r["observed"]
            if len(obs) < 2:
                continue
            m = Machine(build(r["program"]))

            def evaluate(events):
                states = m.live
                for xs in events:
                    states = m.close(set().union(*(m.advance(states, x) for x in xs)))
                return int(bool(states & m.accepting))

            # min number of observed events which also need to be removed for a subsequence match
            paths = {q: 0 for q in m.live}
            for xs in obs:
                updated = {q: t + 1 for q, t in paths.items()}
                for q, v in paths.items():
                    ns = m.close(set().union(*(m.advance({q}, x) for x in xs)))
                    for s in ns:
                        updated[s] = min(updated.get(s, len(obs)), v)
                paths = updated
            k = min((v for q, v in paths.items() if q in m.accepting), default=len(obs))
            assert (k == 0) == bool(evaluate(obs))
            out.append(
                dict(
                    issue=r["issue"],
                    repo=r["repo"],
                    sha=r["sha"],
                    byte=r["byte"],
                    n=len(obs),
                    unique=len({tuple(t) for t in obs}),
                    different=int(obs != obs[::-1]),
                    forward=evaluate(obs),
                    reverse=evaluate(obs[::-1]),
                    remove=k,
                )
            )
    write("order.csv", out)
    print(
        "order incl. 4 over-cap if multi-event",
        len(out),
        Counter((r["different"], r["forward"], r["reverse"]) for r in out),
    )
    print(Counter(r["remove"] for r in out).most_common(8))


if __name__ == "__main__":
    import sys

    if "--build" in sys.argv:
        matched()
    describe()
    order()
