"""Resolve body-only ties with other unambiguous templates. Compare held-out header vs patch."""

import json
import random
import sys
from collections import Counter, defaultdict

from scope import (
    TMP,
    all_matches,
    cases,
    groups,
    labels,
    load,
    read,
    targets,
    tree,
    write,
)
from compare import display, first, rank
from routing import Resolver
from study import combine
from views import parse

DRAWS = 199
MODES = "equal level packet nearby before after types context header".split()


def basename(p):
    return p.rsplit("/", 1)[-1][:-5]


def best(options):
    return [m for m in options if m[0] == options[0][0]]


def seeds(options):
    # one source per distinct phrase and event. Keep positions for ordering tests.
    return [
        (i, g[0][1], frozenset(m[6] for m in g))
        for i, g in enumerate(options)
        if g and len({m[1] for m in g}) == 1
    ]


def adjacent(resolver, m):
    _, p, mid, *_ = m
    f = resolver.paths.index(p)
    sha = resolver.files[f]
    _, defs, calls, _ = resolver.blob(sha)
    owner, method, n, *_ = defs[mid]
    touched = set()
    if owner:
        touched.update(
            resolver.paths[t[0]] for t in resolver.targets("C", owner, method, n)
        )
    for ix, _, _, owner, method, n in calls:
        if (
            ix == mid
            and owner
            and method
            not in ("debug", "info", "trace", "log", "error", "warn", "fatal")
        ):
            touched.update(
                resolver.paths[t[0]] for t in resolver.targets("D", owner, method, n)
            )
    return touched - {p}


def related(p, q, neighbors, typed=True):
    if p == q:
        return 4
    if typed and q in neighbors:
        return 3
    a, b = p.rsplit("/", 1)[0], q.rsplit("/", 1)[0]
    if a == b:
        return 2
    if "/src/" in a and a.split("/src/")[0] == b.split("/src/")[0]:
        return 1
    return 0


def credit(scores, truth):
    best = max(scores.values())
    winners = {p for p, v in scores.items() if v == best}
    return len(winners & truth) / len(winners)


def single(scores, truth):
    return int(credit(scores, truth) == 1)


def maximum(scores):
    v = max(scores.values())
    return {p for p in scores if scores[p] == v}


def weigh(candidates, e, side, at, neighbors):
    paths = {m[1] for m in candidates}
    lev = {
        p: int(any(m[1] == p and m[5].upper() == e.level for m in candidates))
        for p in paths
    }
    scores = {name: {} for name in MODES}
    for p in sorted(paths):
        scores["equal"][p] = 0
        scores["level"][p] = lev[p]
        scores["header"][p] = (int(basename(p) == e.cls and bool(e.cls)), lev[p])
        for kind, before, after, typed, ordered in [
            ("packet", True, True, False, False),
            ("nearby", True, True, False, True),
            ("before", True, False, True, True),
            ("after", False, True, True, True),
            ("types", True, True, True, False),
            ("context", True, True, True, True),
        ]:
            # One strongest neighbor per independent template, favor nearby events.
            by_template = Counter()
            for j, q, h in side:
                if (j < at and before) or (j > at and after):
                    v = related(p, q, neighbors[p], typed)
                    by_template[h] = max(
                        by_template[h], v / (abs(j - at) if ordered else 1)
                    )
            scores[kind][p] = (lev[p], round(sum(by_template.values()), 8))
    return scores


def nulls(candidates, e, side, at, n, adj, truth, pool, paths, rng):
    # Keep anchor fixed. Randomize all other positions including unmatched gaps.
    opts = sorted({m[1] for m in candidates})
    lev = weigh(candidates, e, [], at, adj)["level"]

    def simulate(other):
        out = {}
        for p in opts:
            top = Counter()
            for j, q, h in other:
                top[h] = max(top[h], related(p, q, adj[p]) / abs(j - at))
            out[p] = (lev[p], round(sum(top.values()), 8))
        return credit(out, truth)

    empty = credit(lev, truth)
    if not side:
        return [empty] * DRAWS, [empty] * DRAWS
    positions = [i for i in range(n) if i != at]
    perm = []
    different = []
    for _ in range(DRAWS):
        new_pos = rng.sample(positions, len(side))
        perm.append(simulate([(j, q, h) for j, (_, q, h) in zip(new_pos, side)]))
        if pool:
            donor = rng.choice(pool)
            fake = [
                (j, q, h)
                for (j, _, _), (q, h) in zip(side, rng.choices(donor, k=len(side)))
                if q in paths
            ]
            different.append(simulate(fake))
        else:
            different.append(empty)
    return perm, different


