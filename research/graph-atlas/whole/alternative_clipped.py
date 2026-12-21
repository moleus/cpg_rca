"""Measure the effect of five retained frames on exact-site rankings only."""

import csv
import lzma
import sys
from collections import Counter, defaultdict
from itertools import groupby

from alternative_competition import save
from alternative_retention import key
from alternative_verify import BASE, ROOT, WAVES, read, scores
from fourteenth_tables import sign

sides = ("prefix", "suffix")
models = ("pair", "union", "pair_distance")


def exposure():
    pairs = {key(r): set(r["nodes"].split()) for r in read(ROOT / "pairs.tsv.gz")}
    kept = defaultdict(set)
    for r in read(ROOT / "pair-order.tsv.gz"):
        k = r["issue"]
        ids = pairs[key(r)]
        j = int(r["ordinal"])
        kept[k, "full"].update(ids)
        if j <= 5:
            kept[k, "prefix"].update(ids)
        if int(r["frames"]) - j + 2 <= 5:
            kept[k, "suffix"].update(ids)
    return kept


def export(cases, kept):
    from atlas.alternative_clip import ar, classify, kept_records, output
    from atlas.alternative_original import receipt, search
    from atlas.alternative_sites import read as graph

    subsets = {s: kept_records(s) for s in sides}
    checks = []
    with lzma.open(ROOT / "clipped-walks.tsv.xz", "wt", preset=3) as out:
        out.write("issue\tside\tchannel\tid\tdistance\tflags\tstart\n")
        for k, r in cases.items():
            w = r["wave"]
            for s in sides:
                if not kept[k, s] or kept[k, s] == kept[k, "full"]:
                    continue
                folder = output(s) / w
                original = graph(ar.out / w, k)
                data = graph(folder, k)
                assert data == ar.get(folder, k, data["stamp"])
                assert all(
                    data[x] == original[x]
                    for x in (
                        "manifest",
                        "roots",
                        "inventory_sha",
                        "coord_sha",
                        "classes",
                        "parser",
                    )
                )
                assert data["stats"]["digest"] == original["stats"]["digest"]
                _, roots = classify(k, subsets[s][k], data, True)
                assert set(map(str, roots)) == kept[k, s]
                paths = search(data, folder)
                old = search(original, ar.out / w)
                # All historical roots, scores and paths must be unaffected.
                assert {j: p for j, p in paths.items() if j[0] < 4} == {
                    j: p for j, p in old.items() if j[0] < 4
                }
                for (j, m), (d, f, v, _) in sorted(paths.items()):
                    if j >= 4:
                        out.write(f"{k}\t{s}\t{j}\t{m}\t{d}\t{f}\t{v}\n")
                checks.append({"side": s, **receipt(w, data)})
    assert len(checks) == 82
    save("clipped-graphs.csv", checks)


def signals():
    with lzma.open(ROOT / "clipped-walks.tsv.xz", "rt") as f:
        rows = csv.DictReader(f, delimiter="\t")
        for key_, lines in groupby(rows, lambda r: (r["issue"], r["side"])):
            features = defaultdict(dict)
            for x in lines:
                i = x["id"]
                j, d, b, v = map(
                    int, (x["channel"], x["distance"], x["flags"], x["start"])
                )
                assert (
                    4 <= j <= 7
                    and d > 0
                    and v > 0
                    and not b & 4
                    and j not in features[i]
                )
                features[i][j] = (d, b)
            yield key_, features


