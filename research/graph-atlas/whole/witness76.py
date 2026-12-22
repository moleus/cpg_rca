"""Private replay of public receipts. Emit only counts, indices, and rank changes."""
from collections import defaultdict
import hashlib
from pathlib import Path
import sys

import numpy as np

from whole.drift76 import ARMS, OPS, owners, triggers, operator
from whole.fit_audit import indexed, table, save


def digest(vector):
    return hashlib.sha256(vector.tobytes()).hexdigest()


def via_counts(base, marks):
    """Count all methods ahead or tied in the same tier. No sort or scalar combined score."""
    out = np.zeros(len(base), dtype="<i4")
    offset = 0
    protected = base <= 6
    for use in (protected, *((~protected) & (marks == n) for n in (2, 1, 0))):
        counts = np.bincount(base[use])
        out[use] = offset + counts.cumsum()[base[use]]
        offset += int(use.sum())
    assert offset == len(base) and np.array_equal(out[protected], base[protected])
    return out


def reconstruct(rows, direct, src, flags, names):
    """Count matching declarations per frame triple *before* excluding observed methods."""
    n = len(rows)
    bits = np.zeros(n, dtype="u1")
    keep = []
    matches = {key: [] for key in names}
    method = np.zeros_like(bits)
    owner = np.zeros_like(bits)
    bad = 0
    by_file = defaultdict(list)
    if flags or names:
        for i in range(direct):
            row = rows[i]
            if row[3] == "1":
                file, desc = row[2].rsplit(":", 1)
                span, name = desc.split(" ", 1)
                lo, hi = map(int, span.split("-"))
                by_file[file].append((i, lo, hi, name))
    for file, items in by_file.items():
        raw = src[file]
        lines = raw.decode("utf8", "replace").replace("\r\n", "\n").replace("\r", "\n").split("\n")
        stem = Path(file).name[:-5]
        decls = None
        for i, lo, hi, name in items:
            if not (1 <= lo <= hi <= len(lines)):
                bad += 1
                continue
            eligible = rows[i][15] == "0"
            if eligible:
                keep.append(i)
                if flags:
                    bits[i] = operator(flags, "\n".join(lines[lo-1:hi]))
            for key in names:
                old, cls, expected = key
                if expected != name:
                    continue
                if eligible and old != stem:
                    method[i] = 1
                if decls is None:
                    decls = owners(raw)
                if decls.get((lo, hi, name)) == [cls]:
                    matches[key].append((i, stem, eligible))
    stats = dict(unmatched=0, ambiguous=0, sameStem=0, observed=0, uniqueMoved=0)
    transfers = set()
    for (old, _, _), options in matches.items():
        if not options:
            stats["unmatched"] += 1
        elif len(options) > 1:
            stats["ambiguous"] += 1
        else:
            i, stem, eligible = options[0]
            if stem == old:
                stats["sameStem"] += 1
            elif not eligible:
                stats["observed"] += 1
            else:
                owner[i] = 1
                stats["uniqueMoved"] += 1
                transfers.add((old, stem, i + 1))
    assert sum(stats.values()) == len(names)
    assert np.all(owner <= method)
    ix = np.array(sorted(keep), dtype=int)
    op = (bits != 0).astype("u1")
    joint = owner + op
    rotated = np.zeros_like(bits)
    half = len(ix) // 2
    rotated[np.concatenate((ix[half:], ix[:half]))] = joint[ix]
    assert np.array_equal(np.bincount(joint), np.bincount(rotated))
    marks = dict(owner=owner, method=method, operator=op, joint=joint, rotate=rotated)
    return marks, bits, stats, transfers, len(ix), bad


def main(lab, target, out):
    from atlas import state_replay as st
    from atlas.ninth import descriptions, wave
    from atlas.ninth_graph import sources

    assert wave in "ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth".split()
    proofs = indexed(table(target / f"{wave}-receipts.csv"))
    inventory = {r["issue"]: r for r in st.read(st.SRC / "inventory.csv") if r["wave"] == wave}
    assert inventory.keys() == proofs.keys()
    pins = indexed(table(Path("results") / f"{wave}-census.csv"))
    texts = descriptions()
    keys = sorted(proofs)
    inputs = dict(zip(keys, st.observe([texts[k] for k in keys]), strict=True))
    audit = []
    for k, rows, order, d, orders in st.history(lab, wave, inventory):
        p = proofs.pop(k)
        base = orders["distant"]
        assert digest(base) == p["distant"] and order == p["order"]
        flags, names = triggers(inputs.pop(k))
        assert len(names) == int(p["names"]) and "+".join(sorted(flags)) == p["rules"]
        marks, bits, stats, moves, scanned, bad = reconstruct(
            rows, d.shape[1], sources(pins[k]) if names or flags else {}, flags, names)
        assert scanned == int(p["scanned"]) and bad == int(p["invalid"]) and digest(bits) == p["bits"]
        # A check of the named example only, after computing the marks without issue IDs.
        if k == "PIG-5383":
            assert ("OrcUtils", "HiveUtils", 10114) in moves
        rec = dict(wave=wave, issue=k, names=len(names), **stats,
                   both=int(np.count_nonzero(marks["joint"] == 2)),
                   ownerIDs=" ".join(map(str, np.flatnonzero(marks["owner"]) + 1)),
                   operatorIDs=" ".join(map(str, np.flatnonzero(bits) + 1)),
                   before=int((base <= 10).sum()))
        for j, kind in enumerate(OPS):
            rec[kind] = int(np.count_nonzero(bits & (1 << j)))
        for arm in ARMS:
            m = marks[arm]
            pos = via_counts(base, m)
            assert digest(m) == p[arm+"Mask"] and digest(pos) == p[arm]
            assert np.count_nonzero(m) == int(p[arm+"N"])
            changed = pos != base
            entered = (pos <= 10) & (base > 10)
            dropped = (pos > 10) & (base <= 10)
            assert np.all(m[entered] > 0)
            if np.any(m[dropped]):
                assert np.any(m == 2) and np.all(m[dropped] < 2)
            for field, ix in (("In", entered), ("Out", dropped)):
                assert int(ix.sum()) == int(p[arm+field])
                rec[arm+field] = " ".join(map(str, np.flatnonzero(ix) + 1))
            rec[arm+"After"] = int((pos <= 10).sum())
            rec[arm+"Changed"] = int(changed.sum())
            rec[arm+"Up"] = int((pos < base).sum())
        audit.append(rec)
    assert not proofs and not inputs
    save(out / (wave+".csv"), sorted(audit, key=lambda r: r["issue"]))
    print(wave, len(audit), "verified")


if __name__ == "__main__":
    assert __debug__
    main(*map(Path, sys.argv[2:5]))
