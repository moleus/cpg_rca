"""Recompute development rankings from archived weights, independent of trainer outputs.

Run from whole. Only historical candidate matrices are inputs. Never open a future cohort.
"""

import csv
import gzip
import hashlib
import json
import lzma
import sys
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

import choice
import numpy as np
from body_signal import CHANNELS
from fourteenth_tables import sign
from threadpoolctl import threadpool_limits

base = choice.ROOT
arms = (
    "supplied",
    "initialized",
    "flow",
    "mass",
    "boundary",
    "body_mass",
    "body_boundary",
    "fusion",
)


def read(path, sep=","):
    with path.open() as f:
        return list(csv.DictReader(f, delimiter=sep))


def archive(path, rows):
    if not path.exists():
        choice.save(path, rows)
    assert read(path) == [{k: str(v) for k, v in r.items()} for r in rows]


def index(path):
    rows = read(path)
    out = {r["issue"]: r for r in rows}
    assert len(out) == len(rows)
    return out


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rank(v):
    _, i, n = np.unique(v, return_inverse=True, return_counts=True)
    return len(v) - (n.cumsum() - n)[i]


def text_matrix(rows, prior, channel):
    arr = [
        -np.log1p(rank(prior) / 10),
        [int(r[3]) for r in rows],
        [int(r[15]) == 0 for r in rows],
        prior,
        [r[4] != "" for r in rows],
    ]
    names = ["prior_rank", "production", "off_root", "prior_score", "retrieved"]
    for name, v in zip((*CHANNELS, "mutation"), channel.T, strict=True):
        names.extend(name + "_" + field for field in ("strength", "share", "producer"))
        use = np.array([r[3] == "1" and r[15] == "0" for r in rows]) & (v > 0)
        arr.extend((np.log1p(v), v / max(1e-10, max(v)), use / (1 + rank(v) / 10)))
    return tuple(names), np.column_stack(arr)


def weights(family, w):
    rows = read(base / family / w / "weights.csv")
    modes = ["mass", "boundary"]
    if family == "any-edit":
        modes.insert(0, "flow")
    assert {r["model"] for r in rows} == set(modes)
    if family == "any-edit" and w != "future":
        assert [r for r in rows if r["model"] == "flow"] == [
            r
            for r in read(base / "choice" / w / "coefficients.csv")
            if r["model"] == "flow"
        ]
    result = {}
    for m in modes:
        b = [r for r in rows if r["model"] == m]
        cols = tuple(r["feature"] for r in b)
        assert len(cols) == len(set(cols))
        vector = np.array([float(r["weight"]) for r in b])
        assert np.isfinite(vector).all()
        result[m] = (cols, vector)
    return result


def groupcheck(path, cases, models):
    groups = read(path / "groups.csv")
    groupnames = {"all", "single", "multiple", *(r["repo"] for r in cases.values())}
    assert len(groups) == len(groupnames) * len(models)
    totals = []
    for g in groups:
        sub = [
            r
            for r in cases.values()
            if g["group"]
            in ("all", r["repo"], "single" if int(r["gold"]) == 1 else "multiple")
        ]
        assert len(sub) == int(g["n"]) > 0
        m = g["model"]
        ranks = [int(r[m]) for r in sub]
        diffs = [
            int(0 < int(r[m]) <= 10) - int(0 < int(r["initialized"]) <= 10) for r in sub
        ]
        assert [int(g[x]) for x in ("top1", "top10", "gains", "losses", "missing")] == [
            ranks.count(1),
            sum(0 < a <= 10 for a in ranks),
            diffs.count(1),
            diffs.count(-1),
            ranks.count(0),
        ]
        if g["group"] == "all":
            by = Counter()
            for r, d in zip(sub, diffs, strict=True):
                by[r["repo"]] += d
            totals.append(
                dict(
                    **g,
                    top3=sum(0 < a <= 3 for a in ranks),
                    mrr30=sum(1 / a for a in ranks if 1 <= a <= 30) / len(sub),
                    p_project=sign(by),
                )
            )
    archive(path / "paired.csv", totals)


