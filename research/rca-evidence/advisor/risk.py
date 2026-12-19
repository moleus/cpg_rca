"""Out-of-repository diagnostics. All stratification occurs AFTER prediction."""

from common_a import read, write, cases, by, indexed, jsondata
from collections import Counter
import math
import numpy as np
from scipy.stats import binomtest
from itertools import product

MODELS = "text text_common calls headers jvm jvm_common graph no_edges no_logger no_frame shuffle markers edits structure history measures placebo gate gate_flow gate_all fallback soft mask fusion redundant hybrid history_soft".split()
FAMILY = "text headers jvm graph history measures".split()


def hit(r, m="graph", n=10):
    return int(0 < int(r[m]) <= n)


def prepare():
    meta, ev, pri = (
        cases(),
        indexed(read("evidence.csv")),
        indexed(read("priority.csv")),
    )
    sites = {
        r["issue"]: [(s["event"], s["sig"]) for s in r["sites"]]
        for r in jsondata("features")
    }
    rows = read("cv.csv")
    quality = []
    for repo, rr in by(rows, "repo").items():
        rr.sort(key=lambda r: (ev[r["issue"]]["created"], r["issue"]))
        prev = []
        freq = Counter()
        for r in rr:
            k = r["issue"]
            a = meta[k]
            e = ev[k]
            p = pri[k]
            assert p["created"] == e["created"] and p["resolution"] == e["resolved"]
            now = p["created"]
            hist = [b for time, b in prev if time < now]
            known = set().union(*hist)
            obs = sites[k]
            u = {sig for i, sig in obs}
            n = len(set(i for i, sig in obs))
            counts = Counter(i for i, sig in obs)
            novel = (
                "unmatched"
                if not u
                else "unseen"
                if u.isdisjoint(known)
                else "seen"
                if u <= known
                else "mixed"
            )
            freq.update(u)
            r.update(
                {
                    t: a[t]
                    for t in "cohort hard_clean strict_clean split targets matched_stack events cut_hint unmodified timed request_hint thread_hint strict template_group".split()
                }
            )
            r.update(
                priority=p["priority"],
                high=int(p["priority"] in ("Blocker", "Critical", "Urgent")),
                days=round(int(p["seconds"]) / 86400, 6),
                n_previous=len(hist),
                novelty=novel,
                unseen=len(u - known),
                templates=len(u),
                anchored=n,
                ambiguous=sum(v > 1 for v in counts.values()),
                log_lines=e["lines"],
                distinct=e["distinct"],
                hints=e["metric_names"],
            )
            assert n <= int(r["events"])
            prev.append((e["resolved"], u))
        c = sum(freq.values())
        quality.append(
            dict(
                repo=repo,
                n=len(rr),
                events=sum(int(r["events"]) for r in rr),
                mapped=sum(r["anchored"] for r in rr),
                ambiguous=sum(r["ambiguous"] for r in rr),
                with_match=sum(r["anchored"] > 0 for r in rr),
                templates=len(freq),
                single_report=sum(v == 1 for v in freq.values()),
                effective=round(
                    math.exp(-sum(v / c * math.log(v / c) for v in freq.values())), 2
                ),
            )
        )
    write("quality.csv", quality)
    write("casebook.csv", rows)
    return rows


def sections(rows):
    clean = [r for r in rows if int(r["hard_clean"])]
    yield "all", rows
    yield "mapped", [r for r in rows if int(r["targets"])]
    yield (
        "earlier928",
        [r for r in rows if r["cohort"] == "hard" and r["split"] != "dev"],
    )
    yield "strict", [r for r in rows if int(r["strict_clean"])]
    yield "clean", clean
    for name, pred in [
        (
            "prior50_unseen",
            lambda r: r["novelty"] == "unseen" and int(r["n_previous"]) >= 50,
        ),
        (
            "prior50_seen",
            lambda r: r["novelty"] == "seen" and int(r["n_previous"]) >= 50,
        ),
        ("high", lambda r: int(r["high"])),
        ("other_priority", lambda r: not int(r["high"])),
        ("long", lambda r: float(r["days"]) >= 90),
        ("short", lambda r: float(r["days"]) < 90),
        ("many", lambda r: int(r["log_lines"]) >= 10),
        ("one", lambda r: int(r["log_lines"]) == 1),
        ("units", lambda r: int(r["units"])),
        ("no_units", lambda r: not int(r["units"])),
        ("no_stack", lambda r: not int(r["matched_stack"])),
        ("stack", lambda r: int(r["matched_stack"])),
        ("ambiguous", lambda r: int(r["ambiguous"])),
        ("multi", lambda r: int(r["anchored"]) >= 2),
        ("triple", lambda r: int(r["anchored"]) >= 3),
        ("stable", lambda r: int(r["unmodified"])),
        ("one_target", lambda r: int(r["targets"]) == 1),
        ("cut_hint", lambda r: int(r["cut_hint"])),
        ("no_hint", lambda r: not int(r["cut_hint"])),
    ]:
        yield name, [r for r in clean if pred(r)]
    yield from sorted(by(clean, "novelty").items())
    yield from sorted(by(clean, "repo").items())


