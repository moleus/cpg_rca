"""Evaluate randomized root sets with separate labels and frozen candidates."""

import argparse
import base64
import gzip
import json
from collections import Counter
from math import comb
from pathlib import Path

import numpy as np

from score import save, zipped
from source import work
from verify import read

DRAWS = 199
N = 1 + 2 * DRAWS
groups = ["real"] + ["global"] * DRAWS + ["local"] * DRAWS
draws = [0] + list(range(1, DRAWS + 1)) * 2
metrics = [
    "retained",
    "unchanged",
    "visited",
    "reachable",
    "pool",
    "reached",
    "eligible",
    "targets",
    "top10",
    "first",
    "rr30",
    "near10",
    "near100",
    "fair10",
    "fair100",
]


def chance(before, tied, correct, k):
    if not correct or before >= k:
        return 0.0
    left = min(tied, k - before)
    return 1 - comb(tied - correct, left) / comb(tied, left)


def evaluate(ref, prior, sample=False):
    key = ref["issue"]
    path = work / ("sample" if sample else "placebo") / (key + ".all")
    meta = json.loads(Path(str(path) + ".json").read_text())
    assert (
        meta["digest"] == ref["digest"]
        and meta["input_manifest"] == ref["input_manifest"]
    )
    names = {}
    values = {}
    Q = []
    with gzip.open(str(path) + ".tsv.gz", "rb") as f:
        for line in f:
            if line[0] not in b"RQYD":
                continue
            r = line.rstrip(b"\n").split(b"\t")
            if r[0] == b"R":
                i = int(r[1])
                assert i == 1 + len(names)
                names[i] = r[2].decode()
            elif r[0] == b"Y":
                i = int(r[1])
                assert i not in values
                arr = np.frombuffer(
                    base64.b64decode(r[2], validate=True), dtype=np.uint8
                )
                assert arr.shape == (N,) and 0 < arr.max() <= 24
                values[i] = arr
            elif r[0] == b"Q":
                assert int(r[1]) == len(Q)
                Q.append(list(map(int, r[2:])))
            else:
                assert r[1].decode() == ref["digest"]
    assert (
        len(Q) == N and len(names) == meta["methods"] and values.keys() <= names.keys()
    )
    roots, same, visited, reach = np.array(Q).T
    assert np.all(roots == roots[0]) and same[0] == roots[0] and np.all(same <= roots)
    assert np.all(same[1 : 1 + DRAWS] >= meta["forcedGlobal"]) and np.all(
        same[1 + DRAWS :] >= meta["forcedLocal"]
    )
    assert int(visited[0]) == int(ref["visited_receiver"])
    count = np.zeros(N, dtype=np.int64)
    freq = Counter(names.values())
    clean = {}
    for i, a in values.items():
        count += a > 0
        if freq[names[i]] == 1:
            clean[names[i]] = a
    assert np.array_equal(reach, count)
    obs = json.loads(
        gzip.decompress((work / "input" / (key + ".ranking.gz")).read_bytes())
    )
    gold = set(obs["gold"])
    zero = np.zeros(N, dtype=np.uint8)
    d = np.stack([clean.get(k, zero) for k in obs["names"]])
    y = np.array([k in gold for k in obs["names"]], dtype=bool)
    scores = np.array(obs["scores"])[:, None] + np.where(d > 0, 0.32 / (3.0 + d), 0)
    if y.any():
        best = scores[y].max(axis=0)
        rank = (scores >= best).sum(axis=0)
    else:
        rank = np.zeros(N, dtype=int)
    pool = (d > 0).sum(axis=0)
    eligible = (d[y] > 0).any(axis=0)
    targets = (np.stack([clean.get(k, zero) for k in gold]) > 0).sum(axis=0)
    assert int(rank[0]) == int(prior["receiver"]) and int(pool[0]) == int(
        prior["receiver_pool"]
    )
    assert int(targets[0]) == int(prior["receiver_targets"])
    first = np.where(d[y] > 0, d[y], 25).min(axis=0, initial=25)
    before = ((d > 0) & (d < first)).sum(axis=0)
    tied = (d == first).sum(axis=0)
    correct = (d[y] == first).sum(axis=0)
    assert np.array_equal(eligible, correct > 0)
    info = {
        "issue": key,
        "repo": ref["repo"],
        "digest": ref["digest"],
        "roots": int(roots[0]),
        "seed": meta["placeboSeed"],
        "forcedGlobal": meta["forcedGlobal"],
        "forcedLocal": meta["forcedLocal"],
    }
    rows = []
    for j in range(N):
        r = int(rank[j])
        a, b, c = int(before[j]), int(tied[j]), int(correct[j])
        rows.append(
            {
                "issue": key,
                "repo": ref["repo"],
                "model": groups[j],
                "draw": draws[j],
                "roots": int(roots[j]),
                "retained": int(same[j]),
                "unchanged": int(same[j] == roots[j]),
                "visited": int(visited[j]),
                "reachable": int(reach[j]),
                "pool": int(pool[j]),
                "reached": int(targets[j] > 0),
                "eligible": int(eligible[j]),
                "targets": int(targets[j]),
                "rank": r,
                "before": a,
                "tied": b,
                "correct": c,
                "near10": int(c > 0 and a + b <= 10),
                "near100": int(c > 0 and a + b <= 100),
                "fair10": chance(a, b, c, 10),
                "fair100": chance(a, b, c, 100),
                "top10": int(0 < r <= 10),
                "first": int(r == 1),
                "rr30": 1 / r if 0 < r <= 30 else 0,
            }
        )
    return info, rows