def run():
    data = labels()
    lexical = load()
    logs = json.loads((TMP / "logs.json").read_bytes())
    ties = []
    file_rows = []
    counts = []
    sim = []
    for repo, raw in all_matches():
        resolver = Resolver(repo)
        eq = {k: [best(g) for g in rows] for k, rows in raw.items()}
        unique = {k: seeds(rows) for k, rows in eq.items()}
        for c in cases(repo):
            k = c["key"]
            rng = random.Random("ambiguity-v1:" + k)
            meta = dict(issue=k, repo=repo, split=c["split"])
            paths = {p: i for i, p in enumerate(tree(c))}
            names = {basename(p) for p in paths}
            gold = targets(data[k], paths)
            rows = eq[k]
            selected = defaultdict(Counter)
            memo = {}
            initialized = False
            n = 0
            for i, g in enumerate(rows):
                e = parse(logs[k][i])
                opts = {m[1] for m in g}
                known = e.cls in names
                truth = {p for p in opts if basename(p) == e.cls}
                counts.append(
                    dict(
                        **meta,
                        event=i,
                        known=int(known),
                        hit=int(bool(truth)),
                        n_files=len(opts),
                        n_methods=len({(m[1], m[2]) for m in g}),
                        n_sites=len(g),
                        complete=g[0][0][2] if g else 0,
                    )
                )
                if not g:
                    continue
                sig = {m[6] for m in g}
                side = [
                    (j, q, h)
                    for j, q, h in unique[k]
                    if j != i and not sig.intersection(h)
                ]
                adj = defaultdict(set)
                if len(opts) > 1:
                    n += 1
                    if side:
                        if not initialized:
                            resolver.select(tree(c))
                            initialized = True
                        for m in g:
                            token = (m[1], m[2])
                            if token not in memo:
                                memo[token] = adjacent(resolver, m)
                            adj[m[1]].update(memo[token])
                    scores = weigh(g, e, side, i, adj)
                    if known:
                        # Donors from the same repo, different ticket. Remove same templates.
                        pool = [
                            [(q, h) for _, q, h in others if not sig.intersection(h)]
                            for donor, others in unique.items()
                            if donor != k and others
                        ]
                        perm, fake = nulls(
                            g,
                            e,
                            side,
                            i,
                            len(rows),
                            adj,
                            truth,
                            [a for a in pool if a],
                            paths,
                            rng,
                        )
                        rec = dict(
                            **meta,
                            event=i,
                            options=len(opts),
                            in_set=int(bool(truth)),
                            others=len(side),
                            line=int(bool(e.line)),
                        )
                        rec.update(
                            {
                                name: credit(v, truth)
                                for name, v in scores.items()
                                if name != "header"
                            }
                        )
                        rec.update(
                            {
                                "certain_" + name: single(v, truth)
                                for name, v in scores.items()
                                if name != "header"
                            }
                        )
                        rec.update(shuffled=sum(perm) / DRAWS, other=sum(fake) / DRAWS)
                        ties.append(rec)
                        sim.append(
                            {
                                **meta,
                                "event": i,
                                **{f"per{j}": v for j, v in enumerate(perm)},
                            }
                        )
                else:
                    scores = {name: {next(iter(opts)): 1} for name in MODES}
                for name, sc in scores.items():
                    winners = maximum(sc)
                    for p in sorted(winners):
                        token = (paths[p], tuple(sorted(sig)))
                        selected[name][token] = max(
                            selected[name][token], 1 / len(winners)
                        )
            rec = dict(**meta, ties=n)
            for view in ("full", "body"):
                rec[view] = first(lexical[k][view], gold)
            for mode in MODES:
                votes = Counter()
                for (idx, _), v in selected[mode].items():
                    votes[idx] += v
                rec[mode] = rank(votes, gold)
                for view in ("full", "body"):
                    rec[view + "_" + mode] = first(
                        combine(lexical[k][view], votes), gold
                    )
            file_rows.append(rec)
        print(repo, len(ties), flush=True)
        resolver.blob.cache_clear()
        resolver.hits.cache_clear()
    for name, items in [
        ("ambiguity", counts),
        ("proxy", ties),
        ("order_null", sim),
        ("choice", file_rows),
    ]:
        write(name + ".csv", items)


def mean_ticket(rows, name):
    by = defaultdict(list)
    for r in rows:
        by[r["issue"]].append(float(r[name]))
    return sum(sum(vals) / len(vals) for vals in by.values()) / len(by) if by else 0


def summary():
    for split, events in groups(read("ambiguity.csv")):
        print(
            split, "events", len(events), "known", sum(int(x["known"]) for x in events)
        )
        for kind in ["n_files", "n_methods", "n_sites"]:
            print(
                kind,
                "matched / ties / issues with ties",
                sum(int(r[kind]) > 0 for r in events),
                sum(int(r[kind]) > 1 for r in events),
                len({r["issue"] for r in events if int(r[kind]) > 1}),
            )
        for label, check in [
            ("all", lambda n: True),
            ("unique", lambda n: n == 1),
            ("multiple", lambda n: n > 1),
        ]:
            rows = [r for r in events if int(r["known"]) and check(int(r["n_files"]))]
            print(
                label,
                "class in set / known",
                sum(int(r["hit"]) for r in rows),
                len(rows),
            )
        rows = [r for r in read("proxy.csv") if r["split"] == split]
        for extra in [False, True]:
            sample = [r for r in rows if not extra or int(r["others"])]
            print(
                "proxy",
                "with context" if extra else "all",
                "events / tickets",
                len(sample),
                len({r["issue"] for r in sample}),
            )
            print(
                "macro within tickets",
                [
                    (x, round(mean_ticket(sample, x), 4))
                    for x in [
                        *MODES[:-1],
                        "shuffled",
                        "other",
                        "certain_level",
                        "certain_context",
                    ]
                ],
            )
            keys = {(r["issue"], r["event"]) for r in sample}
            null = [
                r for r in read("order_null.csv") if (r["issue"], r["event"]) in keys
            ]
            vals = [mean_ticket(null, f"per{j}") for j in range(DRAWS)]
            print(
                "one-sided order simulation",
                (1 + sum(v >= mean_ticket(sample, "context") - 1e-10 for v in vals))
                / (1 + DRAWS),
            )
        files = [r for r in read("choice.csv") if r["split"] == split]
        for sub in [files, [r for r in files if int(r["ties"])]]:
            display(sub, MODES, "equal")
            for view in ("body", "full"):
                display(
                    sub,
                    [view]
                    + [
                        view + "_" + m
                        for m in ("equal", "level", "types", "context", "header")
                    ],
                    view + "_equal",
                )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    summary()
