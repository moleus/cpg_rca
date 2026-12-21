"""Reconcile an evaluated sixteenth intake. Optional independent score reconstruction."""

import csv
import gzip
import lzma
import sys
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from fifteenth_verify import BASE, CHANNELS, FIELDS, keyed, load_weights, reconstruct, sha, worst

WAVE = "sixteenth"
ROOT = BASE / WAVE
RESULT = ROOT / "evaluation"
ARMS = ("initialized", "fusion", "registered")


def verify(cache=None):
    cohort = keyed(ROOT / "eligibility.csv")
    primary = {k for k, r in cohort.items() if int(r["primary"])}
    audit = keyed(ROOT / "all-audit.csv")
    inputs = keyed(ROOT / "source-content.csv")
    census = keyed(BASE.parents[1] / "results/sixteenth-census.csv")
    assert set(cohort) == set(audit) == set(inputs) == set(census) and len(cohort) == 27
    assert sum(int(x["paths"]) for x in inputs.values()) == 59796
    body = keyed(BASE / "body" / WAVE / "source.csv")
    cases = keyed(RESULT / "cases.csv")
    channels = keyed(ROOT / "channels.csv")
    assert primary == set(cases) == set(channels) == set(body)
    receipts = keyed(ROOT / "predictions.csv", "issue", "model")
    ranks = keyed(RESULT / "ranks.csv", "issue", "model")
    labels = defaultdict(set)
    with gzip.open(ROOT / "targets.tsv.gz", "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            k = r["issue"]
            assert k in cohort and r["method"] not in labels[k]
            labels[k].add(r["method"])
    weights = load_weights(False)
    count = full = 0
    with lzma.open(ROOT / "methods.tsv.xz", "rt") as stream:
        reader = csv.reader(stream, delimiter="\t")
        assert next(reader) == ["issue", "id", "method", "production", "prior_score"] + [
            v + "_" + c for v in ("prior", "all") for c in FIELDS
        ]
        for k, part in groupby(reader, lambda r: r[0]):
            ref = audit.pop(k)
            pin = census[k]
            assert inputs[k]["manifest"] == pin["java_manifest_sha256"] == ref["manifest"]
            assert inputs[k]["paths"] == pin["regular_java"] == ref["parsed"]
            assert inputs[k]["parent"] == pin["parent"] and inputs[k]["tree"] == pin["tree"]
            rows = list(part)
            count += len(rows)
            names = Counter(r[2] for r in rows)
            edit = [i for i, r in enumerate(rows) if names[r[2]] == 1 and r[2] in labels[k]]
            assert len(labels[k]) == int(ref["gold"]) and len(edit) == int(ref["mapped"])
            assert len(rows) == len({r[1] for r in rows}) == int(ref["pool"])
            prior = np.array([float(r[4] or 0) for r in rows])
            base_order = worst(prior)
            pos = min((int(base_order[i]) for i in edit), default=0)
            assert pos == int(ref["initialized"])
            if k not in primary:
                continue
            full += len(rows)
            info = body[k]
            h = sha("".join("\t".join(r[:3]) + "\n" for r in rows).encode())
            assert info["order"] == h and info["manifest"] == ref["manifest"]
            assert info["parent"] == pin["parent"] and int(info["rows"]) == len(rows)
            # This collection had no recognized tier. Check the full all-zero
            # matrix digest, not only the count of selected rows.
            if int(channels[k]["matched"]) or sha(bytes(2 * 4 * len(rows))) != channels[k]["matrix"]:
                raise ValueError("Nonempty tier requires replaying the observation extractor")
            vectors = {"initialized": prior}
            if cache:
                with np.load(cache / WAVE / (k + ".npz"), allow_pickle=False) as data:
                    assert str(data["digest"]) == h and tuple(data["names"]) == CHANNELS
                    terms = data["scores"]
                    assert terms.shape == (len(rows), 5) and sha(terms.tobytes()) == info["signals"]
                vectors = reconstruct(rows, terms.astype("<f8"), weights)
                vectors["registered"] = -worst(vectors["fusion"])
            for name in ARMS:
                rec, rank = receipts.pop((k, name)), ranks.pop((k, name))
                assert rec["candidate_order"] == h and int(rec["pool"]) == len(rows)
                assert int(rank["top10"]) == (0 < int(rank["rank"]) <= 10)
                assert rank["rank"] == cases[k][name]
                if name not in vectors:
                    continue
                vec = vectors[name]
                assert sha(vec.astype("<f8").tobytes()) == rec["scores"]
                cutoff = sorted(vec, reverse=True)[9]
                assert float(rec["cutoff"]) == cutoff
                assert int(rec["ahead"]) == (vec > cutoff).sum()
                assert int(rec["tied"]) == (vec == cutoff).sum()
                order = worst(vec)
                assert int(rank["rank"]) == min((order[i] for i in edit), default=0)
                if edit:
                    best = max(vec[i] for i in edit)
                    assert int(rank["ahead"]) == (vec > best).sum()
                    assert int(rank["tied"]) == (vec == best).sum()
            assert cases[k]["registered"] == cases[k]["fusion"]
    assert not audit and not receipts and not ranks
    totals = keyed(RESULT / "summary.csv", "group", "model")
    for group in ("primary", "unique", "outside"):
        keys = [k for k in primary if int(cohort[k][group])]
        for name in ARMS:
            r = totals.pop((group, name))
            prev, curr = ({k for k in keys if 1 <= int(cases[k][m]) <= 10}
                          for m in ("initialized", name))
            assert int(r["reports"]) == len(keys) and int(r["hits"]) == len(curr)
            assert int(r["gains"]) == len(curr - prev) and int(r["losses"]) == len(prev - curr)
            assert int(r["need"]) == len(keys) - len(keys) // 5
            assert r["reaches_threshold"] == (str(int(5 * len(curr) >= 4 * len(keys))) if keys else "")
    assert not totals
    print(len(cohort), "reports", count, "candidates", full, "primary candidates",
          "full reconstruction" if cache else "offline table and initialization check")


if __name__ == "__main__":
    assert __debug__
    with threadpool_limits(limits=1):
        verify(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
