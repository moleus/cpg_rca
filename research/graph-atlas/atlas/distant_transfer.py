"""Secondary analysis after the two registered orders have been reproduced."""

import lzma
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from atlas.distant_fit import FITS, NAMES, adjust, describe
from atlas.distant_fit_replay import DEST as TRAIN
from atlas.twentieth_policy import apply
from whole.order20 import OUT, records
from whole.path_mass import worst
from whole.pm_seal import RESULTS, batches, independent_worst
from whole.routes_extract import keyed, read, sha, write

ROOT = RESULTS / "twentieth"
DEST = RESULTS / "fit-transfer20"
ARMS = ("registered", "distant", *FITS, "type_registered", "type_distant", "type_placebo")


def typed(rows, wanted):
    paths = {}
    for row in rows:
        path = row[2].rsplit(":", 1)[0]
        if path not in paths:
            paths[path] = sha(path.encode()) in wanted
    return np.array([paths[r[2].rsplit(":", 1)[0]] and r[3] == "1" for r in rows])


def prioritize(pos, mask):
    if mask.dtype != bool or pos.shape != mask.shape or pos.dtype.kind != "i":
        raise ValueError("priority dimensions")
    return worst(len(pos) * mask.astype(np.int64) - pos)


def predict(rows, original, d, weights, wanted):
    anon = [["", *r[1:]] for r in rows]
    base = original["registered"]
    remote = original["distant"]
    assert np.array_equal(worst(apply(anon, -base, d)["distant"]), remote)
    x = describe(anon, d)
    orders = original.copy()
    for arm in FITS:
        values = adjust(x, remote, weights[arm])
        orders[arm] = worst(values)
        assert np.array_equal(orders[arm], independent_worst(values))
    mask = typed(anon, wanted)
    orders["type_registered"] = prioritize(base, mask)
    orders["type_distant"] = prioritize(remote, mask)
    orders["type_placebo"] = prioritize(remote, np.roll(mask, len(rows) // 2))
    assert tuple(orders) == ARMS and all(len(v) == len(rows) for v in orders.values())
    return orders, mask


def replay(inputs):
    with lzma.open(OUT, "rb") as f:
        for (k, rows), (left, right) in zip(batches("twentieth", set(inputs)), records(), strict=True):
            assert k == left["issue"] == right["issue"]
            n, m = len(rows), int(left["methods"])
            order = sha("".join("\t".join(r[:3]) + "\n" for r in rows).encode())
            assert order == left["candidate_order"] and n == int(left["pool"]) and 0 < m <= n
            d = np.frombuffer(f.read(8 * m), "<i4").reshape(2, m)
            assert sha(d.tobytes()) == left["distances"]
            assert f.read(n) == bytes(4 * int(r[3]) + int(r[15]) for r in rows)
            original = {}
            for arm, ref in zip(ARMS[:2], (left, right), strict=True):
                original[arm] = np.frombuffer(f.read(4 * n), "<i4").astype("<i8")
                assert arm == ref["model"] and sha(original[arm].tobytes()) == ref["worst"]
                assert np.array_equal(worst(-original[arm]), original[arm])
            yield k, rows, order, d, original
        assert not f.read(1)


def stage():
    inputs = keyed(Path("results/type-anchors.csv"))
    history = keyed(TRAIN / "paired.csv")
    assert len(inputs) == 39 and len(history) == 228
    assert {r["repo"] for r in inputs.values()}.isdisjoint(r["repo"] for r in history.values())
    weights = {}
    for r in read(TRAIN / "coefficients.csv"):
        if r["repo"] == "external":
            arm = r["arm"]
            assert arm not in weights and int(r["reports"]) == (228 if arm == "all_reports" else 145)
            weights[arm] = np.array([float(r[n]) for n in NAMES])
    assert tuple(weights) == FITS
    anchors = defaultdict(set)
    pins = keyed(Path("results/twentieth-census.csv"))
    for row in read(Path("results/type-paths.csv")):
        k = row["issue"]
        assert row["parent"] == pins[k]["parent"]
        if row["production"] == "1":
            anchors[k].add(row["file_sha256"])
    predictions, receipts = {}, []
    for k, rows, order, d, original in replay(inputs):
        assert k not in predictions and len(anchors[k]) == int(inputs[k]["production"])
        orders, mask = predict(rows, original, d, weights, anchors[k])
        receipts.append(dict(issue=k, order=order, pool=len(rows), promoted=mask.sum(),
                             **{a: sha(v.astype("<i8").tobytes()) for a, v in orders.items()}))
        predictions[k] = (d, orders, mask)
    assert predictions.keys() == inputs.keys()
    return inputs, predictions, receipts


def grade(inputs, predictions):
    gold = defaultdict(set)
    for r in read(ROOT / "evaluation/edits.csv"):
        assert r["id"] not in gold[r["issue"]]
        gold[r["issue"]].add(r["id"])
    audit = keyed(ROOT / "evaluation/cases.csv")
    assert audit.keys() == inputs.keys() and set(gold) <= set(audit)
    families = {r["repo"]: int(r["audited_separate"]) for r in read(Path("results/twentieth-families.csv"))}
    paired, edits = [], []
    for k, rows in batches("twentieth", set(inputs)):
        d, orders, mask = predictions.pop(k)
        a = audit[k]
        seen = inputs[k]
        indices = np.array([i for i, r in enumerate(rows) if r[1] in gold[k]], dtype=int)
        assert len(indices) == len(gold[k]) == int(a["mapped"])
        assert len(rows) == int(a["pool"]) and seen["repo"] == a["repo"]
        reached = [d[0, i] for i in indices if i < d.shape[1] and d[0, i] > 0]
        nearest = min(reached, default=-1)
        primary = int(a["primary"]) and families[a["repo"]] and (nearest < 0 or nearest >= 3)
        row = {"issue": k, "repo": a["repo"], "separate": families[a["repo"]], "scope": a["scope"],
               "primary_difficult": int(primary), "nearest": nearest, "mapped": len(indices),
               "rootless": int(seen["log_root"] == seen["stack_root"] == "0"),
               "promoted": mask.sum(), "edited_promoted": mask[indices].sum()}
        paired.append(dict(**row, **{a: min(v[indices], default=0) for a, v in orders.items()}))
        assert int(a["panel"]) == int(primary) and int(a["deep_bothcall"]) == nearest
        assert all(paired[-1][arm] == int(a[arm]) for arm in ARMS[:2])
        for i in indices:
            edits.append(dict(issue=k, id=rows[i][1], promoted=int(mask[i]),
                              **{a: int(v[i]) for a, v in orders.items()}))
    assert not predictions and len(paired) == 39 and sum(r["separate"] for r in paired) == 28
    return paired, edits


def summarize(rows):
    groups = {"all": rows, "separate": [r for r in rows if r["separate"]],
              "primary_difficult": [r for r in rows if r["primary_difficult"]],
              "rootless": [r for r in rows if r["rootless"]],
              "separate_rootless": [r for r in rows if r["rootless"] and r["separate"]],
              "type": [r for r in rows if r["promoted"]]}
    for group, part in groups.items():
        ref = np.array([0 < r["distant"] <= 10 for r in part], dtype=bool)
        for arm in ARMS:
            hits = np.array([0 < r[arm] <= 10 for r in part], dtype=bool)
            yield {"group": group, "arm": arm, "n": len(part), "projects": len({r["repo"] for r in part}),
                   "top10": hits.sum(), "gains": (hits & ~ref).sum(), "losses": (~hits & ref).sum()}


def main(verify):
    assert __debug__
    inputs, predictions, receipts = stage()
    paired, edits = grade(inputs, predictions)
    for name, rows in (("receipts", receipts), ("paired", paired), ("edits", edits),
                       ("summary", list(summarize(paired)))):
        path = DEST / (name + ".csv")
        if verify:
            assert read(path) == [{k: str(v) for k, v in r.items()} for r in rows]
        else:
            assert not path.exists(), path
            write(path, rows)


if __name__ == "__main__":
    assert sys.argv[1:] in ([], ["--verify"])
    with threadpool_limits(limits=1):
        main(len(sys.argv) == 2)
