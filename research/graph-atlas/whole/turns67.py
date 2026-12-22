"""Replay direction changes on the archived first shortest mixed call paths."""
import argparse
import io
from collections import defaultdict
from pathlib import Path

import numpy as np

from whole import anchors60 as anchors
from whole.choice import worst
from whole.fit_audit import ROOT, indexed, save, table
from whole.prefix56 import digest
from whole.routes_extract import OUT as ROUTES
from whole.routes_extract import keyed, load, sha

OUT = ROOT / "turns67"
WAVES = anchors.WAVES[:-2]
ARMS = ("distant", "siblings", "shared", "multi", "production", "shift")


def tree(raw, count, visited):
    prev = np.full(count+1, -1, dtype="<i4")
    depth = np.full(count+1, -1, dtype="<i4")
    role = np.zeros(count+1, dtype="<i4")
    direction = np.zeros(count+1, dtype="<i4")
    methods = 0
    for b in io.BytesIO(raw):
        if b.startswith(b"P\t7\t"):
            _, _, node, back, edge, _ = b.split(b"\t", 5)
            i, j = int(node), int(back)
            assert 0 < i <= count and 0 <= j <= count and prev[i] == -1
            prev[i] = j
            if j:
                direction[i] = {b"caller": -1, b"calls": 1}[edge]
            else:
                assert edge == b"null"
        elif b.startswith(b"R\t"):
            v = b.split(b"\t")
            methods += 1
            assert len(v) == 26 and int(v[1]) == methods
            role[methods] = int(v[9])
            depth[methods] = int(v[24])
    assert methods == count and int(np.sum(prev >= 0)) == visited
    assert np.array_equal(role > 0, prev == 0)
    assert np.array_equal(depth > 0, prev > 0)
    assert np.all((depth == -1) | ((depth > 0) & (depth <= 24)))
    return prev, direction, role, depth


def route(info, i):
    prev, direction, _, distance = info
    if prev[i] < 0:
        return [], ""
    ids, order = [i], []
    while prev[i]:
        assert 0 < prev[i] < len(prev) and len(ids) <= 24
        assert direction[i] in (-1, 1)
        order.append("U" if direction[i] == -1 else "D")
        i = prev[i]
        ids.append(i)
    assert len(order) == max(0, distance[ids[0]])
    return ids[::-1], "".join(reversed(order))


def shape(seq):
    if not seq:
        return "none"
    if "D" not in seq or "U" not in seq:
        return "direct"
    if "DU" not in seq:
        return "siblings"
    if "UD" not in seq:
        return "shared"
    return "multi"


def predict(base, attrs, deep, info):
    prod, role = attrs[:2]
    m = deep.shape[1]
    assert np.array_equal(role[:m], info[2][1:])
    assert np.array_equal(np.where(deep[0] <= 24, deep[0], -1), info[3][1:])
    eligible = (prod == 1) & (role == 0) & (attrs[2] == -1)
    eligible[:m] &= (deep[0] >= 3) | (deep[0] < 0)
    eligible[m:] = False
    masks = {a: np.zeros(len(base), dtype=bool) for a in ARMS[1:]}
    idx = np.flatnonzero(eligible)
    kinds = np.zeros(m, dtype="<i4")
    for pos in np.flatnonzero(info[3][1:] > 0):
        ids, seq = route(info, pos+1)
        group = shape(seq)
        clean = all(prod[j-1] == 1 for j in ids)
        kinds[pos] = (1 + ("direct", "siblings", "shared", "multi").index(group)) * (1 if clean else -1)
        if eligible[pos] and clean:
            masks["production"][pos] = True
            if group != "direct":
                masks[group][pos] = True
    masks["shift"][idx] = np.roll(masks["siblings"][idx], len(idx) // 2)
    assert masks["siblings"].sum() == masks["shift"].sum()
    orders = {"distant": base}
    for arm, mask in masks.items():
        n = int(mask.sum())
        cost = (base.astype("<i8") + 5) * np.where(mask, n, n+10)
        orders[arm] = worst(-cost).astype("<i4")
        assert n or np.array_equal(orders[arm], base)
    return orders, masks, kinds


def replay(wave, lab):
    previous = indexed(table(anchors.OUT / f"{wave}-proofs.csv"))
    cases = indexed(table(anchors.OUT / f"{wave}-reports.csv"))
    refs = keyed(ROUTES / "inventory.csv")
    targets = defaultdict(dict)
    for r in table(anchors.OUT / f"{wave}-edits.csv"):
        i = int(r["id"])
        assert i > 0 and i not in targets[r["issue"]]
        targets[r["issue"]][i] = r
    trees = {}
    for graph, raw in load(lab, None, wave, set(previous)):
        k = graph["issue"]
        ref = refs[k]
        assert graph["view"] == "all" and k not in trees
        assert graph["sha256"] == ref["compressed"] and sha(raw) == ref["stream"]
        assert graph["digest"] == ref["graph"] and raw.endswith(b"D\t"+ref["graph"].encode()+b"\n")
        assert graph["methods"] == ref["methods"]
        trees[k] = tree(raw, int(graph["methods"]), int(graph["visited_bothcall"]))
    assert trees.keys() == previous.keys()
    proofs, reports, changes = [], [], []
    for k, rows, order, depth, ranks in anchors.stream(wave, lab):
        info = trees.pop(k)
        p, case = previous.pop(k), cases.pop(k)
        attrs = anchors.extract(rows, depth)
        base = ranks["distant"]
        assert p["order"] == order and len(rows) == int(p["pool"])
        assert p["attributes"] == digest(attrs) and digest(depth) == p["depths"]
        assert p["distant"] == digest(base)
        orders, masks, kinds = predict(base, attrs, depth, info)
        proofs.append(dict(wave=wave, issue=k, graph=refs[k]["graph"], order=order, pool=len(rows),
                           paths=digest(np.stack(info)), kinds=digest(kinds),
                           **{a: digest(v) for a, v in orders.items()}))
        edits = targets.pop(k, {})
        assert len(edits) == int(case["labels"])
        for i, orig in sorted(edits.items()):
            assert rows[i-1][1] == str(i) and int(orig["distant"]) == base[i-1]
            assert int(orig["data"]) == attrs[2, i-1]
            ids, seq = route(info, i)
            clean = int(bool(ids) and all(attrs[0, j-1] == 1 for j in ids))
            changes.append(dict(wave=wave, issue=k, id=i, data=orig["data"], call=depth[0, i-1],
                                seq=seq, shape=shape(seq), clean=clean,
                                ids=" ".join(map(str, ids)), selected=int(masks["siblings"][i-1]),
                                **{a: int(v[i-1]) for a, v in orders.items()}))
        best = {a: min((int(v[i-1]) for i in edits), default=0) for a, v in orders.items()}
        assert best["distant"] == int(case["distant"])
        meta = {a: case[a] for a in ("wave", "issue", "repo", "separate", "difficult", "labels")}
        reports.append(dict(**meta, **best, **{a+"N": int(v.sum()) for a, v in masks.items()}))
    assert not trees and not previous and not cases and not targets
    for name, result in zip(("proofs", "reports", "edits"), (proofs, reports, changes), strict=True):
        save(OUT / f"{wave}-{name}.csv", result)


if __name__ == "__main__":
    assert __debug__
    ap = argparse.ArgumentParser()
    ap.add_argument("wave", choices=WAVES)
    ap.add_argument("lab", type=Path)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    replay(args.wave, args.lab)
