"""Reproject clipped descriptions for the 79 known reports. No edits or refitting."""

import csv
import hashlib
import lzma
import math
import os
import re
from collections import Counter
from itertools import groupby
from pathlib import Path

import numpy as np

from whole import body_signal as bs


def inputs(log, header, frame):
    return {
        "available": (log, header, frame),
        "first_log": (log[:1], header, frame),
        "first_frame": (log, header, frame[:1]),
        "no_frames": (log, header, []),
        "no_headers": (log, [], frame),
        "logs_only": (log, [], []),
        "one_log_only": (log[:1], [], []),
        "no_logs": ([], header, frame),
        "empty": ([], [], []),
    }


def project(raw, rows, observations):
    # All interventions use subsets of the query. A term's document frequency
    # and every method length are invariant. Scan each source interval once.
    files = {
        p: re.split(r"\r\n?|\n", b.decode("utf8", "replace")) for p, b in raw.items()
    }
    points, intervals = bs.locate(files, rows, observations[2])
    first, _ = bs.locate(files, rows, observations[2][:1])
    variants = inputs(*observations)
    queries = []
    counts = []
    for logs, headers, frames in variants.values():
        ps = (points if frames == observations[2] else first) if frames else set()
        lines = [files[p][n - 1] for p, n in sorted(ps)]
        q = [
            set().union(*(bs.symbols(s) for s in group))
            for group in (logs, headers, frames, lines)
        ]
        queries.append((*q, set().union(*q)))
        counts.append([len(logs), len(headers), len(frames), len(ps)])
    vocabulary = queries[0][-1]
    assert all(q[-1] <= vocabulary for q in queries)
    df = Counter()
    docs = []
    for interval in intervals:
        match, mutation, size = set(), set(), 0
        if interval:
            path, start, end = interval
            assert 1 <= start <= end <= len(files[path])
            for line in files[path][start - 1 : end]:
                words = bs.symbols(line)
                size += len(words)
                terms = words & vocabulary
                match.update(terms)
                if terms and bs.CHANGE.search(line):
                    mutation.update(terms)
        df.update(match)
        docs.append((match, mutation, size))
    n = sum(length > 0 for _, _, length in docs)
    mean = sum(length for _, _, length in docs) / max(n, 1)
    weights = {term: math.log((n + 1) / (count + 0.5)) for term, count in df.items()}
    # Reuse identical term sets across masks, distinguishing possible writes.
    keys = list(
        dict.fromkeys((j == 4, frozenset(v)) for q in queries for j, v in enumerate(q))
    )
    columns = [
        [keys.index((j == 4, frozenset(v))) for j, v in enumerate(q)] for q in queries
    ]
    scores = np.zeros((len(rows), len(keys)), dtype="<f4")
    for i, (match, mutation, size) in enumerate(docs):
        if not match:
            continue
        norm = math.sqrt(1 + size / max(1, mean))
        for j, (use_writes, terms) in enumerate(keys):
            common = terms & (mutation if use_writes else match)
            scores[i, j] = math.fsum(weights[w] for w in common) / norm
    return (
        tuple(variants),
        np.asarray(counts),
        np.stack([scores[:, col] for col in columns]),
    )


def run():
    assert os.environ["ATLAS_INTAKE"] == "fourteenth"
    from whole import choice

    from .ninth import descriptions, wave
    from .ninth_graph import by_key, sources

    assert wave == "fourteenth"
    old = Path(os.environ["BODY_CACHE"]) / wave
    dest = Path(os.environ["CLIP_CACHE"])
    assert dest.resolve() != old.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    stats = choice.read(choice.ROOT / "body" / wave / "source.csv")
    assert len(stats) == 79 and stats == choice.read(old / "source.csv")
    full = {r["issue"]: r for r in stats}
    raw = descriptions()
    census = by_key(wave + "-census")
    obs = dict(zip(full, bs.observe([raw[k] for k in full]), strict=True))
    with lzma.open(choice.ROOT / wave / "methods.tsv.xz", "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        assert next(reader) == choice.HEADER
        for key, block in groupby(reader, lambda row: row[0]):
            if key not in full:
                continue
            r = full.pop(key)
            rows = list(block)
            pin = census[key]
            assert (
                pin["parent"] == r["parent"]
                and pin["java_manifest_sha256"] == r["manifest"]
            )
            assert bs.row_hash(rows) == r["order"]
            files = sources(pin)
            names, counts, values = project(files, rows, obs[key])
            # Spot-check every mask with the original single-query implementation.
            if key in {"DRILL-3245", "PIG-174", "SCM-216"}:
                for i, sub in enumerate(inputs(*obs[key]).values()):
                    _, single, meta = bs.projection(files, rows, sub)
                    assert np.array_equal(single.astype("<f4"), values[i])
                    assert counts[i, 3] == meta["point_lines"]
            del files
            assert counts[0, 3] == int(r["point_lines"])
            assert hashlib.sha256(values[0].tobytes()).hexdigest() == r["signals"]
            with np.load(old / (key + ".npz"), allow_pickle=False) as data:
                assert np.array_equal(data["scores"], values[0])
            assert np.all(values <= values[0]) and not values[-1].any()
            p = dest / (key + ".npz")
            if p.exists():
                with np.load(p, allow_pickle=False) as data:
                    assert (
                        tuple(data["names"]) == names
                        and str(data["order"]) == r["order"]
                    )
                    assert np.array_equal(data["scores"], values) and np.array_equal(
                        data["counts"], counts
                    )
            else:
                tmp = p.with_suffix(".writing.npz")
                np.savez_compressed(
                    tmp, names=names, order=r["order"], scores=values, counts=counts
                )
                tmp.replace(p)
            print(key, len(full), flush=True)
    assert not full


if __name__ == "__main__":
    run()
