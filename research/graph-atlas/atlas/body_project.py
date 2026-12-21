"""Build the five source channels without loading targets or the fix revision."""

import csv
import hashlib
import lzma
import os
from itertools import groupby
from pathlib import Path

import numpy as np

from whole.body_signal import observe, projection, row_hash

from .ninth import descriptions, wave
from .ninth_graph import sources
from .report import by_key


def build(directory):
    from whole.choice import HEADER, ROOT, read, save

    folder = ROOT / wave
    census = by_key(wave + "-census")
    cohort = read(folder / "eligibility.csv")
    assert set(census) == {r["issue"] for r in cohort}
    keys = [r["issue"] for r in cohort if r["primary"] == "1"]
    assert keys and len(keys) == len(set(keys))
    raw = descriptions()
    queries = dict(zip(keys, observe([raw[k] for k in keys]), strict=True))
    destination = directory / wave
    destination.mkdir(parents=True, exist_ok=True)
    stats = []
    with lzma.open(folder / "methods.tsv.xz", "rt", encoding="utf-8") as inp:
        reader = csv.reader(inp, delimiter="\t")
        assert next(reader) == HEADER
        for key, group in groupby(reader, lambda r: r[0]):
            if key not in queries:
                continue
            query = queries.pop(key)
            rows = list(group)
            assert all(len(r) == len(HEADER) for r in rows)
            assert len({r[1] for r in rows}) == len(rows)
            pin = census[key]
            names, values, counts = projection(sources(pin), rows, query)
            assert counts["files"] == int(pin["regular_java"])
            assert np.isfinite(values).all() and (values >= 0).all()
            digest = row_hash(rows)
            values = values.astype("<f4")
            out = destination / (key + ".npz")
            tmp = out.with_suffix(".writing.npz")
            np.savez_compressed(tmp, names=names, scores=values, digest=digest)
            with np.load(tmp, allow_pickle=False) as data:
                assert data["digest"].item() == digest
                assert tuple(data["names"]) == names
                assert np.array_equal(data["scores"], values)
            tmp.replace(out)
            stats.append(
                {
                    "issue": key,
                    "parent": pin["parent"],
                    "manifest": pin["java_manifest_sha256"],
                    "order": digest,
                    "signals": hashlib.sha256(values.tobytes()).hexdigest(),
                    **counts,
                }
            )
            print(key, counts["rows"], counts["bad_span"], flush=True)
    assert not queries and len(stats) == len(keys)
    save(destination / "source.csv", stats)


if __name__ == "__main__":
    build(Path(os.environ["BODY_CACHE"]))
