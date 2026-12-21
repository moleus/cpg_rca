"""Reconcile candidate order and every feature array, including unbound prior keys."""

import csv
import hashlib
import lzma
import sys
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
from body_signal import CHANNELS
from verify_transfer_lab import archive, base, index

waves = ("ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth")


def parts(method):
    path, tail = method.rsplit(":", 1)
    span, name = tail.split(" ", 1)
    a, b = map(int, span.split("-"))
    return path, name, a, b


def explain(rows, terms):
    methods = defaultdict(list)
    for r in rows:
        if r[1].isdecimal():
            path, name, start, end = parts(r[2])
            methods[path].append((name, start, end, r[1]))
    for i, r in enumerate(rows):
        if r[1].isdecimal():
            continue
        assert r[1].startswith("u") and r[4] != "" and not np.any(terms[i])
        path, name, start, end = parts(r[2])
        entries = methods[path]
        names = [z for z in entries if z[0] == name]
        overlaps = [z for z in names if z[1] <= end and z[2] >= start]
        spans = [z for z in entries if z[1:3] == (start, end)]
        assert all(z[1:3] != (start, end) for z in names)
        if overlaps:
            reason = "same_name_overlap"
        elif names:
            reason = "same_name_disjoint"
        elif spans:
            reason = "same_span_other_name"
        elif entries:
            reason = "other_declarations_only"
        else:
            reason = "no_declarations_in_file"
        yield {
            "issue": r[0],
            "id": r[1],
            "method": r[2],
            "prior": r[4],
            "reason": reason,
            "same_name": len(names),
            "overlap": len(overlaps),
            "same_span": len(spans),
            "overlapping_ids": " ".join(z[-1] for z in overlaps),
        }


def run(cache):
    audit = []
    missing = []
    for w in waves:
        records = index(base / "body" / w / "source.csv")
        assert records == index(cache / w / "source.csv")
        refs = index(base / w / "all-audit.csv")
        assert set(records) == {k for k, r in refs.items() if r["primary"] == "1"}
        assert set(records) == {p.stem for p in (cache / w).glob("*.npz")}
        census = index(base.parent.parent / "results" / (w + "-census.csv"))
        with lzma.open(base / w / "methods.tsv.xz", "rt") as f:
            it = csv.reader(f, delimiter="\t")
            next(it)
            for k, lines in groupby(it, lambda z: z[0]):
                if k not in records:
                    continue
                meta = records.pop(k)
                batch = list(lines)
                assert len(batch) == int(meta["rows"]) == int(refs[k]["pool"])
                assert meta["parent"] == census[k]["parent"]
                assert (
                    meta["manifest"]
                    == census[k]["java_manifest_sha256"]
                    == refs[k]["manifest"]
                )
                assert int(meta["files"]) == int(census[k]["regular_java"])
                order = hashlib.sha256(
                    "".join("\t".join(r[:3]) + "\n" for r in batch).encode()
                ).hexdigest()
                with np.load(cache / w / (k + ".npz"), allow_pickle=False) as data:
                    assert tuple(data["names"]) == (*CHANNELS, "mutation")
                    assert order == meta["order"] == str(data["digest"])
                    a = data["scores"]
                    assert a.dtype == np.dtype("<f4") and a.shape == (len(batch), 5)
                    assert np.isfinite(a).all() and (a >= 0).all()
                    assert hashlib.sha256(a.tobytes()).hexdigest() == meta["signals"]
                assert int(meta["bad_span"]) == 0
                why = (
                    list(explain(batch, a)) if int(meta["without_declaration"]) else []
                )
                assert (
                    len(why)
                    == int(meta["without_declaration"])
                    == len([r for r in batch if not r[1].isdecimal()])
                )
                missing.extend(why)
                audit.append(
                    {
                        "wave": w,
                        "issue": k,
                        "rows": len(batch),
                        "unbound": len(why),
                        "empty_declarations": int(meta["empty_terms"]) - len(why),
                        "any_positive": int((a.max(axis=1) > 0).sum()),
                        **{
                            ch: int(np.count_nonzero(v))
                            for ch, v in zip((*CHANNELS, "mutation"), a.T, strict=True)
                        },
                    }
                )
        assert not records
        print("verified body cache", w, len(audit), len(missing), flush=True)
    assert len(audit) == 232 and len(missing) == 59
    archive(base / "body" / "unbound.csv", missing)
    archive(base / "body" / "cache-audit.csv", audit)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
