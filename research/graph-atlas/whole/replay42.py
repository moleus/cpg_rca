"""Replay both frozen reference orders before evaluating operation evidence."""

import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from atlas import state_replay as st
from whole.constraints42 import RULES, evidence_vector, query, scores

DEST = st.RESULTS / "constraints42"
BASES = ("registered", "distant")
ARMS = ("contract", "rotated", "priority")
NAMES = (*BASES, *(b + "_" + a for b in BASES for a in ARMS))


def save(wave, tag, table, verify):
    path = DEST / f"{wave}-{tag}.csv"
    if verify:
        assert st.read(path) == [{k: str(v) for k, v in r.items()} for r in table]
    else:
        assert not path.exists(), path
        st.write(path, table)


def rank(orders, marks, control):
    result = {}
    for name in BASES:
        ref = orders[name]
        assert np.array_equal(st.worst(-ref), ref)
        result[name] = ref
        for arm, v in scores(ref, marks, control).items():
            pos = st.worst(v).astype("<i4")
            assert np.array_equal(pos, st.independent_worst(v))
            if not np.any(marks):
                assert np.array_equal(pos, ref)
            result[f"{name}_{arm}"] = pos
    assert result.keys() == set(NAMES)
    return result


def score(wave, lab, source, descriptions):
    recent = wave == "twentieth"
    inventory = (st.keyed(st.RESULTS / wave / "source-content.csv") if recent else
                 {r["issue"]: r for r in st.read(st.SRC / "inventory.csv") if r["wave"] == wave})
    pins = st.keyed(Path("results") / f"{wave}-census.csv")
    pairs = st.keyed(Path("results") / f"{wave}-pairs.csv")
    ref = st.keyed(st.DEST / f"{wave}-receipts.csv")
    probes = {r["issue"]: r for r in st.read(Path("results/constraints42.csv")) if r["wave"] == wave}
    keys = sorted(inventory)
    observed = dict(zip(keys, st.observe([descriptions[k] for k in keys]), strict=True))
    assert ref.keys() == inventory.keys() == probes.keys()
    stream = st.replay(inventory) if recent else st.history(lab, wave, inventory)
    output, receipts = {}, []
    for k, rows, order, d, orders in stream:
        r, pin, probe = ref[k], pins[k], probes[k]
        assert r["manifest"] == pin["java_manifest_sha256"] == inventory[k]["manifest"]
        assert pin["parent"] == pairs[k]["parent"] and r["repo"] == pin["repo"]
        assert order == r["order"] and len(rows) == int(r["pool"])
        assert r["files"] == pin["regular_java"] and r["wave"] == wave
        obs = observed.pop(k)
        assert tuple(map(len, obs)) == tuple(int(probe[x]) for x in ("logs", "headers", "frames"))
        assert probe["logs"] == pairs[k]["logs"]
        evidence = query(obs)
        assert evidence[0] == tuple(sorted(t for t in RULES if int(probe[t])))
        files = source(pin) if evidence[0] else {}
        if evidence[0]:
            assert len(files) == int(r["files"])
        for row in rows:
            row[0] = ""
        marks, control, invalid, valid = evidence_vector(rows, d.shape[1], files, evidence)
        del files
        ranks = rank(orders, marks, control)
        hashes = {a: st.sha(ranks[a].astype("<i4").tobytes()) for a in NAMES}
        assert all(hashes[a] == r[a] for a in BASES)
        receipts.append(dict(issue=k, wave=wave, repo=pin["repo"], manifest=r["manifest"],
                             order=order, pool=len(rows), files=r["files"], rules="+".join(evidence[0]),
                             scanned=valid, invalid=invalid, marked=int((marks > 0).sum()),
                             strong=int((marks >= 3).sum()), signal=st.sha(marks.tobytes()),
                             control=st.sha(control.tobytes()), **hashes))
        output[k] = (ranks, marks, control)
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
        ranks, marks, control = predictions[k]
        assert len(gold[k]) == int(old["labels"])
        best = {a: min((int(ranks[a][i]) for i in gold[k]), default=0) for a in NAMES}
        assert all(int(old[a]) == best[a] for a in BASES)
        for i, orig in sorted(gold[k].items()):
            assert all(int(orig[a]) == ranks[a][i] for a in BASES)
            edits.append(dict(issue=k, id=i+1, strength=marks[i], placebo=control[i],
                              **{a: ranks[a][i] for a in NAMES}))
        cases.append(dict(issue=k, wave=wave, repo=rec["repo"], group=old["group"], separate=old["separate"],
                          labels=len(gold[k]), rules=rec["rules"], candidates=rec["pool"],
                          marked=rec["marked"], labeled=sum(int(marks[i] > 0) for i in gold[k]),
                          strongest=max((int(marks[i]) for i in gold[k]), default=0), **best))
    return cases, edits


def main():
    from atlas.ninth import descriptions, wave
    from atlas.ninth_graph import sources

    assert __debug__ and sys.argv[3:] in ([], ["--verify"])
    assert wave in [*st.WAVES[:-1], "twentieth"]
    assert os.environ["GIT_NO_LAZY_FETCH"] == os.environ["GIT_NO_REPLACE_OBJECTS"] == "1"
    verify = len(sys.argv) == 4
    receipts, output = score(wave, Path(sys.argv[2]), sources, descriptions())
    save(wave, "receipts", receipts, verify)
    cases, edits = evaluate(wave, output, receipts)
    save(wave, "paired", cases, verify)
    save(wave, "edits", edits, verify)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
