"""Recompute both carrier series from public tables without Apache or a JDK."""

import argparse
import csv
import lzma
from bisect import bisect_left
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

from inference import paired, save
from verify import read, tsv

MODES = ("base", "dispatch", "elements", "capture", "both")
BUILD = (
    "methods",
    "nodes",
    "edges",
    "parsed",
    "digest",
    "parent",
    "manifest",
    "roots_sha256",
)
FOLDERS = ("original", "chains")


def keyed(rows, columns):
    out = {}
    for row in rows:
        key = tuple(row[k] for k in columns)
        assert key not in out, key
        out[key] = row
    return out


def per_issue(rows):
    return {k[0]: r for k, r in keyed(rows, ["issue"]).items()}


def load(p, graphs):
    builds = per_issue(read(p / "build.csv"))
    assert (
        builds.keys() == graphs.keys()
        and len({r["classes"] for r in builds.values()}) == 1
    )
    links = defaultdict(Counter)
    dist = defaultdict(dict)
    marks = defaultdict(set)
    ranks = keyed(read(p / "ranks.csv"), ("issue", "mode"))
    assert set(ranks) == {(k, m) for k in graphs for m in MODES}
    for r in tsv(p / "links.tsv.gz"):
        k = r["issue"]
        pair = (
            r["kind"],
            *(
                int(r[side + "_" + field])
                for side in ("from", "to")
                for field in ("node", "method", "line")
            ),
        )
        for node, method, line in (pair[1:4], pair[4:]):
            assert (
                0 < node <= int(graphs[k]["nodes"])
                and 0 <= method <= int(graphs[k]["methods"])
                and line > 0
            )
        links[k][pair] += 1
    for k, b in builds.items():
        assert all(b[c] == graphs[k][c] for c in BUILD), k
        counts = Counter()
        for edge, n in links[k].items():
            counts[edge[0]] += n
        assert counts == Counter(
            element=int(b["element_edges"]),
            beforeInit=int(b["early_edges"]),
            factory=int(b.get("factory_edges", 0)),
        )
    for r in tsv(p / "distances.tsv.gz"):
        k, i = r["issue"], r["id"]
        assert k in builds and i not in dist[k]
        d = tuple(int(r[c]) for c in MODES)
        assert all(v == -1 or v > 0 for v in d), (k, i, d)
        for a, b in [(0, 1), (1, 2), (1, 3), (2, 4), (3, 4)]:
            assert d[a] < 0 or 0 < d[b] <= d[a]
        dist[k][i] = d
        if int(r["before_init"]):
            marks[k].add(i)
    for k in graphs:
        assert marks[k] == {str(e[2]) for e in links[k] if e[0] == "beforeInit"}
    return links, dist, marks, ranks


def check_scores(k, methods, truth, variant):
    _, dist, marks, ranks = variant
    prior = {r[1]: float(r[4] or 0) for r in methods}
    assert dist[k].keys() <= prior.keys()
    individual = defaultdict(dict)
    for j, m in enumerate(MODES):
        reached = {i: d[j] for i, d in dist[k].items() if d[j] > 0}

        def score(i, reached=reached):
            return prior[i] + (0.32 / (3 + reached[i]) if i in reached else 0)

        ordered = sorted(map(score, prior))
        for i in truth:
            individual[i][m] = len(ordered) - bisect_left(ordered, score(i))
        position = min(individual[i][m] for i in truth)
        expected = (
            len(reached),
            len(truth.intersection(reached)),
            len(marks[k]),
            len(truth & marks[k]),
            position,
            int(position <= 10),
        )
        actual = ranks[k, m]
        assert expected == tuple(
            int(actual[c])
            for c in ("reached", "targets", "early", "early_targets", "rank", "hit")
        ), (k, m)
    return individual


def compare(k, ref, methods, truth, orig, new, idx):
    names = {r[1]: r[2] for r in methods}
    assert len(names) == len(methods) == int(ref["pool"])
    assert len(truth) == int(ref["mapped"]) > 0
    blank = (-1,) * len(MODES)
    initial, updated = orig[1][k], new[1][k]
    for r in methods:
        i = r[1]
        a, b = initial.get(i, blank), updated.get(i, blank)
        assert a[0] == b[0] == int(r[idx])
        assert all(x < 0 or 0 < y <= x for x, y in zip(a, b))
    ranks = [check_scores(k, methods, truth, variant) for variant in (orig, new)]
    # Label-informed upper bounds. Only one true declaration gets a bonus,
    # leaving even the other true declarations at their prior scores.
    prior = {r[1]: float(r[4] or 0) for r in methods}
    scores = sorted(prior.values())

    def optimistic(i, bonus):
        return (
            len(scores)
            - bisect_left(scores, prior[i] + bonus)
            + int(prior[i] + bonus > prior[i])
        )

    # Cross-check ties and the displaced target against a direct scan.
    for i in truth:
        for extra in (0, 0.08):
            direct = 1 + sum(
                value >= prior[i] + extra
                for other, value in prior.items()
                if other != i
            )
            assert optimistic(i, extra) == direct
    assert min(optimistic(i, 0) for i in truth) == int(ref["initialized"])

    def bonus(d):
        return 0.32 / (3 + d) if d > 0 else 0

    bounds = {
        "issue": k,
        "repo": ref["repo"],
        "initialized": int(ref["initialized"]),
        "observed": int(new[3][k, "both"]["rank"]),
        "reach": int(new[3][k, "both"]["targets"]) > 0,
        "only_one": min(optimistic(i, bonus(updated.get(i, blank)[-1])) for i in truth),
        "one_hop_reached": min(
            optimistic(i, bonus(1) if updated.get(i, blank)[-1] > 0 else 0)
            for i in truth
        ),
        "one_hop_any": min(optimistic(i, bonus(1)) for i in truth),
    }
    assert (
        bounds["one_hop_any"]
        <= bounds["one_hop_reached"]
        <= bounds["only_one"]
        <= min(bounds["observed"], bounds["initialized"])
    )
    bounds["reach"] = int(bounds["reach"])

    original, chains = orig[0][k], new[0][k]
    assert original <= chains
    extra = chains - original
    if not extra:
        assert initial == updated

    def endpoint(i):
        return names[str(i)] if i else "(initializer)"

    witnesses = []
    for edge, n in sorted(chains.items()):
        kind, f, src, line1, t, dst, line2 = edge
        if kind != "beforeInit" and not extra[edge]:
            continue
        witnesses.append(
            {
                "issue": k,
                "kind": kind,
                "multiplicity": n,
                "added": extra[edge],
                "source": endpoint(src),
                "source_id": src,
                "source_node": f,
                "source_line": line1,
                "source_target": int(str(src) in truth),
                "sink": endpoint(dst),
                "sink_id": dst,
                "sink_node": t,
                "sink_line": line2,
                "sink_target": int(str(dst) in truth),
            }
        )
    diff = []
    for i in sorted(truth):
        row = {"issue": k, "method": names[i], "id": i}
        for name, d in zip(FOLDERS, (initial, updated)):
            row.update({name + "_" + m: v for m, v in zip(MODES, d.get(i, blank))})
        row["prior"] = prior[i]
        row["prior_rank"] = optimistic(i, 0)
        for name, positions in zip(FOLDERS, ranks):
            row.update({name + "_" + m + "_rank": positions[i][m] for m in MODES})
        row["one_hop_any"] = optimistic(i, bonus(1))
        diff.append(row)
    return witnesses, diff, bounds


