"""Write a paired all-method numerical replay and independently check the six rankings."""

import argparse
import csv
import gzip
import hashlib
import json
import lzma
import re
import sys
from collections import Counter
from contextlib import nullcontext
from itertools import groupby, pairwise
from pathlib import Path

from inference import save
from verify import read, tsv

variants = ["initialized", "distance", "stored", "supplied", "constant", "combined"]
views = ("prior", "all")
fields = [
    "role",
    "values",
    "receiver",
    "deep_values",
    "deep_receiver",
    "raw_exact",
    "raw_methods",
    "store",
    "supply",
    "literal",
]
controls = ["deep_values", "deep_receiver", "raw_exact", "raw_methods"]


def flags(start, tree):
    if not start:
        return (0, 0, 0)
    kinds = []
    i = start
    while i:
        i, op, _ = tree[i]
        if i:
            kinds.append(op)
        assert len(kinds) <= 24
    stored = ("store", "load") in pairwise(kinds)
    direct = stored and kinds[0] == "argument"
    constant = direct and bool(
        re.search(r"/(?:literal/|read/[A-Z][A-Z_0-9]*$)", tree[start][2])
    )
    return tuple(map(int, (stored, direct, constant)))


def load_snapshot(path, metadata):
    body = path.read_bytes()
    assert hashlib.sha256(body).hexdigest() == metadata["sha256"]
    trees = {}
    rows = {}
    extra = {}
    headers = None
    digest = None
    with gzip.open(path, "rt") as f:
        for line in f:
            if not line.startswith(("P\t0\t", "R\t", "Z\t", "D\t")):
                continue
            r = line.rstrip("\n").split("\t")
            if r[0] == "P":
                trees[int(r[2])] = (int(r[3]), r[4], r[5])
            elif r[0] == "R":
                i = int(r[1])
                assert len(rows) + 1 == i
                rows[i] = (
                    r[2],
                    int(r[9]),
                    int(r[10]),
                    int(r[12]),
                    *flags(int(r[11]), trees),
                )
            elif r[0] == "Z":
                if r[1] == "0":
                    headers = [r.index(k) for k in controls]
                else:
                    extra[int(r[1])] = tuple(int(r[j]) for j in headers)
            else:
                digest = r[1]
    assert len(rows) == metadata["methods"] and digest == metadata["digest"] and headers
    out = {}
    for i, (name, role, d, e, *bits) in rows.items():
        deeper = extra.get(i, (-1,) * 4)
        assert d == (deeper[0] if deeper[0] <= 24 else -1) and e == (
            deeper[1] if deeper[1] <= 24 else -1
        )
        out[i] = (name, (role, d, e, *deeper, *bits))
    return out


COUNTS = {"ninth": 215, "tenth": 180, "eleventh": 313, "twelfth": 178, "thirteenth": 91, "fourteenth": 466, "fifteenth": 91, "sixteenth": 27, "seventeenth": 81, "eighteenth": 35}


def extract(work, dest, wave="ninth", features_only=False):
    from source import prod as original

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    try:
        from atlas.target_paths import production_for
    finally:
        sys.path.pop(0)
    prod = production_for(wave, original)

    work = work / ("prospective" if wave == "ninth" else "prospective-" + wave)
    stats = []
    meta = read(work / ("root-counts.csv" if features_only else "eligibility.csv"))
    assert len(meta) == COUNTS[wave]
    with (
        lzma.open(dest / "methods.tsv.xz", "wt", preset=3, encoding="utf-8") as o,
        (nullcontext() if features_only else gzip.open(dest / "targets.tsv.gz", "wt")) as labels,
    ):
        w = csv.writer(o, delimiter="\t", lineterminator="\n")
        w.writerow(
            [
                "issue",
                "id",
                "method",
                "production",
                "prior_score",
                *(v + "_" + f for v in views for f in fields),
            ]
        )
        if labels is not None:
            labels.write("issue\tmethod\n")
        for r in meta:
            key = r["issue"]
            base = {
                p["method"]: p["initialized"]
                for p in tsv(work / "prior" / (key + "-features.tsv.gz"))
            }
            if labels is not None:
                targets = {
                    t["method"] for t in tsv(work / "prior" / (key + "-targets.tsv.gz"))
                }
                assert len(base) == int(r["pool"]) and len(targets) == int(r["gold"])
                for name in sorted(targets):
                    labels.write(key + "\t" + name + "\n")
            snapshots = []
            for v in views:
                folder = work / ("graphs-" + v)
                m = json.loads((folder / (key + ".all.json")).read_text())
                assert key == m["issue"] and m["repo"] == r["repo"]
                stats.append(dict(view=v, **m))
                snapshots.append(load_snapshot(folder / (key + ".all.tsv.gz"), m))
            for field in (
                "digest",
                "manifest",
                "nodes",
                "edges",
                "methods",
                "parent",
                "tree",
                "parsed",
                "version",
            ):
                assert stats[-1][field] == stats[-2][field], (key, field)
            a, b = snapshots
            assert a.keys() == b.keys()
            seen = set()
            for i, (name, f) in a.items():
                assert b[i][0] == name
                w.writerow(
                    [
                        key,
                        i,
                        name,
                        int(prod(name.rsplit(":", 1)[0])),
                        base.get(name, ""),
                        *f,
                        *b[i][1],
                    ]
                )
                seen.add(name)
            missing = [0, -1, -1, -1, -1, -1, -1, 0, 0, 0]
            for j, name in enumerate(sorted(base.keys() - seen)):
                w.writerow(
                    [
                        key,
                        "u" + str(j + 1),
                        name,
                        int(prod(name.rsplit(":", 1)[0])),
                        base[name],
                        *missing,
                        *missing,
                    ]
                )
    keys = sorted({k for r in stats for k in r})
    save(dest / "graphs.csv", [{k: r.get(k, 0) for k in keys} for r in stats])


