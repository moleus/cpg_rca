"""Replay change history after fixing the graph, observations and comparison ranks."""

import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from atlas import state_replay as st
from whole.changes44 import (
    ARMS,
    archive,
    bonuses,
    epoch,
    filter_history,
    query,
    scores,
    support,
    within_file,
)

DEST = st.RESULTS / "changes44"
BASES = ("registered", "distant")
NAMES = (*BASES, "archiveOnly", *(b + "_" + a for b in BASES for a in ARMS[:3]))


def save(wave, tag, table, verify):
    path = DEST / f"{wave}-{tag}.csv"
    if verify:
        assert st.read(path) == [{k: str(v) for k, v in r.items()} for r in table]
    else:
        assert not path.exists(), path
        st.write(path, table)


def rank(orders, value):
    result = {}
    for name in BASES:
        ref = orders[name]
        assert np.array_equal(st.worst(-ref), ref)
        result[name] = ref
        for arm, v in scores(ref, value).items():
            pos = st.worst(v).astype("<i4")
            assert np.array_equal(pos, st.independent_worst(v))
            if arm == "archiveOnly":
                assert np.array_equal(result.setdefault(arm, pos), pos)
            else:
                if not value[ARMS.index(arm)].any():
                    assert np.array_equal(pos, ref)
                result[name + "_" + arm] = pos
    assert result.keys() == set(NAMES)
    return result


def inputs(keys, pairs):
    from atlas.fresh import build
    from atlas.ninth import cache, intake

    build.PROJECTS = {p: v[0] for p, v in intake.items()}
    fields = dict(build.reports(cache))
    for k in keys:
        assert build.digest(fields[k]) == pairs[k]["fields_sha256"]
    obs = st.observe([fields[k]["description"] or "" for k in keys])
    return {k: (epoch(fields[k]["created"]), o) for k, o in zip(keys, obs, strict=True)}


def score(wave, lab, root):
    recent = wave == "twentieth"
    inventory = (st.keyed(st.RESULTS / wave / "source-content.csv") if recent else
                 {r["issue"]: r for r in st.read(st.SRC / "inventory.csv") if r["wave"] == wave})
    pins = st.keyed(Path("results") / f"{wave}-census.csv")
    pairs = st.keyed(Path("results") / f"{wave}-pairs.csv")
    ref = st.keyed(st.DEST / f"{wave}-receipts.csv")
    observed = inputs(sorted(inventory), pairs)
    assert ref.keys() == inventory.keys() == observed.keys()
    stream = st.replay(inventory) if recent else st.history(lab, wave, inventory)
    output, receipts = {}, []
    for k, rows, order, d, orders in stream:
        r, pin = ref[k], pins[k]
        assert r["manifest"] == pin["java_manifest_sha256"] == inventory[k]["manifest"]
        assert pin["parent"] == pairs[k]["parent"] and r["repo"] == pin["repo"]
        assert order == r["order"] and len(rows) == int(r["pool"])
        assert r["files"] == pin["regular_java"] and r["wave"] == wave
        clock, obs = observed.pop(k)
        assert len(obs[0]) == int(pairs[k]["logs"])
        terms = query(obs)
        raw = archive(root, pin, clock)
        counts, docs = filter_history(raw, clock, k)
        vectors, supported, shared = support(docs, terms)
        for row in rows:
            row[0] = ""
        value, eligible, contacts, paths = bonuses(rows, d.shape[1], vectors)
        ranks = rank(orders, value)
        bounds = {b: within_file(paths, ranks[b]) for b in BASES}
        assert all(np.all((v <= ranks[b]) & ((v <= ranks[b + "_archive"]) | (value[0] == 0)))
                   for b, v in bounds.items())
        hashes = {a: st.sha(ranks[a].astype("<i4").tobytes()) for a in NAMES}
        assert all(hashes[a] == r[a] for a in BASES)
        receipts.append(dict(issue=k, wave=wave, repo=pin["repo"], manifest=r["manifest"],
                             order=order, pool=len(rows), files=r["files"], epoch=clock,
                             history=st.sha(raw), **counts, terms=len(terms), shared=shared, supported=supported,
                             eligibleFiles=eligible, matchedFiles=contacts, marked=int((value[0] > 0).sum()),
                             signal=st.sha(value.tobytes()), **{b + "_within": st.sha(v.tobytes())
                                                               for b, v in bounds.items()}, **hashes))
        output[k] = (ranks, value, bounds)
        print(k, counts["used"], supported, contacts, flush=True)
    assert not observed and output.keys() == inventory.keys()
    return receipts, output


def evaluate(wave, predictions, receipts):
    paired = st.keyed(st.DEST / f"{wave}-paired.csv")
    gold = defaultdict(dict)
    for r in st.read(st.DEST / f"{wave}-edits.csv"):
        k, i = r["issue"], int(r["id"]) - 1
        assert k in predictions and i >= 0 and i not in gold[k]
        gold[k][i] = r
    assert paired.keys() == predictions.keys()
    cases, edits = [], []
    for rec in receipts:
        k = rec["issue"]
        old = paired[k]
        ranks, value, bounds = predictions[k]
        assert len(gold[k]) == int(old["labels"])
        best = {a: min((int(ranks[a][i]) for i in gold[k]), default=0) for a in NAMES}
        assert all(int(old[a]) == best[a] for a in BASES)
        for i, orig in sorted(gold[k].items()):
            assert all(int(orig[a]) == ranks[a][i] for a in BASES)
            edits.append(dict(issue=k, id=i+1, strength=value[0, i], placebo=value[1, i],
                              activity=value[2, i], **{b + "_within": bounds[b][i] for b in BASES},
                              **{a: ranks[a][i] for a in NAMES}))
        limits = {}
        for b in BASES:
            hit = 0 < best[b] <= 10
            possible = [i for i in gold[k] if 0 < bounds[b][i] <= 10]
            limits[b + "_anyFile"] = int(hit or bool(possible))
            limits[b + "_markedFile"] = int(hit or any(value[0, i] > 0 for i in possible))
            assert not (0 < best[b + "_archive"] <= 10) or limits[b + "_markedFile"]
        cases.append(dict(issue=k, wave=wave, repo=rec["repo"], group=old["group"], separate=old["separate"],
                          labels=len(gold[k]), candidates=rec["pool"], marked=rec["marked"],
                          labeled=sum(int(value[0, i] > 0) for i in gold[k]),
                          strongest=max((int(value[0, i]) for i in gold[k]), default=0), **limits, **best))
    return cases, edits


def main():
    from atlas.ninth import cache, wave

    assert __debug__ and sys.argv[3:] in ([], ["--verify"])
    assert wave in [*st.WAVES[:-1], "twentieth"]
    assert os.environ["GIT_NO_LAZY_FETCH"] == os.environ["GIT_NO_REPLACE_OBJECTS"] == "1"
    verify = len(sys.argv) == 4
    receipts, output = score(wave, Path(sys.argv[2]), cache)
    save(wave, "receipts", receipts, verify)
    cases, edits = evaluate(wave, output, receipts)
    save(wave, "paired", cases, verify)
    save(wave, "edits", edits, verify)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