def summarize(samples):
    cube = np.array(
        [[[r[m] for m in metrics] for r in rows] for rows in samples], dtype=float
    )
    assert cube.shape == (len(samples), N, len(metrics))
    totals = cube.sum(axis=0)
    out = []
    for model, idx in [("global", 1), ("local", 1 + DRAWS)]:
        for j, m in enumerate(metrics):
            actual = totals[0, j]
            sims = totals[idx : idx + DRAWS, j]
            denom = len(samples) if m == "rr30" else 1
            q = np.quantile(sims, [0.025, 0.5, 0.975])
            out.append(
                {
                    "model": model,
                    "n": len(samples),
                    "metric": m,
                    "real": actual / denom,
                    "mean": sims.mean() / denom,
                    "lo": q[0] / denom,
                    "median": q[1] / denom,
                    "hi": q[2] / denom,
                    "at_least_real": int((sims >= actual).sum()),
                    "draws": DRAWS,
                }
            )
    return out


def run(root, output, subset, sample=False):
    cohort = "past" if sample else "new"
    label = "sample" if sample else "new"

    from sample import ids

    selected = set(ids()) if sample else None
    output.mkdir(exist_ok=True, parents=True)
    by = {
        r["issue"]: r for r in read(root / f"{cohort}-ranks.csv") if r["scope"] == "all"
    }
    cases = [
        r
        for r in read(root / f"{cohort}-build.csv")
        if r["scope"] == "all"
        and (selected is None or r["issue"] in selected)
        and (not subset or r["repo"] in subset)
    ]
    infos = []
    samples = []
    for r in cases:
        info, rows = evaluate(r, by[r["issue"]], sample)
        infos.append(info)
        samples.append(rows)
    with zipped(output / f"{label}-placebo.tsv.gz") as out:
        out.writerow(samples[0][0].keys())
        for rows in samples:
            out.writerows(r.values() for r in rows)
    save(output / f"{label}-placebo.csv", infos)
    save(output / f"{label}-placebo-summary.csv", summarize(samples))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path("results"))
    p.add_argument("--output", type=Path, default=Path("results"))
    p.add_argument("--projects", nargs="+")
    p.add_argument("--sample", action="store_true")
    a = p.parse_args()
    run(a.root, a.output, a.projects, a.sample)
