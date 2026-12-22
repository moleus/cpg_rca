"""Test operation pairs across a gap in the receiver graph on opened panels."""
import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np

from whole import anchors60 as anchors
from whole.choice import worst
from whole.fit_audit import ROOT, indexed, save, table
from whole.operations46 import TOKEN
from whole.prefix56 import digest

OUT = ROOT / "producers66"
PAIRS = (
    ("get is has find lookup fetch read load query resolve check validate verify",
     "set add put insert update write save store persist create build register configure init initialize"),
    ("remove unregister delete drop", "add insert register put create"),
    ("close stop disable deactivate shutdown", "open start enable activate init initialize create"),
    ("open start enable activate", "close stop disable deactivate shutdown"),
    ("decode deserialize parse unmarshal unpack", "encode serialize format marshal pack write"),
    ("receive consume poll take", "send publish produce offer enqueue submit"),
)
ARMS = ("distant", "producer", "root", "file", "other", "same", "shift")


def mapping():
    result = defaultdict(set)
    for consumers, producers in PAIRS:
        for verb in consumers.split():
            result[verb].update(producers.split())
    return dict(result)


PAIRED = mapping()


def key(label):
    path, tail = label.rsplit(":", 1)
    raw = tail.split(" ", 1)[1]
    if not raw or not raw[0].islower():
        return None
    words = tuple(s.lower() for s in TOKEN.findall(raw))
    if len(words) < 2 or any(w.isdecimal() for w in words):
        return None
    if len(words) == 2 and len(words[1]) < 4:
        return None
    return path, words[0], words[1:]


