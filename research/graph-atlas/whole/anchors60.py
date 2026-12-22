"""Retrospective test of alternate stack anchors on the complete candidate orders."""
import argparse
import csv
import lzma
from collections import defaultdict
from hashlib import file_digest, sha256
from itertools import groupby
from pathlib import Path

import numpy as np

from whole import prefix56 as prev
from whole.choice import HEADER, worst
from whole.fit_audit import ROOT, indexed, save, table

OUT = ROOT / "anchors60"
CURRENT = ("twentieth", "twentyfirst")
WAVES = (*prev.WAVES, "twentyfirst")
ARMS = ("distant", "exact", "broad", "bridge", "repeat", "contrast", "shift")


def stream(wave, source):
    if wave not in CURRENT:
        from atlas import state_replay as st
        inv = {r["issue"]: r for r in table(st.SRC / "inventory.csv") if r["wave"] == wave}
        yield from st.history(source, wave, inv)
        return
    folder = ROOT / wave
    files = (folder / "export.sha256").read_text().splitlines()
    expected, = [r.split()[0] for r in files if r.endswith("/methods.tsv.xz")]
    with source.open("rb") as f:
        assert file_digest(f, "sha256").hexdigest() == expected
    ref = indexed(table(folder / "body.csv"))
    with lzma.open(source, "rt", encoding="utf-8", newline="") as src:
        reader = csv.reader(src, delimiter="\t")
        assert next(reader) == HEADER
        for (k, items), (issue, depth, ranks) in zip(
                groupby(reader, lambda r: r[0]), prev.stream(wave, None), strict=True):
            assert k == issue
            proof = ref.pop(k)
            h = sha256()
            rows = []
            for row in items:
                h.update(("\t".join(row[:3]) + "\n").encode())
                row[0] = ""
                rows.append(row)
            assert h.hexdigest() == proof["order"] and len(rows) == int(proof["rows"])
            yield k, rows, proof["order"], depth, ranks
    assert not ref


def extract(rows, depth):
    n, m = len(rows), depth.shape[1]
    assert 0 < m <= n and depth.shape == (2, m)
    fields = ("production", "all_role", "all_deep_receiver", "all_raw_exact", "all_raw_methods")
    ix = [HEADER.index(col) for col in fields]
    out = np.full((len(ix), n), -1, dtype="<i4")
    for i, row in enumerate(rows):
        assert len(row) == len(HEADER) and row[0] == ""
        if i >= m:
            assert row[1].startswith("u")
            continue
        assert row[1] == str(i+1)
        out[:, i] = [int(row[j]) for j in ix]
    assert np.array_equal(out[2, :m], depth[1])
    assert np.all((out[2:] == -1) | (out[2:] > 0))
    assert np.all(np.isin(out[0, :m], [0, 1])) and np.all(np.isin(out[1, :m], [0, 1, 2, 3]))
    return out