def diff(row, repo):
    groups = sorted(set(repo))
    z = np.array([[sum(row[repo == j]), sum(repo == j)] for j in groups])
    d = z[:, 0]
    m = len(z)
    idx = np.random.default_rng(411).integers(m, size=(5000, m))
    u = z[idx].sum(1)
    lo, hi = np.quantile(u[:, 0] / u[:, 1] * 100, [0.025, 0.975])
    plus, minus = int((row > 0).sum()), int((row < 0).sum())
    p = binomtest(plus, plus + minus).pvalue if plus + minus else 1.0
    flip = np.mean(abs(np.array(list(product([-1, 1], repeat=m))) @ d) >= abs(d.sum()))
    return dict(
        n=len(row),
        wins=plus,
        losses=minus,
        pp=round(100 * np.mean(row), 3),
        low=round(lo, 3),
        high=round(hi, 3),
        projects=m,
        better=int(sum(d > 0)),
        worse=int(sum(d < 0)),
        p_pair=round(p, 8),
        p_cluster=round(flip, 6),
    )


def stats(rows):
    results = []
    contrasts = []
    reach = []
    joint = []
    for slice_, grp in sections(rows):
        if not grp:
            continue
        repo = np.array([r["repo"] for r in grp])
        scores = {}
        for m in MODELS:
            ranks = np.array([int(r[m]) for r in grp])
            ranks[ranks == 0] = 10**8
            scores[m] = (ranks <= 10).astype(int)
            results.append(
                dict(
                    group=slice_,
                    m=m,
                    n=len(grp),
                    **{"k" + str(k): sum(ranks <= k) for k in [1, 3, 10, 30]},
                    mrr30=round(np.mean((ranks <= 30) / ranks), 6),
                )
            )
        for m in "text calls headers jvm graph gate gate_flow gate_all todo debt_file frame metric".split():
            reach.append(
                dict(
                    group=slice_,
                    pool=m,
                    n=len(grp),
                    any=sum(int(r["n_" + m]) > 0 for r in grp),
                    size=sum(int(r["n_" + m]) for r in grp),
                    possible=sum(int(r["can_" + m]) for r in grp),
                )
            )
        for names in [
            FAMILY,
            ["text", "headers", "jvm", "history"],
            ["jvm", "graph", "history", "measures"],
            ["graph", "jvm"],
            ["graph", "measures"],
        ]:
            h = np.array([scores[m] for m in names])
            joint.append(
                dict(
                    group=slice_,
                    models="+".join(names),
                    n=len(grp),
                    any=sum(h.max(0)),
                    all=sum(h.min(0)),
                    expected_independent=round(
                        len(grp) * (1 - np.prod(1 - h.mean(1))), 3
                    ),
                    majority=sum(h.sum(0) > len(h) / 2),
                    exactly_one=sum(h.sum(0) == 1),
                )
            )
        if slice_ not in [
            "clean",
            "all",
            "mapped",
            "strict",
            "earlier928",
            "high",
            "long",
            "units",
            "stack",
            "no_stack",
            "prior50_unseen",
            "prior50_seen",
        ]:
            continue
        for b, t in [
            z.split("/")
            for z in "text/calls calls/headers headers/graph jvm/graph jvm_common/graph no_edges/graph shuffle/graph graph/history graph/edits graph/structure graph/markers history/measures placebo/measures graph/gate gate/gate_flow graph/fallback graph/soft graph/fusion jvm/fusion graph/redundant graph/mask graph/hybrid".split()
        ]:
            contrasts.append(
                dict(group=slice_, old=b, new=t, **diff(scores[t] - scores[b], repo))
            )
    for f, rs in [
        ("scores", results),
        ("reach", reach),
        ("joint", joint),
        ("contrasts", contrasts),
    ]:
        write(f + ".csv", rs)


def cost(rows):
    risk = []
    budgets = []
    for name, rr in sections(rows):
        if name not in ("all", "clean", "strict"):
            continue
        for m in [
            "text",
            "jvm",
            "graph",
            "gate",
            "gate_flow",
            "fallback",
            "history",
            "measures",
            "fusion",
            "redundant",
        ]:
            for factor in [1, 5, 20, 100]:
                w = np.array([factor if int(r["high"]) else 1 for r in rr])
                risk.append(
                    dict(
                        group=name,
                        model=m,
                        factor=factor,
                        miss=int(np.dot(w, [1 - hit(r, m) for r in rr])),
                        total=int(w.sum()),
                    )
                )
        for key in [
            "uniform",
            "random_expected",
            "confidence_graph",
            "gap_graph",
            "text_graph_overlap",
            "jvm_graph_overlap",
            "high_first",
            "oracle",
        ]:
            total = saved = priority = 0.0
            for project, sub in by(rr, "repo").items():

                def score(r):
                    if key == "oracle":
                        return -int(10 < int(r["graph"]) <= 30)
                    if key == "high_first":
                        return -int(r["high"])
                    return float(r.get(key, 0))

                for i, r in enumerate(
                    sorted(sub, key=lambda r: (score(r), r["issue"]))
                ):
                    k = min(20, max(4 * len(sub) - 20 * i, 0))
                    total += 10 + k
                    if key == "random_expected":
                        b, rest = divmod(4 * len(sub), 20)
                        ok = hit(r) + (
                            (hit(r, n=30) - hit(r)) * b + hit(r, n=10 + rest) - hit(r)
                        ) / len(sub)
                    else:
                        ok = hit(r, n=14 if key == "uniform" else 10 + k)
                    saved += ok
                    priority += ok * int(r["high"])
            assert total == 14 * len(rr)
            budgets.append(
                dict(
                    group=name,
                    n=len(rr),
                    policy=key,
                    budget=int(total),
                    hits=round(saved, 2),
                    high_hits=round(priority, 2),
                )
            )
    write("cost.csv", risk)
    write("budget.csv", budgets)


if __name__ == "__main__":
    rs = prepare()
    stats(rs)
    cost(rs)
