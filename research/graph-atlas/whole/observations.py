"""Sensitivity of 24-hop coverage and frozen ranks to dropping and moving graph roots."""

import argparse
import csv
import gzip
import hashlib
import json
import lzma
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

from inference import paired, save
from moved import adjustments
from verify import read, tsv

added = ("log", "stack_only", "first_log", "first_frame", "first_both")
modes = ("prior", "all", *added, "raw_methods", "raw_exact", "moved_exact")
features = ("prior_receiver", "all_receiver", "all_raw_methods", "all_raw_exact")


def distances(folder, k):
    path = folder / (k + ".all.tsv.gz")
    info = json.loads((folder / (k + ".all.json")).read_bytes())
    assert (
        info["issue"] == k
        and hashlib.sha256(path.read_bytes()).hexdigest() == info["sha256"]
    )
    rows = {}
    z = {}
    with gzip.open(path, "rt") as f:
        for line in f:
            if not line.startswith(("R\t", "Z\t", "D\t")):
                continue
            r = line.rstrip("\n").split("\t")
            if r[0] == "R":
                assert int(r[1]) == len(rows) + 1
                rows[int(r[1])] = (r[2], int(r[12]), int(r[16]))
            elif r[0] == "Z":
                if r[1] == "0":
                    fields = [
                        r.index(name)
                        for name in (*added[1:], "raw_methods", "raw_exact")
                    ]
                else:
                    z[int(r[1])] = tuple(int(r[j]) for j in fields)
            else:
                assert r[1] == info["digest"]
    assert len(rows) == info["methods"]
    return info, {i: (*v, *z.get(i, (-1,) * len(fields))) for i, v in rows.items()}


def extract(work, folder):
    changes = adjustments(folder)
    base = work / "prospective"
    builds = []
    graph = {r["issue"]: r for r in read(folder / "graphs.csv") if r["view"] == "all"}
    with gzip.open(folder / "observations.tsv.gz", "wt") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(
            ["issue", "id", *added, "raw_methods", "raw_exact", "moved_exact"]
        )
        for k, r in graph.items():
            meta, a = distances(base / "graphs-all", k)
            assert meta["digest"] == r["digest"]
            shifted = meta
            b = a
            if k in changes:
                shifted, b = distances(base / "graphs-moved", k)
                assert a.keys() == b.keys()
                assert shifted["digest"] == meta["digest"]
                assert shifted["adjustments"] == len(changes[k])
            changed = gained = lost = 0
            for i, data in a.items():
                assert data[:-2] == b[i][:-2]
                moved = b[i][-1]
                changed += int(data[-1] != moved)
                gained += int(moved > 0 and data[-1] < 0)
                lost += int(moved < 0 and data[-1] > 0)
                if max(*data[2:], moved) > 0:
                    writer.writerow([k, i, *data[2:], moved])
            builds.append(
                {
                    "issue": k,
                    "repo": r["repo"],
                    "digest": meta["digest"],
                    "roots_sha256": shifted["roots_sha256"],
                    "shifts": len(changes.get(k, {})),
                    "declared": meta["methods"],
                    "original_unique": meta["extra_unique"],
                    "moved_unique": shifted["extra_unique"],
                    "original_lines": meta["extra_matchedLines"],
                    "moved_lines": shifted["extra_matchedLines"],
                    "changed": changed,
                    "gained": gained,
                    "lost": lost,
                }
            )
    save(folder / "observations-build.csv", builds)


def rank(scores, hit):
    if not hit:
        return 0
    best = max(scores[i] for i in hit)
    return sum(s >= best for s in scores)


def issue(rows, idx, sparse, gold):
    counts = Counter(r[2] for r in rows)
    hit = [i for i, r in enumerate(rows) if r[2] in gold and counts[r[2]] == 1]
    raw = [float(r[4] or 0) for r in rows]
    cols = [idx[k] for k in features]
    table = []
    for r in rows:
        prior, all_dist, methods, exact = (int(r[j]) for j in cols)
        vals = sparse.pop(r[1], (-1,) * (len(added) + 3))
        assert vals[-3:-1] == (methods, exact)
        assert not r[1].startswith("u") or max(vals) < 0
        table.append((prior, all_dist, *vals))
    assert not sparse
    ranks = []
    for mode, d in zip(modes, zip(*table, strict=True), strict=True):
        assert all(v == -1 or 1 <= v <= 24 for v in d)
        full = [
            s + (0.32 / (3 + dist) if dist > 0 else 0)
            for s, dist in zip(raw, d, strict=True)
        ]
        ranks.append(
            {
                "view": mode,
                "declared": sum(x > 0 for x in d),
                "targets": sum(d[i] > 0 for i in hit),
                "top_rank": rank(full, hit),
                "initialized": rank(raw, hit),
            }
        )
    return ranks


