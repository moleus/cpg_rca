"""Verify every operation mask before testing the WSDL filter on its full order."""
import sys
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import numpy as np

from whole.binding50 import bind
from whole.choice import worst
from whole.fit_audit import ROOT, indexed, save, table
from whole.operations46 import signals
from whole.order20 import last
from whole.replay46 import batches

SOURCE = ROOT / "operations46"
OUT = ROOT / "binding50"


def predict(wave, methods):
    contracts = indexed([r for r in table(Path("results/wsdl50.csv")) if r["wave"] == wave])
    previous = indexed(table(SOURCE / f"{wave}-receipts.csv"))
    assert contracts and contracts.keys() <= previous.keys()
    seals, orders = [], {}
    for k, rows, order, base in batches(wave, methods):
        ref = previous.pop(k)
        assert ref["order"] == order and len(rows) == int(ref["pool"])
        assert sha256("".join("\t".join(r[:3]) + "\n" for r in rows).encode()).hexdigest() == order
        assert sha256(base.astype("<i4").tobytes()).hexdigest() == ref["registered"]
        if k not in contracts:
            continue
        evidence = contracts.pop(k)
        names = set(evidence["hashes"].split())
        assert len(names) == int(evidence["operations"]) and int(evidence["files"]) > 0
        for r in rows:
            r[0] = ""
        flags = signals(rows)
        assert sha256(flags.tobytes()).hexdigest() == ref["flags"]
        assert flags[1].sum() == int(ref["operation_n"]) > 0
        marks, scores = bind(rows, base, flags[1], names)
        ranks = {a: worst(v) for a, v in scores.items()}
        for name, pos in ranks.items():
            assert np.array_equal(last(scores[name]), pos)
            assert not np.any((pos <= 10) & (base > 10) & (marks[name] == 0))
        ids = {r[1]: i for i, r in enumerate(rows)}
        assert len(ids) == len(rows) and k not in orders
        orders[k] = (ids, base, marks, ranks)
        seals.append({"issue": k, "order": order, "pool": len(rows), "manifest": evidence["manifest"],
                      "operation_n": ref["operation_n"], "interface_n": int(marks["interface"].sum()),
                      "mask": sha256(marks["interface"].tobytes()).hexdigest(),
                      **{a: sha256(v.astype("<i4").tobytes()).hexdigest() for a, v in ranks.items()}})
    assert not contracts and not previous
    return seals, orders


def evaluate(wave, orders):
    refs = indexed(table(SOURCE / f"{wave}-reports.csv"))
    labels = defaultdict(dict)
    for r in table(SOURCE / f"{wave}-edits.csv"):
        k, i = r["issue"], r["id"]
        assert k in refs and i not in labels[k]
        labels[k][i] = r
    reports, edits = [], []
    for k, (ids, base, marks, ranks) in orders.items():
        gold = labels[k]
        ref = refs[k]
        assert int(ref["labels"]) == len(gold)
        for i, r in gold.items():
            j = ids[i]
            assert base[j] == int(r["registered"]) and marks["interface"][j] <= int(r["operation_flag"])
            edits.append({"issue": k, "id": i, "registered": base[j], "operation": r["operation"],
                          **{a + "_flag": v[j] for a, v in marks.items()}, **{a: v[j] for a, v in ranks.items()}})
        reports.append({"issue": k, "labels": len(gold), "registered": ref["registered"],
                        "operation": ref["operation"], "marked": sum(int(marks["interface"][ids[i]]) for i in gold),
                        **{a: min((v[ids[i]] for i in gold), default=0) for a, v in ranks.items()}})
    return reports, edits


def main():
    assert __debug__ and sys.argv[3:] in ([], ["--verify"])
    wave, methods = sys.argv[1:3]
    assert wave in ("ninth", "eleventh", "twentieth", "twentyfirst")
    seals, orders = predict(wave, Path(methods))
    OUT.mkdir(exist_ok=True)
    reports, edits = evaluate(wave, orders)
    for tag, data in (("receipts", seals), ("reports", reports), ("edits", edits)):
        dest = OUT / f"{wave}-{tag}.csv"
        assert data and dest.exists() == (len(sys.argv) == 4)
        save(dest, data)
    print(wave, len(seals), len(edits), sum(row["interface_n"] for row in seals))


if __name__ == "__main__":
    main()