def predict(base, depth, attrs):
    n, m = len(base), depth.shape[1]
    prod, role, ordinary, exact, broad = attrs
    eligible = (prod == 1) & (role == 0)
    eligible[:m] &= (depth[0] < 0) | (depth[0] >= 3)
    eligible[m:] = False
    assert np.array_equal(base, worst(-base))
    fresh = eligible & (ordinary < 0)
    masks = {"exact": fresh & (exact > 0), "broad": fresh & (broad > 0),
             "bridge": fresh & ((exact > 0) | (broad > 0)),
             "repeat": eligible & (ordinary > 0) & ((exact > 0) | (broad > 0))}
    masks["contrast"] = masks["exact"] & (broad < 0)
    idx = np.flatnonzero(eligible)
    shifted = np.zeros(n, dtype=bool)
    shifted[idx] = np.roll(masks["bridge"][idx], len(idx) // 2)
    assert shifted.sum() == masks["bridge"].sum()
    masks["shift"] = shifted
    orders = {"distant": base}
    for key, mask in masks.items():
        count = int(mask.sum())
        cost = (base.astype("<i8") + 5) * np.where(mask, count, count + 10)
        orders[key] = worst(-cost).astype("<i4")
    assert tuple(orders) == ARMS
    return orders, masks


def replay(wave, source):
    def reference(kind):
        return table(prev.DEST / f"{wave}-{kind}.csv")
    proof = indexed(reference("proofs"))
    cases = indexed(reference("reports"))
    labels = defaultdict(dict)
    for r in reference("edits"):
        by_id = labels[r["issue"]]
        i = int(r["id"]) - 1
        assert i >= 0 and i not in by_id
        by_id[i] = r
    receipts, reports, changes = [], [], []
    for k, rows, order, depth, ranks in stream(wave, source):
        p = proof.pop(k)
        assert prev.digest(depth) == p["depths"] and len(rows) == int(p["pool"])
        assert int(p["methods"]) == depth.shape[1]
        assert all(prev.digest(ranks[key]) == p[key] for key in prev.BASES)
        attrs = extract(rows, depth)
        orders, masks = predict(ranks["distant"], depth, attrs)
        receipts.append(dict(wave=wave, issue=k, order=order, depths=p["depths"], pool=len(rows),
                             attributes=prev.digest(attrs),
                             **{a: prev.digest(v) for a, v in orders.items()}))
        case = cases.pop(k)
        edits = labels.pop(k, {})
        assert len(edits) == int(case["labels"])
        for i, orig in sorted(edits.items()):
            assert i < len(rows) and rows[i][1] == str(i+1)
            assert all(int(orig[a]) == ranks[a][i] for a in prev.BASES)
            assert int(orig["data"]) == attrs[2, i]
            changes.append(dict(wave=wave, issue=k, id=i+1, data=attrs[2, i],
                                line=attrs[3, i], method=attrs[4, i], selected=int(masks["bridge"][i]),
                                **{a: int(v[i]) for a, v in orders.items()}))
        best = {a: min((int(v[i]) for i in edits), default=0) for a, v in orders.items()}
        assert best["distant"] == int(case["distant"])
        meta = {a: case[a] for a in ("wave", "issue", "repo", "separate", "difficult", "labels")}
        reports.append(dict(**meta, **best, **{a+"N": int(v.sum()) for a, v in masks.items()}))
    assert not proof and not labels and not cases
    assert receipts and reports and changes
    for name, result in zip(("proofs", "reports", "edits"), (receipts, reports, changes), strict=True):
        save(OUT / f"{wave}-{name}.csv", result)


def summary():
    for name, waves, size, hard in (("historical", WAVES[:-2], 228, 145), ("recent", CURRENT, 217, 8)):
        cases = [r for w in waves for r in table(OUT / f"{w}-reports.csv")]
        assert len(indexed(cases)) == size
        difficult = [r for r in cases if int(r["difficult"])]
        assert len(difficult) == hard
        for group, part in (("all", cases), ("hard", difficult),
                            ("separateHard", [r for r in difficult if int(r["separate"])])):
            if group == "separateHard":
                assert len(part) == (101 if name == "historical" else 8)
            def hits(key, cohort=part):
                return {r["issue"] for r in cohort if 0 < int(r[key]) <= 10}
            before = hits("distant")
            for arm in ARMS[1:]:
                after = hits(arm)
                yield {"panel": name, "group": group, "arm": arm, "n": len(part),
                           "active": sum(int(r[arm+"N"]) > 0 for r in part),
                           "before": len(before), "hits": len(after), "gained": len(after-before),
                           "lost": len(before-after), "gains": " ".join(sorted(after-before)),
                           "losses": " ".join(sorted(before-after))}


if __name__ == "__main__":
    assert __debug__
    ap = argparse.ArgumentParser()
    ap.add_argument("wave", choices=(*WAVES, "summary"))
    ap.add_argument("source", type=Path, nargs="?")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.wave == "summary":
        save(OUT / "summary.csv", list(summary()))
    else:
        assert args.source
        replay(args.wave, args.source)