def summarize(variants, ref):
    rows = []
    for old, m1, new, m2 in [
        (0, "base", 0, "dispatch"),
        (0, "dispatch", 0, "elements"),
        (0, "dispatch", 0, "capture"),
        (0, "base", 0, "both"),
        (0, "dispatch", 1, "dispatch"),
        (0, "both", 1, "both"),
        (1, "dispatch", 1, "elements"),
        (0, "base", 1, "both"),
    ]:
        pairs = [
            (r["repo"], variants[old][3][k, m1], variants[new][3][k, m2])
            for k, r in ref.items()
        ]
        for metric in ("targets", "hit"):
            values = [
                (p, int(int(a[metric]) > 0), int(int(b[metric]) > 0))
                for p, a, b in pairs
            ]
            rows.append(
                dict(
                    reference=FOLDERS[old] + "_" + m1,
                    experiment=FOLDERS[new] + "_" + m2,
                    metric="reach" if metric == "targets" else "top10",
                    rank_better=sum(
                        int(a["rank"]) > int(b["rank"]) for _, a, b in pairs
                    ),
                    rank_worse=sum(
                        int(a["rank"]) < int(b["rank"]) for _, a, b in pairs
                    ),
                    total_reached_before=sum(int(a["reached"]) for _, a, _ in pairs),
                    total_reached_after=sum(int(b["reached"]) for _, _, b in pairs),
                    **paired(values),
                )
            )
    return rows


def process(wave, write):
    path = Path("results") / wave
    root = path / "elements"
    ref = per_issue(r for r in read(path / "prior-audit.csv") if int(r["primary"]))
    assert len(ref) == {"ninth": 32, "tenth": 41}[wave]
    graphs = per_issue(
        r
        for r in read(path / "graphs.csv")
        if r["view"] == "prior" and r["issue"] in ref
    )
    assert graphs.keys() == ref.keys()
    assert (root / "probes.csv").read_bytes() == (
        root / "chains/probes.csv"
    ).read_bytes()
    variants = [load(p, graphs) for p in (root, root / "chains")]
    targets = defaultdict(set)
    for r in tsv(path / "targets.tsv.gz"):
        targets[r["issue"]].add(r["method"])
    seen = set()
    witnesses, delta, bounds = [], [], []
    with lzma.open(path / "methods.tsv.xz", "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        headers = next(reader)
        assert headers[:5] == ["issue", "id", "method", "production", "prior_score"]
        idx = headers.index("prior_deep_receiver")
        for k, it in groupby(reader, lambda r: r[0]):
            if k not in ref:
                continue
            assert k not in seen
            seen.add(k)
            methods = list(it)
            counts = Counter(r[2] for r in methods)
            truth = {r[1] for r in methods if r[2] in targets[k] and counts[r[2]] == 1}
            events, changed, bound = compare(k, ref[k], methods, truth, *variants, idx)
            witnesses.extend(events)
            delta.extend(changed)
            bounds.append(bound)
    assert seen == ref.keys()
    summary = summarize(variants, ref)
    for name, rows in [
        ("changes", summary),
        ("ceilings", bounds),
        ("witnesses", witnesses),
        ("target-distances", delta),
    ]:
        out = root / (name + ".csv")
        if write:
            save(out, rows)
        assert read(out) == [{k: str(v) for k, v in row.items()} for row in rows]
    print(
        wave,
        len(ref),
        "reports",
        sum(int(r["pool"]) for r in ref.values()),
        "candidates",
        len(delta),
        "target methods",
        len(witnesses),
        "witnesses",
        len(ref) * 10,
        "ranks checked",
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--wave", choices=("ninth", "tenth"))
    args = parser.parse_args()
    for wave in [args.wave] if args.wave else ["ninth", "tenth"]:
        process(wave, args.write)
