"""Reconcile per-declaration searches and score the factorial and shuffled controls."""

import argparse
import csv
import gzip
import hashlib
import json
import lzma
import math
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path
from statistics import mean

import numpy as np

from inference import save
from verify import read

N = 214
groups = ["calls", "fields", "control", "receiver"]


def odds(size, hits, budget=10):
    if hits == 0 or budget <= 0:
        return 0.0
    if size - hits < budget:
        return 1.0
    return 1 - math.comb(size - hits, budget) / math.comb(size, budget)


def extract(work, folder):
    base = work / "prospective/graphs-factor"
    rows = []
    with gzip.open(folder / "factor-projections.tsv.gz", "wb", compresslevel=5) as f:
        for report in read(folder / "eligibility.csv"):
            k = report["issue"]
            info = json.loads((base / (k + ".json")).read_bytes())
            assert info["issue"] == k and info["repo"] == report["repo"]
            path = base / (k + ".tsv.gz")
            assert info["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
            raw = gzip.decompress(path.read_bytes())
            f.write(b"K\t" + k.encode() + b"\n")
            f.write(raw)
            rows.append({**info, "raw_sha256": hashlib.sha256(raw).hexdigest()})
    save(folder / "factor-build.csv", rows)


def decode(stream, record):
    n = int(record["methods"])
    dist = np.zeros((n, N), dtype=np.uint8)
    changed = np.full(N, -1, dtype=np.int64)
    visited = np.zeros(N, dtype=np.int64)
    counts = np.zeros(N, dtype=np.int64)
    possible = np.zeros(N, dtype=np.int64)
    sha = hashlib.sha256()
    last = 0
    controls = []
    for line in stream:
        sha.update(line)
        p = line.strip().split(b"\t")
        if p[0] == b"I":
            _, j, c, v, w = map(int, [0, *p[1:]])
            assert 0 <= j < N and changed[j] < 0
            changed[j], visited[j], counts[j] = c, v, w
        elif p[0] == b"J":
            col, eligible, movable, roots, seed = map(int, p[1:])
            assert col in (16, 115) and movable <= eligible
            possible[col : col + 99] = movable
            controls.append((col, eligible, movable, roots, seed))
        elif p[0] == b"U":
            i = int(p[1])
            assert last < i <= n
            last = i
            dist[i - 1, :] = np.frombuffer(bytes.fromhex(p[2].decode()), dtype=np.uint8)
        elif p[0] == b"D":
            assert p[1].decode() == record["digest"]
            break
        else:
            raise ValueError(p[0])
    else:
        raise ValueError("truncation")
    assert sha.hexdigest() == record["raw_sha256"]
    assert np.all((0 <= changed) & (changed <= possible)) and np.all(dist <= 24)
    assert np.array_equal(np.count_nonzero(dist, axis=0), counts)
    assert len(controls) == 2 and controls[0][0] == 16 and controls[1][0] == 115
    assert controls[0][1] == controls[1][1] and controls[0][3:] == controls[1][3:]
    assert np.all(visited >= controls[0][3])
    return dist, changed, visited, counts, possible, controls[0][1]


def score(rows, idx, gold, header, data):
    dist, changed, visited, counts, possible, eligible = data
    size = len(rows)
    n = dist.shape[0]
    assert n <= size and size == int(header["pool"])
    assert all(int(r[1]) == i for i, r in enumerate(rows[:n], 1))
    assert all(r[1].startswith("u") for r in rows[n:])
    for mask, f in [(7, "prior_values"), (15, "prior_receiver")]:
        original = np.array([max(0, int(r[idx[f]])) for r in rows[:n]])
        assert np.array_equal(dist[:, mask], original)
    ranged = np.where(dist[:, :16] == 0, 255, dist[:, :16])
    for bit in (1, 2, 4, 8):
        assert np.all(ranged[:, np.arange(16) | bit] <= ranged)
    return score_columns(
        rows,
        gold,
        header,
        dist,
        visited,
        counts,
        15,
        edge=(eligible, possible, changed),
    )


def score_columns(rows, gold, header, dist, visited, counts, ref_col, edge=None):
    n = dist.shape[0]
    size = len(rows)
    all_names = Counter(r[2] for r in rows)
    hit = [i for i, r in enumerate(rows) if r[2] in gold and all_names[r[2]] == 1]
    assert len(hit) == int(header["mapped"])
    real = [i for i in hit if i < n]
    prior = np.array([float(r[4] or 0.0) for r in rows])
    out = []
    inc = np.array([0] + [0.32 / (3 + d) for d in range(1, 25)])
    for col in range(dist.shape[1]):
        d = dist[:, col]
        boosted = prior.copy()
        boosted[:n] += inc[d]
        rank = int(np.count_nonzero(boosted >= boosted[hit].max())) if hit else 0
        if col == ref_col:
            assert rank == int(header["distance"])
        active = d[real]
        active = active[active > 0]
        ahead = tied = correct = best = 0
        if len(active):
            best = int(active.min())
            ahead = int(np.count_nonzero((d > 0) & (d < best)))
            tied = int(np.count_nonzero(d == best))
            correct = int(np.count_nonzero(active == best))
        out.append(
            {
                "issue": header["issue"],
                "repo": header["repo"],
                "col": col,
                **(
                    {
                        "eligible_edges": edge[0],
                        "movable": int(edge[1][col]),
                        "changed": int(edge[2][col]),
                    }
                    if edge is not None
                    else {}
                ),
                "nodes": int(visited[col]),
                "methods": int(counts[col]),
                "targets": len(active),
                "coverage": int(len(active) > 0),
                "best": best,
                "ahead": ahead,
                "tied": tied,
                "correct": correct,
                "solo10": int(best > 0 and ahead + tied <= 10),
                "uniform10": odds(tied, correct, 10 - ahead),
                "random10": odds(size, len(hit)),
                "initialized": int(header["initialized"]),
                "rank": rank,
                "hit": int(0 < rank <= 10),
            }
        )
    return out


def marginals(f, bit):
    return sum(
        (f[i | bit] - f[i]) / (4 * math.comb(3, i.bit_count()))
        for i in range(16)
        if i & bit == 0
    )


def aggregate(folder, all_rows):
    meta = read(folder / "eligibility.csv")
    family = []
    summary = []
    shuffled = []
    metrics = ("methods", "coverage", "targets", "solo10", "uniform10", "hit")
    for group in ("primary", "intake"):
        keys = [r["issue"] for r in meta if group == "intake" or int(r["primary"])]
        data = [all_rows[k] for k in keys]
        n = len(keys)
        assert n == (32 if group == "primary" else 215)
        totals = {
            m: [sum(rows[j][m] for rows in data) for j in range(N)]
            for m in (*metrics, "random10", "changed", "movable", "eligible_edges")
        }
        for mask in range(16):
            summary.append(
                {
                    "group": group,
                    "n": n,
                    "mask": mask,
                    "families": "+".join(
                        g for j, g in enumerate(groups) if mask & (1 << j)
                    )
                    or "local",
                    **{m: totals[m][mask] for m in (*metrics, "random10")},
                    "initialized": sum(0 < r[0]["initialized"] <= 10 for r in data),
                }
            )
        for m in metrics:
            x = totals[m]
            gain = 0.0
            for j, g in enumerate(groups):
                b = 1 << j
                v = marginals(x, b)
                gain += v
                family.append(
                    {
                        "group": group,
                        "n": n,
                        "metric": m,
                        "family": g,
                        "local": x[0],
                        "alone": x[b],
                        "without": x[15 - b],
                        "full": x[15],
                        "last_gain": sum(r[15][m] > r[15 - b][m] for r in data),
                        "last_loss": sum(r[15][m] < r[15 - b][m] for r in data),
                        "average_marginal": round(v, 8),
                    }
                )
            assert math.isclose(x[15] - x[0], gain, abs_tol=1e-7)
            for start, s in [(16, "file_pair"), (115, "project")]:
                values = sorted(x[start : start + 99])
                shuffled.append(
                    {
                        "group": group,
                        "n": n,
                        "metric": m,
                        "control": s,
                        "eligible_edges": totals["eligible_edges"][start],
                        "movable": totals["movable"][start],
                        "mean_changed": mean(totals["changed"][start : start + 99]),
                        "observed": x[15],
                        "average": mean(values),
                        "min": values[0],
                        "median": values[49],
                        "max": values[-1],
                        "at_least_observed": sum(a >= x[15] for a in values),
                    }
                )
    save(folder / "factor-summary.csv", summary)
    save(folder / "factor-families.csv", family)
    save(folder / "factor-shuffles.csv", shuffled)


def verify(folder):
    builds = {r["issue"]: r for r in read(folder / "factor-build.csv")}
    original = {
        r["issue"]: r for r in read(folder / "graphs.csv") if r["view"] == "prior"
    }
    reference = {r["issue"]: r for r in read(folder / "prior-audit.csv")}
    assert len(builds) == len(original) == len(reference) == 215
    assert len({r["classes"] for r in builds.values()}) == 1
    gold = defaultdict(set)
    with gzip.open(folder / "targets.tsv.gz", "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            gold[r["issue"]].add(r["method"])
    out = {}
    with (
        gzip.open(folder / "factor-projections.tsv.gz", "rb") as vectors,
        lzma.open(folder / "methods.tsv.xz", "rt") as f,
    ):
        reader = csv.reader(f, delimiter="\t")
        idx = {k: i for i, k in enumerate(next(reader))}
        for k, it in groupby(reader, lambda r: r[0]):
            assert k not in out
            assert vectors.readline() == b"K\t" + k.encode() + b"\n"
            record = builds[k]
            assert all(
                record[a] == original[k][a]
                for a in ("parent", "digest", "methods", "roots_sha256")
            )
            out[k] = score(
                list(it), idx, gold[k], reference[k], decode(vectors, record)
            )
        assert not vectors.readline() and len(out) == 215
    with gzip.open(folder / "factor-ranks.tsv.gz", "wt") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=next(iter(out.values()))[0].keys(),
            delimiter="\t",
            lineterminator="\n",
        )
        writer.writeheader()
        for rows in out.values():
            writer.writerows(rows)
    aggregate(folder, out)
    print("verified", len(out) * N, "projections")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--folder", type=Path, default=Path("results/ninth"))
    p.add_argument("--work", type=Path)
    opt = p.parse_args()
    if opt.work:
        extract(opt.work, opt.folder)
    verify(opt.folder)