def audit(rows, indices, targets, ref, v):
    counts = Counter(r[2] for r in rows)
    hit = [i for i, r in enumerate(rows) if r[2] in targets and counts[r[2]] == 1]
    assert len(rows) == int(ref["pool"]) and len(hit) == int(ref["mapped"])
    idx = [indices[v + "_" + x] for x in fields]
    arrays = [[] for _ in variants]
    active = []
    target = []
    levels = Counter()
    for i, r in enumerate(rows):
        role, _, d, _, _, _, _, s, a, l = (int(r[j]) for j in idx)
        score = float(r[4] or 0)
        if role or not int(r[3]):
            s = a = l = 0
        assert l <= a <= s
        levels["store"] += s
        levels["argument"] += a
        levels["literal"] += l
        if d > 0 and r[4] and counts[r[2]] == 1:
            active.append(score)
            if r[2] in targets:
                target.append(score)
        for t, x in zip(
            arrays,
            (
                score,
                score + (0.32 / (3 + d) if d > 0 else 0),
                score + 0.20 * s,
                score + 0.25 * a,
                score + 0.30 * l,
                score + 0.04 * s + 0.08 * a + 0.18 * l,
            ),
            strict=True,
        ):
            t.append(x)
    for k, value in levels.items():
        assert int(ref[k]) == value
    for model, all_scores in zip(variants, arrays, strict=True):
        best = max((all_scores[i] for i in hit), default=None)
        predicted = 0 if best is None else sum(score >= best for score in all_scores)
        assert predicted == int(ref[model]), (
            ref["issue"],
            v,
            model,
            predicted,
            ref[model],
        )
    assert len(active) == int(ref["hard_pool"]) and len(target) == int(
        ref["hard_targets"]
    )
    best = max(target, default=None)
    hard = sum(x >= best for x in active) if best is not None else 0
    assert hard == int(ref["hard"])
    for col in ["values", "receiver", *controls]:
        observed = sum(int(rows[i][indices[v + "_" + col]]) > 0 for i in hit)
        assert observed == int(ref[col + "_targets"]), (ref["issue"], v, col)


def verify(folder, wave="ninth"):
    source = {r["issue"]: r for r in read(folder / "eligibility.csv")}
    values = {
        v: {r["issue"]: r for r in read(folder / (v + "-audit.csv"))} for v in views
    }
    stats = {(r["issue"], r["view"]): r for r in read(folder / "graphs.csv")}
    assert len(source) == COUNTS[wave] and len(stats) == 2 * len(source)
    gold = {k: set() for k in source}
    for r in tsv(folder / "targets.tsv.gz"):
        gold[r["issue"]].add(r["method"])
    checked = set()
    total = 0
    with lzma.open(folder / "methods.tsv.xz", "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        indices = {k: i for i, k in enumerate(next(reader))}
        for key, stream in groupby(reader, lambda r: r[0]):
            assert key not in checked and len(gold[key]) == int(source[key]["gold"])
            checked.add(key)
            rows = list(stream)
            total += len(rows)
            for v in views:
                ref = values[v][key]
                meta = stats[key, v]
                assert meta["digest"] == ref["digest"] == stats[key, "prior"]["digest"]
                assert ref["built"] == "1" and ref["parsed"] == meta["parsed"]
                assert int(meta["edges"]) == sum(
                    int(c) for k, c in meta.items() if k.startswith("edge_")
                )
                assert int(meta["sourceInvocations"]) == sum(
                    int(meta[k])
                    for k in (
                        "siteSource",
                        "siteOther",
                        "siteUncertain",
                        "unvisitedSites",
                    )
                )
                audit(rows, indices, gold[key], ref, v)
    assert source.keys() == checked
    for v in views:
        for r in read(folder / (v + "-summary.csv")):
            group = r["group"]

            def member(x, group=group):
                if group == "intake":
                    return True
                if group in ("primary", "unique", "clean"):
                    return int(x[group])
                if group == "outside":
                    return int(x["primary"]) and int(x["outside"])
                return int(x["primary"]) and x["repo"] == group

            cases = [x for x in values[v].values() if member(x)]
            assert len(cases) == int(r["reports"]) == int(r["built"])
            prev = {x["issue"] for x in cases if 0 < int(x["initialized"]) <= 10}
            curr = {x["issue"] for x in cases if 0 < int(x[r["variant"]]) <= 10}
            assert (len(curr), len(curr - prev), len(prev - curr)) == tuple(
                int(r[k]) for k in ("hits", "gains", "losses")
            )
    print(
        "verified",
        len(checked),
        "cases",
        total,
        "expanded methods",
        len(checked) * 14,
        "ranks",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--folder", type=Path)
    choice = p.add_mutually_exclusive_group()
    for name in ("tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth"):
        choice.add_argument("--" + name, action="store_const", const=name, dest="wave")
    p.set_defaults(wave="ninth")
    p.add_argument("--extract", type=Path)
    p.add_argument("--features-only", action="store_true")
    args = p.parse_args()
    if args.features_only and (not args.extract or args.wave not in ("sixteenth","seventeenth","eighteenth")):
        p.error("--features-only requires --sixteenth, --seventeenth or --eighteenth with --extract")
    if not args.folder:
        args.folder = Path("results") / args.wave
    if args.extract:
        extract(args.extract, args.folder, args.wave, args.features_only)
    if not args.features_only:
        verify(args.folder, args.wave)
