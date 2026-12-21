"""Reconcile diagnostics without importing the compiler adapter or the ranking code.

Read the previous wave's numerical features. The only use of labels is measuring
positions in already scored arrays. Optional stress projections are local JSON.
"""
import csv
import gzip
import json
import lzma
import sys
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from whole.fifteenth_verify import CHANNELS, load_weights, reconstruct, sha, worst
from .diagnostic_tables import ARMS, DEFAULT, GROUPS, ROOT, read, verify, write

VIEWS = ("available", "no_frames", "no_headers", "no_extra", "no_logs", "logs_only",
         "unlocated", "first", "short")
SIGNALS = ("negative_end", "charset", "cast", "initialization")


def digest(array):
    return sha(array.astype("<f8").tobytes())


def prior(wave, keys, cache):
    # Numeric terms only. In particular never use the edited, path or method columns
    # of historical attribution tables to choose an index or a tier.
    historical = defaultdict(dict)
    if wave != "sixteenth":
        path = ROOT / "failure-signals" / (wave + "-matches.tsv")
        with path.open() as f:
            for r in csv.DictReader(f, delimiter="\t"):
                assert r["issue"] in keys and r["id"] not in historical[r["issue"]]
                historical[r["issue"]][r["id"]] = max(int(r[t]) for t in SIGNALS)
    else:
        weights = load_weights(False)
        receipts = {(r["issue"],r["model"]): r for r in read(ROOT / wave / "predictions.csv")}
        channels = {r["issue"]: r["matrix"] for r in read(ROOT / wave / "channels.csv")}
    with lzma.open(ROOT / wave / "methods.tsv.xz", "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        assert next(reader)[:5] == ["issue", "id", "method", "production", "prior_score"]
        for k, block in groupby(reader, lambda r:r[0]):
            if k not in keys:
                continue
            rows = list(block)
            order = sha("".join("\t".join(r[:3])+"\n" for r in rows).encode())
            initial = np.array([float(r[4] or 0) for r in rows])
            if wave == "sixteenth":
                assert channels[k] == sha(bytes(2 * 4 * len(rows)))
                with np.load(cache / wave / (k + ".npz"), allow_pickle=False) as data:
                    assert str(data["digest"]) == order and tuple(data["names"]) == CHANNELS
                    fused = reconstruct(rows, data["scores"].astype("<f8"), weights)["fusion"]
                base = -worst(fused)
                for name, vec in (("initialized", initial), ("fusion", fused), ("registered", base)):
                    r = receipts.pop((k, name))
                    assert r["candidate_order"] == order and r["scores"] == digest(vec)
            else:
                hints = historical.pop(k, {})
                tier = np.array([hints.pop(r[1], 0) for r in rows])
                assert not hints
                base = tier * len(rows) - worst(initial)
            yield k, rows, order, initial, base
    if wave == "sixteenth":
        assert not receipts
    assert not historical


def promotion(points, arm):
    ids = Counter()
    for m in points:
        rule = {"assembly":"clause", "producer":"clause"}.get(m["kind"], m["kind"])
        if arm.endswith("with_tests"):
            if rule != "dispatch":
                continue
        elif int(m["production"]) == 0:
            continue
        if arm not in (rule, "union", "flat_union") and not (
            (arm.startswith("no_") and arm[3:] != rule) or
            (rule == "dispatch" and arm in ("flat_dispatch","dispatch_with_tests","flat_with_tests"))
        ):
            continue
        tier = 1 if arm.startswith("flat_") and rule == "dispatch" else int(m["tier"])
        idx = str(m["id"])
        ids[idx] = max(ids[idx],tier)
    return tuple(sorted(ids.items()))


def measure(rows, base, targets):
    counts = Counter(r[2] for r in rows)
    hit = [i for i,r in enumerate(rows) if counts[r[2]] == 1 and r[2] in targets]
    assert hit
    ids = {r[1]: i for i,r in enumerate(rows)}
    assert len(ids) == len(rows)
    cache = {}
    def position(points, arm):
        index = promotion(points, arm)
        if index in cache:
            return cache[index]
        t = np.zeros(len(rows), dtype=np.int64)
        for key, level in index:
            t[ids[key]] = level
        level, value = max((t[i], base[i]) for i in hit)
        # Compare tuples directly, before checking the scalar encoding.
        ahead = int(((t > level) | ((t == level) & (base > value))).sum())
        tied = int(((t == level) & (base == value)).sum())
        vector = len(rows)*t - worst(base) if index else base
        result = dict(rank=ahead+tied, ahead=ahead, tied=tied, hit=int(ahead+tied <= 10),
                      score_sha256=digest(vector), promoted_gold=int((t[hit]>0).sum()),
                      tier1=int((t==1).sum()), tier2=int((t==2).sum()))
        cache[index] = result
        return result
    return position, hit


def stress_rows(folder, case, position, available):
    wave, k = case["wave"], case["issue"]
    payload = json.loads((folder / wave / (k + ".json")).read_bytes())
    assert (payload["wave"],payload["issue"],payload["observed"]) == (wave,k,case["observed"])
    assert set(payload["views"]) == set(VIEWS)
    for name in VIEWS:
        r = payload["views"][name]
        screen = int(any(r[c] for c in ("field", "dispatch", "clause")))
        assert screen == (r["mode"] != "no_trigger")
        if r["mode"] in ("compiled", "reuse"):
            inv = r["inventory"]
            assert inv["paths"] == int(case["expected"]) and inv["methods"] == inv["visited"]
            assert inv["order"] == case["compiler_order"] and inv["methods"] == int(case["declarations"])
        else:
            assert r["mode"] in ("failed", "no_trigger") and not r["marks"]
        result = position(r["marks"], "union")
        if name == "available":
            assert all(str(v) == available[c] for c,v in result.items())
        yield dict(wave=wave, issue=k, repo=case["repo"], view=name, screen=screen,
                   **{c:v for c,v in sorted(r.items()) if c not in ("marks","inventory")},
                   sites=len(r["marks"]), pool=case["pool"], **result)


def check(group, cache, stress=None, out=None):
    folder = DEFAULT / group
    verify(group, folder)
    cases = {(c["wave"],c["issue"]): c for c in read(folder/"cases.csv")}
    ranks = {(r["wave"],r["issue"],r["arm"]):r for r in read(folder/"ranks.csv")}
    points = defaultdict(list)
    for r in read(folder/"marks.csv"):
        points[r["wave"],r["issue"]].append(r)
    extra, size = [], 0
    for wave in GROUPS[group]:
        labels = defaultdict(set)
        with gzip.open(ROOT / wave / "targets.tsv.gz", "rt") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                labels[r["issue"]].add(r["method"])
        keys = {k for w,k in cases if w == wave}
        for k, rows, order, initial, base in prior(wave, keys, cache):
            case = cases.pop((wave,k))
            assert case["base_sha256"] == digest(base) and case["order"] == order
            assert len(rows) == int(case["pool"])
            position, hit = measure(rows, base, labels[k])
            assert int((initial >= initial[hit].max()).sum()) == int(case["initial_rank"])
            size += len(rows)
            if stress:
                extra.extend(stress_rows(stress, case, position, ranks[wave,k,"union"]))
            for arm in ARMS:
                ref = ranks.pop((wave,k,arm))
                result = position(points[wave,k], arm)
                assert all(str(v) == ref[c] for c,v in result.items()), (k,arm)
            del position
        print(group, wave, len(keys), "verified", flush=True)
    assert not cases and not ranks
    if stress:
        out.mkdir(exist_ok=True, parents=True)
        write(out/(group + ".csv"), extra)
    print(group, size, "candidates", len(extra), "stress records", flush=True)


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) in (2,4,5)
    with threadpool_limits(limits=1):
        for group in sys.argv[4:] or GROUPS:
            check(group, *map(Path,sys.argv[1:4]))
