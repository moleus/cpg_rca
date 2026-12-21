"""Reproduce the 15th-wave receipts with only the frozen key set and feature inputs."""
import csv
import hashlib
import io
import sys
from pathlib import Path

from threadpoolctl import threadpool_limits

import transfer


def run(cache):
    wave = "fifteenth"
    root = transfer.ROOT
    src = cache / wave / "source.csv"
    keys = frozenset(transfer.indexed(src))
    assert len(keys) == 8
    allowed = {
        src, root / wave / "methods.tsv.xz", root.parents[1] / "results/fifteenth-census.csv",
        *(root / name / "future/weights.csv" for name in transfer.FAMILIES),
        *(cache / wave / (k + ".npz") for k in keys),
    }
    allowed = {p.resolve() for p in allowed}
    opened = set()
    collecting = True

    def audit(event, args):
        if collecting and event == "open" and isinstance(args[0], (bytes, str)):
            p = Path(args[0].decode() if isinstance(args[0], bytes) else args[0]).resolve()
            if p.suffix in {".csv", ".gz", ".xz", ".npz", ".tsv", ".json", ".db"}:
                if p not in allowed:
                    raise RuntimeError(f"Unexpected data input {p}")
                opened.add(p)

    with threadpool_limits(1):
        sys.addaudithook(audit)
        # No values for eligibility, answers, prior ranks or outcomes are passed.
        rows = [r for key, methods, scores in transfer.stream(wave, cache, keys)
                for r in transfer.receipt(key, methods, scores)]
        collecting = False
    assert opened == allowed
    assert len(rows) == len(keys) * len(transfer.ARMS) == 64
    buf = io.StringIO()
    out = csv.DictWriter(buf, list(rows[0]), lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    expected = (root / "transfer/predictions.csv").read_bytes()
    assert buf.getvalue().encode() == expected
    print(len(opened), "feature inputs", len(rows), "receipts", hashlib.sha256(expected).hexdigest())


if __name__ == "__main__":
    assert __debug__
    run(Path(sys.argv[1]))