def signals(rows, depth, attrs):
    prod, role, ordinary, exact, _ = attrs
    eligible = (prod == 1) & (role == 0) & (ordinary < 0)
    m = depth.shape[1]
    eligible[:m] &= (depth[0] < 0) | (depth[0] >= 3)
    eligible[m:] = False
    root = role > 0
    consumer = (prod == 1) & (root | (ordinary > 0) | (exact > 0))
    masks = {k: np.zeros(len(rows), dtype=bool) for k in ARMS[1:]}
    files = defaultdict(set)
    direct = defaultdict(set)
    same = defaultdict(set)
    for i in np.flatnonzero(consumer):
        x = key(rows[i][2])
        if x is None:
            continue
        path, verb, obj = x
        if verb in PAIRED:
            same[verb, obj].add((i, path))
            for producer in PAIRED[verb]:
                files[producer, obj].add(path)
                if root[i]:
                    direct[producer, obj].add(path)
    idx = np.flatnonzero(eligible)
    for i in idx:
        x = key(rows[i][2])
        if x is None:
            continue
        path, verb, obj = x
        sources = files.get((verb, obj), set())
        roots = direct.get((verb, obj), set())
        across = len(set(obj)) >= 2
        masks["file"][i] = path in sources
        masks["other"][i] = across and len(sources) > int(path in sources)
        masks["root"][i] = path in roots or (across and bool(roots))
        masks["same"][i] = any(j != i and (path == p or across)
                               for j, p in same.get((verb, obj), ()))
    masks["producer"] = masks["file"] | masks["other"]
    assert np.all(~masks["root"] | masks["producer"])
    masks["shift"][idx] = np.roll(masks["producer"][idx], len(idx) // 2)
    assert masks["producer"].sum() == masks["shift"].sum()
    return masks


def predict(base, masks):
    assert np.array_equal(base, worst(-base))
    orders = {"distant": base}
    for arm, mask in masks.items():
        n = int(mask.sum())
        cost = (base.astype("<i8") + 5) * np.where(mask, n, n + 10)
        orders[arm] = worst(-cost).astype("<i4")
        assert np.array_equal(orders[arm], worst(-orders[arm]))
        assert n or np.array_equal(base, orders[arm])
    assert tuple(orders) == ARMS
    return orders


def replay(wave, source):
    previous = indexed(table(anchors.OUT / f"{wave}-proofs.csv"))
    cases = indexed(table(anchors.OUT / f"{wave}-reports.csv"))
    edits = defaultdict(dict)
    for r in table(anchors.OUT / f"{wave}-edits.csv"):
        key_id = int(r["id"]) - 1
        assert key_id >= 0 and key_id not in edits[r["issue"]]
        edits[r["issue"]][key_id] = r
    receipts, reports, changes = [], [], []
    for issue, rows, order, depth, ranks in anchors.stream(wave, source):
        p = previous.pop(issue)
        attrs = anchors.extract(rows, depth)
        base = ranks["distant"]
        assert p["order"] == order and len(rows) == int(p["pool"])
        assert p["attributes"] == digest(attrs) and digest(depth) == p["depths"]
        assert p["distant"] == digest(base)
        masks = signals(rows, depth, attrs)
        orders = predict(base, masks)
        receipts.append(dict(wave=wave, issue=issue, order=order, pool=len(rows),
                             **{a: digest(v) for a, v in orders.items()},
                             **{a+"Mask": digest(v) for a, v in masks.items()}))
        case = cases.pop(issue)
        targets = edits.pop(issue, {})
        assert len(targets) == int(case["labels"])
        for i, orig in sorted(targets.items()):
            assert rows[i][1] == str(i+1) and int(orig["distant"]) == base[i]
            assert int(orig["data"]) == attrs[2, i]
            changes.append(dict(wave=wave, issue=issue, id=i+1, data=attrs[2, i],
                                call=depth[0, i], selected=int(masks["producer"][i]),
                                **{a: int(v[i]) for a, v in orders.items()}))
        best = {a: min((int(v[i]) for i in targets), default=0) for a, v in orders.items()}
        assert best["distant"] == int(case["distant"])
        meta = {a: case[a] for a in ("wave", "issue", "repo", "separate", "difficult", "labels")}
        found = any(masks["producer"][i] for i in targets)
        reports.append(dict(**meta, **best, marked=int(found), **{a+"N": int(v.sum()) for a, v in masks.items()}))
    assert not previous and not cases and not edits
    for name, result in zip(("proofs", "reports", "edits"), (receipts, reports, changes), strict=True):
        save(OUT / f"{wave}-{name}.csv", result)


def summary():
    for panel, waves, size, hard in (("historical", anchors.WAVES[:-2], 228, 145),
                                     ("recent", anchors.CURRENT, 217, 8)):
        rows = [r for w in waves for r in table(OUT / f"{w}-reports.csv")]
        assert len(indexed(rows)) == size
        difficult = [r for r in rows if int(r["difficult"])]
        assert len(difficult) == hard
        for group, part in (("all", rows), ("hard", difficult),
                            ("separateHard", [r for r in difficult if int(r["separate"])])):
            before = {r["issue"] for r in part if 0 < int(r["distant"]) <= 10}
            marked = {r["issue"] for r in part if int(r["marked"])}
            for arm in ARMS[1:]:
                after = {r["issue"] for r in part if 0 < int(r[arm]) <= 10}
                yield {"panel": panel, "group": group, "arm": arm, "n": len(part),
                           "active": sum(int(r[arm+"N"]) > 0 for r in part), "before": len(before),
                           "hits": len(after), "gained": len(after-before), "lost": len(before-after),
                           "gains": " ".join(sorted(after-before)), "losses": " ".join(sorted(before-after)),
                           "producerMarked": len(marked), "producerCeiling": len(before | marked)}


if __name__ == "__main__":
    assert __debug__
    ap = argparse.ArgumentParser()
    ap.add_argument("wave", choices=(*anchors.WAVES, "summary"))
    ap.add_argument("source", type=Path, nargs="?")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.wave == "summary":
        save(OUT / "summary.csv", list(summary()))
    else:
        assert args.source
        replay(args.wave, args.source)
