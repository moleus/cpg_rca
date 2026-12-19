"""Evaluate the frozen candidate list only after constructing the graph."""

import argparse
import csv
import gzip
import io
import json
import random
from contextlib import contextmanager
from pathlib import Path

from rescue import PINS
from source import cases, work
from worker import modes, scopes


@contextmanager
def zipped(path):
    with (
        path.open("wb") as stream,
        gzip.GzipFile(
            filename="", fileobj=stream, mode="wb", mtime=0, compresslevel=5
        ) as z,
        io.TextIOWrapper(z, encoding="utf-8", newline="") as out,
    ):
        yield csv.writer(out, delimiter="\t", lineterminator="\n")


def save(path, rows):
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="") as f:
        out = csv.DictWriter(f, fieldnames=cols, lineterminator="\n", restval=0)
        out.writeheader()
        out.writerows(rows)


def projection(folder, key, scope):
    prefix = folder / (key + "." + scope)
    stats = json.loads(Path(str(prefix) + ".json").read_text())
    methods = {}
    dup = set()
    files = set()
    paths = [{} for _ in modes]
    codes = {}
    digest = None
    with gzip.open(str(prefix) + ".tsv.gz", "rt") as f:
        for line in f:
            if line[0] in "MNCE":
                continue
            row = line.rstrip("\n").split("\t")
            if row[0] == "R":
                label = row[2]
                if label in methods:
                    dup.add(label)
                methods[label] = tuple(map(int, row[3:]))
            if row[0] == "P":
                _, j, i, p, h, point = row
                paths[int(j)][int(i)] = (int(p), h, point)
            if row[0] == "F":
                files.add(row[1])
            if row[0] == "X":
                codes[row[1]] = int(row[2])
            if row[0] == "D":
                digest = row[1]
    assert stats["digest"] == digest and stats["parsed"] == len(files)
    # Equal path, span and name can identify two same-line overloads. Never resolve a tie by order.
    for k in dup:
        del methods[k]
    stats["ambiguous_ids"] = len(dup)
    stats["missing_package"] = codes.get("compiler.err.doesnt.exist", 0)
    stats["unknown_symbol"] = sum(v for k, v in codes.items() if "cant.resolve" in k)
    return stats, methods, paths, files, codes


def pathof(k):
    return k.rsplit(":", 1)[0]


def rank(values, truth):
    best = max((s for s, ok in zip(values, truth, strict=True) if ok), default=None)
    return 0 if best is None else sum(s >= best for s in values)


def distances(m):
    return m[7::2] if m else (-1,) * len(modes)


def path_for(paths, j, m):
    i = m[8 + 2 * j]
    route = []
    while i:
        parent, rel, point = paths[j][i]
        route.append((point, rel))
        i = parent
        assert len(route) <= 25
    assert len(route) == m[7 + 2 * j] + 1 and route[-1][1] == "null"
    return route


def compare(input_dir, r, scope, feature_rows, proof_rows, diagnostic_rows):
    issue = r["issue"]
    stats, methods, paths, files, codes = projection(input_dir, issue, scope)
    assert r["parent"] == stats["parent"]
    for code, n in sorted(codes.items()):
        diagnostic_rows.append({"issue": issue, "scope": scope, "code": code, "n": n})
    frozen = json.loads(
        gzip.decompress((work / "input" / (issue + ".ranking.gz")).read_bytes())
    )
    names = frozen["names"]
    base = frozen["scores"]
    lookup = [methods.get(k) for k in names]
    dist = [distances(m) for m in lookup]
    for k, b, m, d in zip(names, base, lookup, dist, strict=True):
        feature_rows.writerow(
            [
                issue,
                scope,
                k,
                b,
                int(pathof(k) in files),
                int(m is not None),
                *(m[:7] if m else [0] * 7),
                *d,
            ]
        )
    scores = {}
    for j, mode in enumerate(modes):
        bonus = [0.08 * 4 / (3 + d[j]) if d[j] > 0 else 0 for d in dist]
        scores[mode] = [b + s for b, s in zip(base, bonus, strict=True)]
        if mode == "receiver":
            random.Random("whole-v1/" + issue).shuffle(bonus)
            scores["shuffle"] = [b + s for b, s in zip(base, bonus, strict=True)]
    gold = set(frozen["gold"])
    eligible = gold.intersection(names)
    truth = [k in gold for k in names]
    assert rank(base, truth) == frozen["baseline"]
    row = {
        "issue": issue,
        "repo": r["repo"],
        "cohort": r["cohort"],
        "scope": scope,
        "hypothesis": frozen["hypothesis"],
        "pool": len(names),
        "gold": len(gold),
        "eligible": len(eligible),
        "mapped_pool": sum(m is not None for m in lookup),
        "gold_file": sum(pathof(k) in files for k in gold),
        "gold_mapped": len(gold & methods.keys()),
        "eligible_mapped": len(eligible & methods.keys()),
        "gold_expr": sum(k in methods and methods[k][1] > 0 for k in gold),
        "baseline": frozen["baseline"],
        "shuffle": rank(scores["shuffle"], truth),
    }
    for j, mode in enumerate(modes):
        reachable = [d[j] > 0 for d in dist]
        row[mode] = rank(scores[mode], truth)
        row[mode + "_pool"] = sum(reachable)
        row[mode + "_eligible"] = sum(
            ok and present for ok, present in zip(truth, reachable, strict=True)
        )
        row[mode + "_methods"] = sum(m[7 + 2 * j] > 0 for m in methods.values())
        row[mode + "_targets"] = 0
        for k in sorted(gold & methods.keys()):
            m = methods[k]
            if m[7 + 2 * j] <= 0:
                continue
            row[mode + "_targets"] += 1
            route = path_for(paths, j, m)
            proof_rows.writerow(
                [
                    issue,
                    scope,
                    k,
                    int(k in eligible),
                    mode,
                    len(route) - 1,
                    json.dumps(route, separators=(",", ":")),
                ]
            )
        if mode == "receiver":
            row["hard"] = rank(
                [b for b, ok in zip(base, reachable, strict=True) if ok],
                [y for y, ok in zip(truth, reachable, strict=True) if ok],
            )
    return stats, row


