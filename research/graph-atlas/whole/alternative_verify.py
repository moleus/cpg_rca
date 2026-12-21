"""Standard-library replay from committed ledgers. Does not import scoring or graph code."""

import csv
import gzip
import hashlib
import lzma
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

BASE = Path(__file__).parent / "results"
ROOT = BASE / "alternatives"
WAVES = ["ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth"]
MODELS = ["initialized", "supplied", "unchecked", "checked", "walk24", "walk", "pair", "union", "pair_distance", "pair_value", "pair_noncaller"]


def read(path):
    if path.suffix == ".gz":
        with gzip.open(path, "rt") as f:
            return list(csv.DictReader(f, delimiter="\t"))
    with path.open() as f:
        return list(csv.DictReader(f))


def scores(row, paths, paired, exclude):
    initial = float(row["prior_score"] or 0)
    result = dict.fromkeys(MODELS, initial)
    if row["all_role"] != "0" or row["production"] == "0":
        return result
    result["supplied"] += 0.25 * int(row["all_supply"])
    for model, (v, r) in (
        ("unchecked", (0, 1)),
        ("checked", (0, 1)),
        ("walk24", (2, 3)),
        ("walk", (2, 3)),
        ("pair", (4, 5) if paired else (2, 3)),
        ("union", (6, 7) if paired else (2, 3)),
    ):
        length, value = paths.get(v, (-1, 0))
        distance, receiver = paths.get(r, (-1, 0))
        if model in ("unchecked", "checked", "walk24"):
            if length > 24:
                value = 0
            if distance > 24:
                distance = -1
        if model == "checked":
            if value & 4:
                value = 0
            if receiver & 4:
                distance = -1
        if value & 2:
            result[model] += 0.25
        elif value & 1:
            result[model] += 0.10
        elif distance > 0:
            result[model] += 0.32 / (3 + distance)
    for model, j in (("pair_distance", 5), ("pair_noncaller", 5), ("pair_value", 4)):
        if j in paths and not (exclude and model == "pair_noncaller"):
            result[model] += 0.32 / (3 + paths[j][0])
    return result


def signals():
    with lzma.open(ROOT / "walks.tsv.xz", "rt") as f:
        assert f.readline().strip() == "issue\tchannel\tid\tdistance\tflags\tstart"
        for k, lines in groupby(f, lambda x: x.split("\t", 1)[0]):
            features = defaultdict(dict)
            for line in lines:
                _, channel, i, d, flag, start = line.split("\t")
                c, l, v = map(int, (channel, d, flag))
                assert 0 <= c < 8 and int(start) > 0 and l > 0 and 0 <= v <= 15
                assert not v & 2 or v & 1
                assert c < 2 or not (v & 4)
                assert c not in features[i]
                features[i][c] = (l, v)
            yield k, features


