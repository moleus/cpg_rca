"""Diagnostic bounds for fixed evidence and monotone ranking rules."""

import argparse
import hashlib
from collections import defaultdict
from pathlib import Path

import body_rank
import choice
import numpy as np
import transfer
from threadpoolctl import threadpool_limits

CORE = ("supplied", "mass", "body_boundary")
BASE = transfer.ARMS[:-1]


def witnesses(x, y):
    if x.ndim != 2 or y.shape != (len(x),) or not np.isfinite(x).all():
        raise ValueError("invalid design")
    for i in np.flatnonzero(y):
        equal = np.ones(len(x), bool)
        ahead = equal.copy()
        for col in x.T:
            equal &= col == col[i]
            ahead &= col >= col[i]
        yield int(i), int(ahead.sum()), int(equal.sum())


def channels(rows, terms):
    if terms.shape != (len(rows), 5):
        raise ValueError("invalid terms")
    graph = np.asarray([r[15:] for r in rows], dtype=int)
    flags = np.asarray([(int(r[3]), bool(r[4])) for r in rows], dtype=int)
    distances = graph[:, 1:7]
    near = np.where(distances > 0, 1 / np.maximum(1, distances), 0)
    return np.column_stack((flags, graph[:, 0] == 0, near, graph[:, 7:], terms))


def candidates(scores, extra):
    ranks = np.stack([choice.worst(scores[name]) for name in BASE])
    consensus = (1 / (10 + ranks)).sum(axis=0)
    second = np.partition(ranks, 1, axis=0)[1]
    result = {"consensus": consensus, "second": -second}
    prod = (extra[:, 0] > 0) & (extra[:, 2] > 0)
    text = extra[:, -5:]
    strength = np.zeros(len(prod))
    for channel in text.T:
        active = prod & (channel > 0)
        strength += np.where(
            active, 1 / (10 + choice.worst(np.where(active, channel, 0))), 0
        )
    path = extra[:, 5:7].max(axis=1)
    result["agreement"] = scores["fusion"] + strength * path
    return result


def analyze(rows, scores, terms, y):
    core = np.column_stack([scores[k] for k in CORE])
    base = np.column_stack([scores[k] for k in BASE])
    extra = channels(rows, terms)
    wider = np.column_stack((base, extra))
    measures = {k: choice.place(v, y) for k, v in candidates(scores, extra).items()}
    targets = []
    for c, b, w in zip(*(witnesses(m, y) for m in (core, base, wider)), strict=True):
        i, n, eq = w
        assert c[0] == b[0] == i
        assert 1 <= eq <= b[2] <= c[2] <= c[1] <= len(y)
        assert (
            eq
            <= n
            <= b[1]
            <= c[1]
            <= int((scores["fusion"] >= scores["fusion"][i]).sum())
        )
        assert b[1] <= min(int((scores[k] >= scores[k][i]).sum()) for k in BASE)
        targets.append(
            {
                "id": rows[i][1],
                "core": c[1],
                "seven": b[1],
                "wider": n,
                "equal_core": c[2],
                "equal_seven": b[2],
                "equal_wider": eq,
            }
        )
    for k in ("core", "seven", "wider", "equal_core", "equal_seven", "equal_wider"):
        measures[k] = min((t[k] for t in targets), default=0)
    assert all(measures["seven"] <= measures[k] for k in ("second", "consensus"))
    assert measures["wider"] <= measures["agreement"]
    return measures, targets


def replay(wave, cache, out):
    ref = transfer.ROOT / "transfer"
    old = wave == "fourteenth"
    saved = transfer.indexed(ref / ("development.csv" if old else "cases.csv"))
    checks = {
        (r["issue"], r["model"]): r
        for r in choice.read(ref / ("cutoffs.csv" if old else "predictions.csv"))
    }
    cohort = transfer.cohort(wave)
    assert saved.keys() == cohort.keys()
    labels = defaultdict(set)
    for r in choice.tsv(transfer.ROOT / wave / "targets.tsv.gz"):
        labels[r["issue"]].add(r["method"])
    stats = transfer.indexed(cache / wave / "source.csv")
    summaries, edits = [], []
    for issue, rows, scores in transfer.stream(wave, cache, cohort):
        key = saved[issue]
        assert int(key["pool"]) == len(rows)
        order = transfer.row_hash(rows)
        for k, vec in scores.items():
            r = checks.pop((issue, k))
            assert r["order" if old else "candidate_order"] == order
            assert (
                hashlib.sha256(vec.astype("<f8").tobytes()).hexdigest() == r["scores"]
            )
        y = choice.labels_for([r[2] for r in rows], labels[issue])
        assert int(key["mapped"]) == y.sum() and len(labels[issue]) == int(key["gold"])
        assert all(choice.place(v, y) == int(key[k]) for k, v in scores.items())
        terms = body_rank.signal(cache / wave, stats[issue], rows, stats[issue])
        bounds, targets = analyze(rows, scores, terms, y)
        best = min(int(key[k]) for k in BASE)
        assert bounds["seven"] <= best and bounds["core"] <= int(key["fusion"])
        values = {
            k: key[k]
            for k in ("issue", "repo", "pool", "mapped", "unique", "outside", "fusion")
        }
        summaries.append(dict(wave=wave, **values, best=best, **bounds))
        edits.extend(dict(wave=wave, issue=issue, **t) for t in targets)
    assert not checks and len(summaries) == len(saved)
    out.mkdir(parents=True, exist_ok=True)
    choice.save(out / (wave + "-limits.csv"), summaries)
    if edits:
        choice.save(out / (wave + "-targets.csv"), edits)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    cli = argparse.ArgumentParser()
    cli.add_argument("wave", choices=("fourteenth", "fifteenth"))
    cli.add_argument("cache", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    with threadpool_limits(1):
        replay(args.wave, args.cache, args.out)