def calculate(cases, kept):
    ref = {(r["issue"], r["model"]): r for r in read(ROOT / "thresholds.csv")}
    checks = {(r["issue"], r["side"]): r for r in read(ROOT / "clipped-graphs.csv")}
    graphs = {r["issue"]: r for r in read(ROOT / "graphs.csv")}
    it = iter(signals())
    cursor = next(it, None)
    out = []
    for w in WAVES:
        labels = defaultdict(set)
        for t in read(BASE / w / "targets.tsv.gz"):
            labels[t["issue"]].add(t["method"])
        with lzma.open(BASE / w / "methods.tsv.xz", "rt") as f:
            names = f.readline().rstrip("\n").split("\t")
            for k, lines in groupby(f, lambda x: x.split("\t", 1)[0]):
                if k not in cases:
                    continue
                r = cases[k]
                n = len(kept[k, "full"])
                assert n == int(r["pair_roots"])
                batch = None
                for s in sides:
                    a = len(kept[k, s])
                    change = "empty" if not a else ("same" if n == a else "partial")
                    row = {
                        "issue": k,
                        "wave": w,
                        "repo": r["repo"],
                        "side": s,
                        "pool": r["pool"],
                        "full_sites": n,
                        "kept_sites": a,
                        "state": change,
                    }
                    if change == "partial":
                        chk = checks.pop((k, s))
                        assert int(chk["pairRoots"]) == a
                        assert all(
                            chk[c] == graphs[k][c]
                            for c in (
                                "digest",
                                "manifest",
                                "inventory_sha",
                                "coord_sha",
                                "input",
                                "classes",
                                "parser",
                            )
                        )
                        if batch is None:
                            batch = [
                                dict(
                                    zip(names, x.rstrip("\n").split("\t"), strict=True)
                                )
                                for x in lines
                            ]
                            assert len(batch) == int(r["pool"])
                            freq = Counter(x["method"] for x in batch)
                        features = {}
                        if cursor and cursor[0] == (k, s):
                            features = cursor[1]
                            cursor = next(it, None)
                        values = [
                            scores(x, features.pop(x["id"], {}), True, False)
                            for x in batch
                        ]
                        assert not features
                        edits = [
                            i
                            for i, x in enumerate(batch)
                            if x["method"] in labels[k] and freq[x["method"]] == 1
                        ]
                        assert len(edits) == int(r["mapped"])
                    for model in models:
                        if change == "partial":
                            ranked = sorted(x[model] for x in values)
                            best = max(values[i][model] for i in edits)
                            cutoff = ranked[-10]
                            rank = sum(x >= best for x in ranked)
                            end = sum(x >= cutoff for x in ranked)
                        else:
                            use = (
                                model
                                if a
                                else (
                                    "initialized"
                                    if model == "pair_distance"
                                    else "walk"
                                )
                            )
                            z = ref[k, use]
                            rank, best, cutoff, end = (
                                int(z["rank"]),
                                float(z["best_score"]),
                                float(z["tenth_score"]),
                                int(z["tenth_last"]),
                            )
                        row.update(
                            {
                                model + "_full": r[model],
                                model: rank,
                                model + "_best": best,
                                model + "_tenth": cutoff,
                                model + "_tie_end": end,
                            }
                        )
                    out.append(row)
    assert len(out) == 464 and not checks and not cursor
    return out


def summary(cases):
    for name, waves in (
        ("historical", WAVES[:-1]),
        ("fourteenth", WAVES[-1:]),
        ("combined", WAVES),
    ):
        for s in sides:
            group = [r for r in cases if r["side"] == s and r["wave"] in waves]
            for m in models:
                d = Counter()
                count = Counter()
                for r in group:
                    old, new = int(r[m + "_full"]), r[m]
                    delta = int(1 <= new <= 10) - int(1 <= old <= 10)
                    d[r["repo"]] += delta
                    count["gain"] += delta == 1
                    count["loss"] += delta == -1
                    count["rank_up"] += new < old
                    count["rank_down"] += old < new
                    count["full_hits"] += 1 <= old <= 10
                    count["kept_hits"] += 1 <= new <= 10
                    count["full_nonempty"] += bool(r["full_sites"])
                    count["kept_nonempty"] += bool(r["kept_sites"])
                    count["partial"] += r["state"] == "partial"
                yield {
                    "group": name,
                    "reports": len(group),
                    "side": s,
                    "model": m,
                    **count,
                    "p_project": sign(d),
                }


def main():
    cases = {r["issue"]: r for r in read(ROOT / "cases.csv")}
    kept = exposure()
    build = sys.argv[1:] == ["export"]
    if build:
        export(cases, kept)
    rows = calculate(cases, kept)
    for key_, data in (("cases", rows), ("groups", list(summary(rows)))):
        name = "clipped-" + key_ + ".csv"
        if build:
            save(name, data)
        assert read(ROOT / name) == [{k: str(v) for k, v in x.items()} for x in data]
    print("verified five-frame controls", len(rows))


if __name__ == "__main__":
    main()
