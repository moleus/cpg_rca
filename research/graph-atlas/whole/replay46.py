"""Score all methods from a verified private export before reading direct edit IDs."""
import csv
import lzma
import sys
from collections import defaultdict
from hashlib import sha256
from itertools import groupby
from pathlib import Path

import numpy as np

from whole.choice import HEADER, worst
from whole.fit_audit import ROOT, indexed, save, table
from whole.operations46 import ARMS, score
from whole.order20 import last, records
from whole.order21 import arrays

RECENT = ("twentieth", "twentyfirst")
DEST = ROOT / "operations46"


def groups(wave, methods):
    if wave in RECENT:
        (expected,) = (s.split()[0] for s in (ROOT / wave / "export.sha256").read_text().splitlines()
                       if s.endswith("/methods.tsv.xz"))
        digest = sha256()
        with methods.open("rb") as f:
            for chunk in iter(lambda: f.read(1048576), b""):
                digest.update(chunk)
        assert digest.hexdigest() == expected
        keys = set(indexed(table(ROOT / wave / "body.csv")))
    else:
        keys = set(indexed(table(ROOT / "state-replay" / f"{wave}-receipts.csv")))
    with lzma.open(methods, "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        assert next(reader) == HEADER
        for k, rows in groupby(reader, lambda r: r[0]):
            if k in keys:
                yield k, list(rows)
                keys.remove(k)
            else:
                assert wave not in RECENT
    assert not keys


def batches(wave, methods):
    stream = groups(wave, methods)
    if wave == "twentyfirst":
        body = indexed(table(ROOT / wave / "body.csv"))
        for (k, rows), (key, _, ranks) in zip(stream, arrays(), strict=True):
            assert k == key
            yield k, rows, body[k]["order"], ranks["registered"]
    elif wave == "twentieth":
        with lzma.open(ROOT / wave / "orders.xz", "rb") as f:
            for (k, rows), (base, other) in zip(stream, records(), strict=True):
                assert k == base["issue"] == other["issue"]
                m, n = int(base["methods"]), len(rows)
                assert n == int(base["pool"]) and sha256(f.read(8 * m)).hexdigest() == base["distances"]
                assert f.read(n) == bytes(4 * int(r[3]) + int(r[15]) for r in rows)
                ranks = np.frombuffer(f.read(4 * n), "<i4").astype("<i8")
                assert sha256(ranks.tobytes()).hexdigest() == base["worst"]
                assert sha256(np.frombuffer(f.read(4 * n), "<i4").astype("<i8").tobytes()).hexdigest() == other["worst"]
                yield k, rows, base["candidate_order"], ranks
            assert not f.read(1)
    else:
        src = ROOT / "pm-transfer"
        receipts = indexed(table(ROOT / "state-replay" / f"{wave}-receipts.csv"))
        inv = indexed([r for r in table(src / "inventory.csv") if r["wave"] == wave])
        assert inv.keys() == receipts.keys()
        with (src / "ranks.xz").open("rb") as f:
            for k, rows in stream:
                pin = inv[k]
                f.seek(int(pin["registered_offset"]))
                raw = f.read(int(pin["registered_bytes"]))
                assert sha256(raw).hexdigest() == pin["registered_sha"]
                assert int(pin["pool"]) == len(rows) == int(receipts[k]["pool"])
                base = np.frombuffer(lzma.decompress(raw), "<i4").reshape(-1, len(rows))[0]
                assert sha256(base.tobytes()).hexdigest() == receipts[k]["registered"]
                assert pin["order"] == receipts[k]["order"]
                yield k, rows, pin["order"], base


def predict(wave, methods):
    receipts, output = [], {}
    for k, rows, order, base in batches(wave, methods):
        assert k not in output and (base > 0).all() and np.array_equal(base, worst(-base))
        assert sha256("".join("\t".join(r[:3]) + "\n" for r in rows).encode()).hexdigest() == order
        for row in rows:
            row[0] = ""
        flags, values = score(rows, base)
        ranks = {"registered": base}
        for a in ARMS:
            ranks[a] = worst(values[a])
            assert np.array_equal(ranks[a], last(values[a]))
            assert not np.any((ranks[a] <= 10) & (base > 10) & (flags[1 if a == "bounded" else ARMS.index(a)] == 0))
        assert np.all(ranks["bounded"][base <= 8] <= 8)
        ids = {r[1]: i for i, r in enumerate(rows)}
        assert len(ids) == len(rows) and all(ids[str(i + 1)] == i for i in range(sum(x.isdigit() for x in ids)))
        output[k] = (ids, flags, ranks)
        receipts.append({"issue": k, "order": order, "pool": len(rows),
                         "flags": sha256(flags.tobytes()).hexdigest(),
                         **{a + "_n": int(v.sum()) for a, v in zip(ARMS[:-1], flags, strict=True)},
                         **{a: sha256(v.astype("<i4").tobytes()).hexdigest() for a, v in ranks.items()}})
    return output, receipts


def evaluate(wave, output):
    if wave == "twentyfirst":
        root = ROOT / wave / "evaluation"
        paired = indexed(table(root / "cases.csv"))
        direct = table(root / "edits.csv")
    else:
        root = ROOT / "state-replay"
        paired = indexed(table(root / f"{wave}-paired.csv"))
        direct = table(root / f"{wave}-edits.csv")
    assert paired.keys() == output.keys()
    gold = defaultdict(dict)
    for r in direct:
        k, i = r["issue"], r["id"]
        assert k in output and i not in gold[k]
        gold[k][i] = r
    reports, edits = [], []
    for k, (ids, flags, ranks) in output.items():
        labels = gold[k]
        old = paired[k]
        assert len(labels) == int(old["mapped" if wave == "twentyfirst" else "labels"])
        targets = {i: ids[i] for i in labels}
        for i, index in targets.items():
            assert int(labels[i]["registered"]) == ranks["registered"][index]
            edits.append({"issue": k, "id": i,
                          **{a + "_flag": v[index] for a, v in zip(ARMS[:-1], flags, strict=True)},
                          **{a: v[index] for a, v in ranks.items()}})
        positions = {a: min((int(v[j]) for j in targets.values()), default=0) for a, v in ranks.items()}
        assert int(old["registered"]) == positions["registered"]
        reports.append({"issue": k, "repo": old["repo"], "labels": len(targets),
                        "marked": sum(int(flags[1, j]) for j in targets.values()), **positions})
    return reports, edits


def main():
    assert __debug__ and sys.argv[3:] in ([], ["--verify"])
    wave, methods = sys.argv[1:3]
    assert wave in ["ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "twentieth", "twentyfirst"]
    output, receipts = predict(wave, Path(methods))
    DEST.mkdir(parents=True, exist_ok=True)
    def store(tag, data):
        file = DEST / f"{wave}-{tag}.csv"
        assert file.exists() == (len(sys.argv) == 4)
        save(file, data)
    store("receipts", receipts)
    reports, edits = evaluate(wave, output)
    store("reports", reports)
    store("edits", edits)
    print(wave, len(reports), len(edits), sum(int(r["pool"]) for r in receipts),
          {k: sum(0 < r[k] <= 10 for r in reports) for k in ("registered", *ARMS)})


if __name__ == "__main__":
    main()