def hit(rank):
    return 1 <= rank <= 10


def summarize(rows, cohort):
    out = []
    by_key = {(r["issue"], r["scope"]): r for r in rows}
    for scope in scopes:
        rr = [r for r in rows if r["scope"] == scope]
        for mode in ("baseline", *modes, "shuffle", "hard"):
            w = {r["issue"] for r in rr if hit(r[mode])}
            b = {r["issue"] for r in rr if hit(r["baseline"])}
            c = {r["issue"] for r in rr if hit(by_key[r["issue"], "selected"][mode])}
            out.append(
                {
                    "cohort": cohort,
                    "scope": scope,
                    "model": mode,
                    "n": len(rr),
                    "mapped": sum(r["gold_mapped"] > 0 for r in rr),
                    "reached": sum(r[mode + "_targets"] > 0 for r in rr)
                    if mode in modes
                    else "",
                    "reached_eligible": sum(r[mode + "_eligible"] > 0 for r in rr)
                    if mode in modes
                    else "",
                    "first": sum(r[mode] == 1 for r in rr),
                    "top10": len(w),
                    "gain": len(w - b),
                    "loss": len(b - w),
                    "gain_over_selected": len(w - c),
                    "loss_vs_selected": len(c - w),
                    "mrr30": round(
                        sum(1 / r[mode] for r in rr if 0 < r[mode] <= 30) / len(rr), 7
                    ),
                }
            )
    return out


def evaluate(group, compiled, output, subset=None, repaired=None):
    rows = [
        r
        for r in cases()
        if r["cohort"] == group and (not subset or r["repo"] in subset)
    ]
    label = group if not subset else "-".join(subset)
    output.mkdir(exist_ok=True, parents=True)
    stats = []
    ranks = []
    diagnostics = []
    with (
        zipped(output / (label + "-features.tsv.gz")) as f,
        zipped(output / (label + "-paths.tsv.gz")) as p,
        zipped(output / (label + "-targets.tsv.gz")) as t,
    ):
        f.writerow(
            [
                "issue",
                "scope",
                "method",
                "initialized",
                "present",
                "mapped",
                "nodes",
                "expr",
                "invocations",
                "source",
                "other",
                "uncertain",
                "role",
                *modes,
            ]
        )
        p.writerow(["issue", "scope", "method", "eligible", "mode", "edges", "path"])
        t.writerow(["issue", "method"])
        for r in rows:
            key = r["issue"]
            folder = repaired if repaired and key in PINS else compiled
            for s in scopes:
                a, b = compare(folder, r, s, f, p, diagnostics)
                if key in PINS and repaired:
                    field, coord, _ = PINS[key]
                    assert a[field] == coord.rsplit(":", 1)[1]
                stats.append(a)
                ranks.append(b)
            for k in sorted(
                json.loads(
                    gzip.decompress(
                        (work / "input" / (key + ".ranking.gz")).read_bytes()
                    )
                )["gold"]
            ):
                t.writerow([key, k])
    assert len({(r["issue"], r["scope"]) for r in ranks}) == 3 * len(rows)
    save(output / (label + "-build.csv"), stats)
    save(output / (label + "-ranks.csv"), ranks)
    save(output / (label + "-errors.csv"), diagnostics)
    save(output / (label + "-summary.csv"), summarize(ranks, label))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cohort", choices=["past", "new"], default="new")
    p.add_argument("--projects", nargs="+")
    p.add_argument("--compiled", type=Path, default=work / "main")
    p.add_argument("--output", type=Path, default=Path("results"))
    p.add_argument("--repaired", type=Path)
    args = p.parse_args()
    evaluate(args.cohort, args.compiled, args.output, args.projects, args.repaired)
