"""Score only the sealed input channels. No labels or new weights are read here."""

import gzip
import hashlib
import json
import os
import subprocess
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from whole import choice, transfer
from . import failure_signals as signals

WAVE = "sixteenth"
MODELS = ("initialized", "fusion", "registered")
FOLDER = choice.ROOT / WAVE


def check_lock():
    if not __debug__ or os.environ["ATLAS_INTAKE"] != WAVE:
        raise RuntimeError("Enable assertions and select the sixteenth intake")
    subprocess.run(["shasum", "-a", "256", "-c", "results/sixteenth-lock.sha256"], check=True)
    policy = json.loads((choice.ROOT / "transfer/policy.json").read_bytes())
    assert policy["primary"] == "fusion"


def expanded(record):
    if set(record) != {"logs", "headers", "frames", "extra"}:
        raise ValueError("Unexpected observation channel")
    for lines in record.values():
        assert isinstance(lines, list) and all(isinstance(s, str) for s in lines)
    initial = record["logs"] + record["headers"]
    frames = record["frames"]
    return signals.query(initial, frames), signals.query(initial + record["extra"], frames)


def score(rows, bases, files, views):
    evidence, invalid = signals.matrices(rows, files, views)
    mat = evidence[1]
    fusion = bases["fusion"]
    registered = signals.order(fusion, mat, rows, False)
    scores = dict(initialized=bases["initialized"], fusion=fusion, registered=registered)
    assert tuple(scores) == MODELS and all(np.isfinite(v).all() for v in scores.values())
    if not mat.any():
        assert np.array_equal(choice.worst(registered), choice.worst(fusion))
    return scores, mat, invalid


def predictions():
    from .ninth_graph import sources

    check_lock()
    cache = Path(os.environ["BODY_CACHE"])
    observed = json.loads(gzip.decompress((cache / "sixteenth-observed.gz").read_bytes()))
    assert observed
    census = transfer.indexed(Path("results/sixteenth-census.csv"))
    assert set(observed) <= census.keys()
    with threadpool_limits(limits=1):
        for k, rows, bases in transfer.stream(WAVE, cache, set(observed)):
            record = observed.pop(k)
            views = expanded(record)
            files = sources(census[k]) if any(views) else {}
            scores, mat, invalid = score(rows, bases, files, views)
            summary = dict(
                issue=k, **{c: len(record[c]) for c in ("logs", "headers", "frames", "extra")},
                recognized=len(views[1]), matched=int(mat.any(axis=1).sum()),
                invalid=invalid, matrix=hashlib.sha256(mat.astype("<i2").tobytes()).hexdigest(),
            )
            yield k, rows, scores, summary
    assert not observed


def seal():
    receipts, channels = [], []
    for key, rows, scores, summary in predictions():
        receipts.extend(transfer.receipt(key, rows, scores))
        channels.append(summary)
    for name, records in (("predictions", receipts), ("channels", channels)):
        path = FOLDER / (name + ".csv")
        if path.exists():
            assert choice.read(path) == [{k: str(v) for k, v in r.items()} for r in records]
        else:
            choice.save(path, records)


if __name__ == "__main__":
    seal()
