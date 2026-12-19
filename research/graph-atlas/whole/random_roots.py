"""Verify 399 root perturbations on each expanded candidate universe."""

import argparse
import base64
import csv
import gzip
import hashlib
import json
import lzma
from collections import defaultdict
from contextlib import ExitStack
from itertools import groupby
from pathlib import Path
from statistics import mean

import numpy as np

from factor import score_columns
from inference import save
from verify import read, tsv

N = 399


def extract(work, folder):
    base = work / "prospective/graphs-random"
    target = folder / "roots"
    target.mkdir(exist_ok=True)
    records = []
    with ExitStack() as stack:
        for i, r in enumerate(read(folder / "eligibility.csv")):
            k = r["issue"]
            if i % 24 == 0:
                stack.close()
                filename = f"batch-{i // 24 + 1:02d}.xz"
                f = stack.enter_context(lzma.open(target / filename, "wb", preset=1))
            meta = json.loads((base / (k + ".json")).read_bytes())
            assert meta["issue"] == k and meta["repo"] == r["repo"]
            chunk = (base / (k + ".tsv.gz")).read_bytes()
            assert hashlib.sha256(chunk).hexdigest() == meta["sha256"]
            payload = gzip.decompress(chunk)
            f.write(b"K\t" + k.encode() + b"\n" + payload)
            records.append(
                {
                    **meta,
                    "part": filename,
                    "raw_sha256": hashlib.sha256(payload).hexdigest(),
                }
            )
    save(target / "inventory.csv", records)


def decode(stream, record):
    n = int(record["methods"])
    dist = np.zeros((n, N), dtype=np.uint8)
    sha = hashlib.sha256()
    last = 0
    q = []
    for line in stream:
        sha.update(line)
        p = line.rstrip(b"\n").split(b"\t")
        if p[0] == b"Q":
            assert len(p) == 6 and int(p[1]) == len(q)
            q.append(list(map(int, p[2:])))
        elif p[0] == b"Y":
            i = int(p[1])
            assert last < i <= n
            last = i
            a = np.frombuffer(base64.b64decode(p[2], validate=True), dtype=np.uint8)
            assert len(a) == N and 0 < a.max() <= 24
            dist[i - 1] = a
        elif p[0] == b"D":
            assert p[1].decode() == record["digest"]
            break
        else:
            raise ValueError(p[0])
    else:
        raise ValueError("truncation")
    assert len(q) == N and sha.hexdigest() == record["raw_sha256"]
    roots, retained, visited, counts = np.array(q).T
    assert (
        np.all(roots == roots[0])
        and roots[0] == retained[0]
        and np.all(retained <= roots)
    )
    assert np.all(visited >= roots)
    assert np.min(retained[1:200]) >= int(record["forcedGlobal"])
    assert np.min(retained[200:]) >= int(record["forcedLocal"])
    assert np.array_equal(np.count_nonzero(dist, axis=0), counts)
    return dist, roots, retained, visited, counts


def summarize(all_rows, meta, folder):
    summary = []
    for group in ("primary", "intake"):
        keys = [k for k, q in meta.items() if group == "intake" or int(q["primary"])]
        for control, start in (("project", 1), ("same_file", 200)):
            for field in (
                "retained",
                "same",
                "nodes",
                "methods",
                "targets",
                "coverage",
                "solo10",
                "uniform10",
                "hit",
                "different_hit",
                "new_hit",
                "lost_hit",
            ):
                observed = sum(all_rows[k][0][field] for k in keys)
                totals = sorted(
                    sum(all_rows[k][j][field] for k in keys)
                    for j in range(start, start + 199)
                )
                summary.append(
                    {
                        "group": group,
                        "n": len(keys),
                        "control": control,
                        "metric": field,
                        "real": observed,
                        "mean": mean(totals),
                        "min": totals[0],
                        "median": totals[99],
                        "max": totals[-1],
                        "at_least_real": sum(x >= observed for x in totals),
                    }
                )
    save(folder / "root-summary.csv", summary)


def verify(folder):
    builds = {r["issue"]: r for r in read(folder / "roots/inventory.csv")}
    original = {
        r["issue"]: r for r in read(folder / "graphs.csv") if r["view"] == "prior"
    }
    reference = {r["issue"]: r for r in read(folder / "prior-audit.csv")}
    assert len(builds) == len(original) == len(reference) == 215
    assert len({r["classes"] for r in builds.values()}) == 1
    gold = defaultdict(set)
    for r in tsv(folder / "targets.tsv.gz"):
        gold[r["issue"]].add(r["method"])
    out = {}
    with ExitStack() as stack, lzma.open(folder / "methods.tsv.xz", "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        idx = next(reader).index("prior_receiver")
        part = None
        vectors = None
        for k, it in groupby(reader, lambda r: r[0]):
            assert k not in out
            record = builds[k]
            if record["part"] != part:
                if part:
                    assert not vectors.readline()
                stack.close()
                part = record["part"]
                assert part == f"batch-{len(out) // 24 + 1:02d}.xz"
                vectors = stack.enter_context(lzma.open(folder / "roots" / part, "rb"))
            assert vectors.readline() == b"K\t" + k.encode() + b"\n"
            assert all(
                record[a] == original[k][a]
                for a in ("parent", "digest", "methods", "roots_sha256")
            )
            d, roots, retained, visited, counts = decode(vectors, record)
            rows = list(it)
            assert len(rows) == int(reference[k]["pool"])
            assert int(visited[0]) == int(original[k]["visited_receiver"])
            assert all(int(r[1]) == i for i, r in enumerate(rows[: len(d)], 1))
            assert all(r[1].startswith("u") for r in rows[len(d) :])
            assert np.array_equal(
                d[:, 0], [max(0, int(r[idx])) for r in rows[: len(d)]]
            )
            data = score_columns(rows, gold[k], reference[k], d, visited, counts, 0)
            for i, r in enumerate(data):
                r.update(
                    roots=int(roots[i]),
                    retained=int(retained[i]),
                    same=int(retained[i] == roots[i]),
                    different_hit=int(r["hit"] != data[0]["hit"]),
                    new_hit=int(r["hit"] > data[0]["hit"]),
                    lost_hit=int(r["hit"] < data[0]["hit"]),
                )
            out[k] = data
        assert not vectors.readline() and len(out) == 215
    with gzip.open(folder / "root-ranks.tsv.gz", "wt") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=next(iter(out.values()))[0].keys(),
            delimiter="\t",
            lineterminator="\n",
        )
        writer.writeheader()
        for rows in out.values():
            writer.writerows(rows)
    summarize(out, reference, folder)
    print("verified", len(out) * N, "projections")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--folder", type=Path, default=Path("results/ninth"))
    p.add_argument("--work", type=Path)
    opt = p.parse_args()
    if opt.work:
        extract(opt.work, opt.folder)
    verify(opt.folder)
