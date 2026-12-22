import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from whole.drift76 import ARMS, check_probes, reorder, signals, triggers
from whole.fit_audit import ROOT, indexed, save, table

WAVES = ["ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth"]
ORDERS = ("distant", *ARMS)


def score(lab, out):
    from atlas import state_replay as st
    from atlas.ninth import descriptions, wave
    from atlas.ninth_graph import sources

    assert wave in WAVES
    check_probes(table(out / "probes.csv"))
    inventory = {r["issue"]: r for r in st.read(st.SRC / "inventory.csv") if r["wave"] == wave}
    pins = st.keyed(Path("results") / f"{wave}-census.csv")
    pairs = st.keyed(Path("results") / f"{wave}-pairs.csv")
    ref = st.keyed(st.RESULTS / "constraints42" / f"{wave}-receipts.csv")
    obs = {r["issue"]: r for r in st.read(Path("results/constraints42.csv")) if r["wave"] == wave}
    descriptions_by_key = descriptions()
    keys = sorted(inventory)
    observed = dict(zip(keys, st.observe([descriptions_by_key[k] for k in keys]), strict=True))
    assert ref.keys() == inventory.keys() == obs.keys()
    predictions, receipts = {}, []
    for k, rows, order, d, orders in st.history(lab, wave, inventory):
        r, pin = ref[k], pins[k]
        assert r["manifest"] == pin["java_manifest_sha256"] == inventory[k]["manifest"]
        assert pin["parent"] == pairs[k]["parent"] and r["repo"] == pin["repo"]
        assert order == r["order"] and len(rows) == int(r["pool"])
        assert r["files"] == pin["regular_java"] and r["wave"] == wave
        seen = observed.pop(k)
        assert tuple(map(len, seen)) == tuple(int(obs[k][x]) for x in ("logs", "headers", "frames"))
        assert obs[k]["logs"] == pairs[k]["logs"]
        flags, names = triggers(seen)
        source = sources(pin) if flags or names else {}
        assert not (flags or names) or len(source) == int(r["files"])
        marks, mask, valid, bad = signals(rows, d.shape[1], source, flags, names)
        del source
        base = orders["distant"]
        assert base.shape == (len(rows),) and st.sha(base.tobytes()) == r["distant"]
        ranks = {"distant": base}
        rec = {"wave": wave, "issue": k, "graph": inventory[k]["graph"], "order": order, "pool": len(rows), "files": r["files"],
                   "names": len(names), "rules": "+".join(sorted(flags)), "scanned": valid, "invalid": bad,
                   "bits": st.sha(mask.tobytes()), "distant": r["distant"]}
        for arm in ARMS:
            m = marks[arm]
            pos = reorder(base, m)
            points = np.where(base <= 6, 3, m).astype(np.int64) * (len(rows) + 1) - base
            assert np.array_equal(pos, st.independent_worst(points))
            assert np.array_equal(pos[base <= 6], base[base <= 6])
            assert np.any(m) or np.array_equal(pos, base)
            ranks[arm] = pos
            rec[arm] = st.sha(pos.tobytes())
            rec[arm+"Mask"] = st.sha(m.tobytes())
            rec[arm+"N"] = np.count_nonzero(m)
            rec[arm+"In"] = np.count_nonzero((pos <= 10) & (base > 10))
            rec[arm+"Out"] = np.count_nonzero((pos > 10) & (base <= 10))
        receipts.append(rec)
        predictions[k] = (ranks, marks, mask)
    assert not observed and predictions.keys() == inventory.keys()
    save(out / f"{wave}-receipts.csv", receipts)
    return wave, predictions


def evaluate(wave, predictions, out):
    src = ROOT / "constraints42"
    cases = indexed(table(src / f"{wave}-paired.csv"))
    gold = defaultdict(dict)
    for r in table(src / f"{wave}-edits.csv"):
        key, i = r["issue"], int(r["id"]) - 1
        assert key in predictions and i >= 0 and i not in gold[key]
        gold[key][i] = r
    assert predictions.keys() == cases.keys()
    paired, edits = [], []
    for key in sorted(cases):
        c = cases[key]
        ranks, marks, mask = predictions[key]
        assert int(c["labels"]) == len(gold[key])
        row = {k: c[k] for k in ("wave", "issue", "repo", "group", "separate", "labels", "candidates")}
        for i, orig in sorted(gold[key].items()):
            assert int(orig["distant"]) == ranks["distant"][i]
            edits.append(dict(wave=wave, issue=key, id=i+1, mask=mask[i],
                              **{a: ranks[a][i] for a in ORDERS},
                              **{a+"Mark": marks[a][i] for a in ARMS}))
        for a in ORDERS:
            row[a] = min((int(ranks[a][i]) for i in gold[key]), default=0)
        assert row["distant"] == int(c["distant"])
        for a in ARMS:
            row[a+"N"] = np.count_nonzero(marks[a])
            row[a+"Edits"] = sum(int(marks[a][i] > 0) for i in gold[key])
        paired.append(row)
    save(out / f"{wave}-cases.csv", paired)
    save(out / f"{wave}-edits.csv", edits)


def summary(out):
    rows = [r for w in WAVES for r in table(out / f"{w}-cases.csv")]
    by_id = indexed(rows)
    assert len(by_id) == 228 and sum(int(r["labels"]) for r in rows) == 1027
    assert sum(int(r["candidates"]) for r in rows) == 3159772
    source = indexed(table(Path("results/chooser63.csv")))
    for k, r in by_id.items():
        s = source[k]
        assert (r["group"] != "near") == (s["difficult"] == "1")
        assert all(r[x] == s[x] for x in ("repo", "wave", "separate", "labels", "distant"))
    review = set(indexed(table(ROOT / "transfers67/diagnostic.csv")))
    families = {source[k]["family"] for k in review}
    hard = {k for k in by_id if source[k]["difficult"] == "1"}
    separate = {k for k in hard if source[k]["separate"] == "1"}
    assert review <= hard and (len(hard), len(separate), len(review), len(review & separate)) == (145, 101, 41, 32)
    groups = {"all": set(by_id), "difficult": hard, "separate": separate, "reviewed": review,
                  "reviewedSeparate": review & separate, "other": hard - review,
                  "otherFamilies": {k for k in hard if source[k]["family"] not in families}}
    result = []
    for name, keys in groups.items():
        before = {k for k in keys if 0 < int(by_id[k]["distant"]) <= 10}
        for a in ARMS:
            after = {k for k in keys if 0 < int(by_id[k][a]) <= 10}
            supported = {k for k in keys if int(by_id[k][a+"Edits"])}
            assert after - before <= supported
            result.append({"group": name, "arm": a, "n": len(keys), "before": len(before), "after": len(after),
                               "gained": len(after-before), "lost": len(before-after),
                               "marked": sum(int(by_id[k][a+"N"]) for k in keys),
                               "edits": sum(int(by_id[k][a+"Edits"]) for k in keys),
                               "supported": len(supported), "ceiling": len(supported | before)})
    save(out / "summary.csv", result)


if __name__ == "__main__":
    assert __debug__
    if sys.argv[1] == "summary":
        summary(Path(sys.argv[2]))
    else:
        assert os.environ["GIT_NO_LAZY_FETCH"] == os.environ["GIT_NO_REPLACE_OBJECTS"] == "1"
        target = Path(sys.argv[3])
        evaluate(*score(Path(sys.argv[2]), target), target)