def verify(w, family, cache):
    path = base / family / (w if family != "transfer" else "")
    policy = family == "transfer"
    reports = index(path / ("development.csv" if policy else "cases.csv"))
    prev = index(base / "choice" / w / "cases.csv")
    refs = index(base / w / "all-audit.csv")
    selected = {k for k, r in refs.items() if r["primary"] == "1"}
    assert (
        selected == reports.keys()
        and len(selected) == {"twelfth": 26, "thirteenth": 9, "fourteenth": 79}[w]
    )
    gold = defaultdict(set)
    with gzip.open(base / w / "targets.tsv.gz", "rt") as f:
        for t in csv.DictReader(f, delimiter="\t"):
            gold[t["issue"]].add(t["method"])
    families = ("any-edit", "body") if policy else (family,)
    betas = {p: weights(p, w) for p in families}
    known = {p: index(base / p / w / "cases.csv") for p in families}
    saved = {}
    if not policy:
        for t in read(path / "top.tsv", "\t"):
            key = (t["issue"], t["model"], t["id"])
            assert key not in saved
            saved[key] = t
    if "body" in families:
        stats = index(base / "body" / w / "source.csv")
        assert stats == index(cache / w / "source.csv") and stats.keys() == selected
        trees = index(base.parent.parent / "results" / (w + "-census.csv"))
    audit = []
    changes = []
    with lzma.open(base / w / "methods.tsv.xz", "rt") as f:
        it = csv.reader(f, delimiter="\t")
        assert next(it) == choice.HEADER
        for k, itrows in groupby(it, lambda r: r[0]):
            if k not in selected:
                continue
            selected.remove(k)
            rows = list(itrows)
            keys = Counter(r[2] for r in rows)
            y = np.array([keys[r[2]] == 1 and r[2] in gold[k] for r in rows])
            ref = refs[k]
            assert len(rows) == len({r[1] for r in rows}) == int(ref["pool"])
            assert y.sum() == int(ref["mapped"]) == int(ref["gold"]) == len(gold[k]) > 0
            assert all(
                reports[k][f] == ref[f] for f in ("pool", "mapped", "repo", "gold")
            )
            order = hashlib.sha256(
                "".join("\t".join(r[:3]) + "\n" for r in rows).encode()
            ).hexdigest()
            prior = np.array([float(r[4] or 0) for r in rows])
            scores = {"initialized": prior}
            if policy:
                scores["supplied"] = prior + np.array(
                    [
                        0.25 if r[3] == "1" and r[15] == "0" and r[23] == "1" else 0
                        for r in rows
                    ]
                )
            for group in families:
                if group == "any-edit":
                    _, _, matrix, cols, _ = choice.matrix(rows)
                    matrix = matrix.astype(float)
                else:
                    meta = stats[k]
                    assert (
                        order == meta["order"] and meta["parent"] == trees[k]["parent"]
                    )
                    assert (
                        meta["manifest"]
                        == trees[k]["java_manifest_sha256"]
                        == ref["manifest"]
                    )
                    with np.load(cache / w / (k + ".npz"), allow_pickle=False) as data:
                        vals = data["scores"]
                        assert str(data["digest"]) == order and tuple(
                            data["names"]
                        ) == (*CHANNELS, "mutation")
                        assert (
                            hashlib.sha256(vals.tobytes()).hexdigest()
                            == meta["signals"]
                        )
                        assert vals.shape == (len(rows), 5)
                    cols, matrix = text_matrix(rows, prior, vals.astype(float))
                for m, (fields, beta) in betas[group].items():
                    assert fields == cols
                    name = "body_" + m if policy and group == "body" else m
                    scores[name] = matrix.dot(beta)
            if policy:
                scores["fusion"] = sum(
                    1.0 / (rank(scores[m]) + 10)
                    for m in ("supplied", "mass", "body_boundary")
                )
                assert set(scores) == set(arms)
            for m, vec in scores.items():
                assert np.isfinite(vec).all()
                ranks = rank(vec)
                best = int(ranks[y].min())
                assert best == int(reports[k][m]), (k, m, best, reports[k][m])
                if m in ("flow", "initialized", "supplied"):
                    assert int(prev[k][m]) == best
                if m in ("initialized", "supplied"):
                    assert int(ref[m]) == best
                for p in families:
                    key = m.removeprefix("body_") if p == "body" else m
                    if p == "body" and policy and m in ("mass", "boundary"):
                        continue
                    if key in known[p][k]:
                        assert best == int(known[p][k][key])
                cutoff = float(sorted(vec, reverse=True)[9])
                if not policy:
                    for j in np.flatnonzero(vec >= cutoff):
                        t = saved.pop((k, m, rows[j][1]))
                        assert (
                            float(t["score"]) == vec[j]
                            and int(t["rank"]) == ranks[j]
                            and int(t["target"]) == y[j]
                        )
                        if "method" in t:
                            assert t["method"] == rows[j][2]
                audit.append(
                    {
                        "issue": k,
                        "model": m,
                        "pool": len(rows),
                        "order": order,
                        "scores": hashlib.sha256(
                            vec.astype("<f8").tobytes()
                        ).hexdigest(),
                        "rank": best,
                        "tenth": cutoff,
                        "first": int((vec > cutoff).sum()) + 1,
                        "last": int((vec >= cutoff).sum()),
                    }
                )
                old = int(ref["initialized"])
                if (old <= 10) != (best <= 10):
                    changes.append(
                        {
                            "issue": k,
                            "repo": ref["repo"],
                            "model": m,
                            "prior": old,
                            "rank": best,
                            "change": "gain" if best <= 10 else "loss",
                        }
                    )
    assert not selected and not saved
    archive(path / "cutoffs.csv", audit)
    if changes:
        archive(path / "changes.csv", changes)
    if not policy:
        groupcheck(path, reports, scores)
        future = weights(family, "future")
        assert {k: v[0] for k, v in future.items()} == {
            k: v[0] for k, v in betas[family].items()
        }
    else:
        totals = {m: sum(0 < int(r[m]) <= 10 for r in reports.values()) for m in arms}
        reg = json.loads((path / "policy.json").read_text())
        assert reg["top10"] == totals and reg["primary"] == max(totals, key=totals.get)
        assert reg["development"] == digest(path / "development.csv")
        assert reg["weights"] == {
            p + "/future/weights.csv": digest(base / p / "future" / "weights.csv")
            for p in families
        }
    print("verified", family, w, len(reports), len(audit), len(changes), flush=True)


if __name__ == "__main__":
    assert __debug__ and sys.argv[1] in ("any-edit", "body", "transfer")
    with threadpool_limits(1):
        for wave in choice.WAVES[-3:] if sys.argv[1] == "any-edit" else ("fourteenth",):
            verify(wave, sys.argv[1], Path(sys.argv[2]) if len(sys.argv) > 2 else None)