def verify_case(ref, summary, meta, batch, gold, features, sites, saved, cutoffs):
    k = ref["issue"]
    assert meta["digest"] == ref["digest"] and meta["manifest"] == ref["manifest"]
    assert int(meta["checkedArguments"]) == int(meta["edge_argument"])
    assert int(meta["operandMismatch"]) == int(meta["siteMissing"]) == 0
    assert len(batch) == int(summary["pool"]) == int(ref["pool"])
    assert int(meta["pairRoots"]) == int(summary["pair_roots"])
    assert len(gold) == int(summary["gold"]) == int(ref["gold"])
    freq = Counter(r["method"] for r in batch)
    edits = {r["id"] for r in batch if freq[r["method"]] == 1 and r["method"] in gold}
    assert len(edits) == int(summary["mapped"]) == int(ref["mapped"])
    output = {}
    digest = hashlib.sha256()
    for r in batch:
        i = r["id"]
        if i.isdecimal():
            digest.update(
                (
                    "R\t"
                    + i
                    + "\t"
                    + r["method"]
                    + "\t"
                    + r["all_role"]
                    + "\t"
                    + r["production"]
                    + "\n"
                ).encode()
            )
        feat = features.pop(i, {})
        for j, c in enumerate(("values", "receiver")):
            d, v = feat.get(j, (-1, 0))
            assert int(r["all_deep_" + c]) == d and int(r["all_" + c]) == (
                d if d <= 24 else -1
            )
            if j == 0 and 0 < d <= 24:
                assert bool(v & 1) == bool(int(r["all_store"]))
                assert bool(v & 2) == bool(int(r["all_supply"]))
            if r["all_role"] == "0":
                if j + 2 in feat:
                    assert 0 < d <= feat[j + 2][0]
                if d > 0 and not v & 4:
                    assert feat[j + 2][0] == d
        output[i] = scores(r, feat, bool(sites), i in sites)
    assert not features and digest.hexdigest() == meta["inventory_sha"]
    assert bool(sites) == (int(meta["pairRoots"]) > 0)
    assert edits <= (set(saved))
    for model in MODELS:
        ordered = sorted(values[model] for values in output.values())
        cutoff = ordered[-10]
        record = cutoffs[k, model]

        def block(x, ordered=ordered):
            return len(ordered) - bisect_right(ordered, x) + 1, len(
                ordered
            ) - bisect_left(ordered, x)

        assert cutoff == float(record["tenth_score"])
        assert block(cutoff) == (int(record["tenth_first"]), int(record["tenth_last"]))
        best = max((output[i][model] for i in edits), default=None)
        lo, hi = (0, 0) if best is None else block(best)
        assert (
            int(summary[model]) == int(record["rank"]) == hi
            and int(record["best_tie_rank"]) == lo
        )
        if best is not None:
            assert (
                best == float(record["best_score"]) == output[record["best_id"]][model]
            )
            assert record["best_id"] in edits
        if model in ("initialized", "supplied"):
            assert int(ref[model]) == hi
        assert int(record["bonuses"]) == sum(
            y[model] > y["initialized"] for y in output.values()
        )
        assert int(record["edit_bonuses"]) == sum(
            output[i][model] > output[i]["initialized"] for i in edits
        )
        assert (
            sum(int(x[model]) <= 10 for x in saved.values())
            == sum(x >= cutoff for x in ordered)
            if block(cutoff)[1] == 10
            else sum(int(x[model]) <= 10 for x in saved.values())
            == block(cutoff)[0] - 1
        )
        for i, r in saved.items():
            value = output[i][model]
            assert float(r[model + "_score"]) == value
            assert int(r[model]) == block(value)[1]
            assert int(r["edit"]) == int(i in edits)


def main():
    assert __debug__
    cases = {r["issue"]: r for r in read(ROOT / "cases.csv")}
    graphs = {r["issue"]: r for r in read(ROOT / "graphs.csv")}
    cutoffs = {(r["issue"], r["model"]): r for r in read(ROOT / "thresholds.csv")}
    assert len(cases) == len(graphs) == 232 and len(cutoffs) == 232 * len(MODELS)
    sites = defaultdict(set)
    for r in read(ROOT / "calls.tsv.gz"):
        if r["seed"] == "1":
            sites[r["issue"]].add(r["caller_id"])
    saved = defaultdict(dict)
    for r in read(ROOT / "top-and-edits.tsv.gz"):
        saved[r["issue"]][r["id"]] = r
    registered = {
        r["issue"]: r
        for r in read(BASE / "fourteenth/site-cases.csv")
        if r["view"] == "all" and r["primary"] == "1"
    }
    reached = total = 0
    stream = iter(signals())
    current = next(stream, None)
    for wave in WAVES:
        folder = BASE / wave
        selected = {
            r["issue"]: r for r in read(folder / "all-audit.csv") if r["primary"] == "1"
        }
        gold = defaultdict(set)
        for t in read(folder / "targets.tsv.gz"):
            gold[t["issue"]].add(t["method"])
        with lzma.open(folder / "methods.tsv.xz", "rb") as f:
            names = f.readline().decode().strip().split("\t")
            for k, lines in groupby(f, lambda line: line.split(b"\t", 1)[0].decode()):
                if k not in selected:
                    continue
                batch = [
                    dict(zip(names, x.decode().rstrip("\n").split("\t"), strict=True))
                    for x in lines
                ]
                data = {}
                if current is not None and current[0] == k:
                    data = current[1]
                    current = next(stream, None)
                verify_case(
                    selected.pop(k),
                    cases[k],
                    graphs[k],
                    batch,
                    gold[k],
                    data,
                    sites[k],
                    saved[k],
                    cutoffs,
                )
                if wave == "fourteenth":
                    assert all(cases[k][m] == registered[k][m] for m in MODELS[:4])
                reached += 1
                total += len(batch)
        assert not selected
        print("verified", wave, reached, total, flush=True)
    assert current is None and (reached, total) == (232, 3112923)
    print(
        "All cutoffs, worst ranks, best tied positions, prior and old checked ranks verified."
    )


if __name__ == "__main__":
    main()