def verify(folder):
    builds = {r["issue"]: r for r in read(folder / "observations-build.csv")}
    eligibility = {r["issue"]: r for r in read(folder / "eligibility.csv")}
    ref = {
        name: {r["issue"]: r for r in read(folder / (name + "-audit.csv"))}
        for name in ("prior", "all")
    }
    assert len(builds) == len(eligibility) == 215
    gold = defaultdict(set)
    for r in tsv(folder / "targets.tsv.gz"):
        gold[r["issue"]].add(r["method"])
    added_data = defaultdict(dict)
    for r in tsv(folder / "observations.tsv.gz"):
        q = added_data[r["issue"]]
        assert r["id"] not in q
        q[r["id"]] = tuple(int(r[f]) for f in modes[2:])
    out = []
    with lzma.open(folder / "methods.tsv.xz", "rt") as stream:
        reader = csv.reader(stream, delimiter="\t")
        idx = {k: i for i, k in enumerate(next(reader))}
        for k, raw in groupby(reader, lambda r: r[0]):
            h = eligibility[k]
            assert builds[k]["digest"] == ref["all"][k]["digest"]
            rows = list(raw)
            assert len(gold[k]) == int(h["gold"])
            assert len(rows) == int(ref["all"][k]["pool"])
            vec = added_data.pop(k, {})
            changed = sum(v[-1] != v[-2] for v in vec.values())
            assert changed == int(builds[k]["changed"])
            for r in issue(rows, idx, vec, gold[k]):
                v = r["view"]
                assert r["initialized"] == int(ref["prior"][k]["initialized"])
                if v in ref:
                    assert r["top_rank"] == int(ref[v][k]["distance"])
                    assert r["targets"] == int(ref[v][k]["receiver_targets"])
                if v in ("log", "raw_methods", "raw_exact"):
                    assert r["targets"] == int(ref["all"][k][v + "_targets"])
                out.append(dict(issue=k, repo=h["repo"], **r))
    assert not added_data and len(out) == 215 * len(modes)
    save(folder / "observations-ranks.csv", out)
    by = {(r["issue"], r["view"]): r for r in out}
    summary = []
    diff = []
    for split in ("intake", "primary", "shifted"):
        keys = [
            k
            for k, e in eligibility.items()
            if split == "intake"
            or (split == "primary" and int(e["primary"]))
            or (split == "shifted" and int(builds[k]["shifts"]))
        ]
        for v in modes:
            reference = "raw_exact" if v == "moved_exact" else "all"
            data = [by[k, v] for k in keys]

            def binary(r, metric):
                return int(
                    r["targets"] > 0
                    if metric == "coverage"
                    else 0 < r["top_rank"] <= 10
                )

            summary.append(
                {
                    "group": split,
                    "view": v,
                    "reports": len(data),
                    "methods": sum(r["declared"] for r in data),
                    "reached": sum(binary(r, "coverage") for r in data),
                    "targets": sum(r["targets"] for r in data),
                    "first": sum(r["top_rank"] == 1 for r in data),
                    "top10": sum(binary(r, "top10") for r in data),
                    "initialized": sum(0 < r["initialized"] <= 10 for r in data),
                }
            )
            if v == reference:
                continue
            for metric in ("coverage", "top10"):
                pairs = [
                    (
                        by[k, v]["repo"],
                        binary(by[k, reference], metric),
                        binary(by[k, v], metric),
                    )
                    for k in keys
                ]
                diff.append(
                    dict(
                        group=split,
                        metric=metric,
                        reference=reference,
                        view=v,
                        **paired(pairs),
                    )
                )
    save(folder / "observations-summary.csv", summary)
    save(folder / "observations-diff.csv", diff)
    print(
        "verified",
        len(out),
        "case variants",
        sum(int(x["shifts"]) for x in builds.values()),
        "shifts",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--folder", type=Path, default=Path("results/ninth"))
    p.add_argument("--work", type=Path)
    opt = p.parse_args()
    if opt.work:
        extract(opt.work, opt.folder)
    verify(opt.folder)
