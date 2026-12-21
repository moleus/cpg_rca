"""Lock ranked predictions before reporting Top 10 on previously unseen projects."""

import argparse
import csv
import hashlib
import json
import lzma
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import any_edit
import body_rank
import choice
import numpy as np
from body_signal import row_hash
from threadpoolctl import threadpool_limits

ROOT = choice.ROOT
FAMILIES = {"any-edit": ("flow", "mass", "boundary"), "body": ("mass", "boundary")}
ARMS = (
    "supplied",
    "initialized",
    "flow",
    "mass",
    "boundary",
    "body_mass",
    "body_boundary",
    "fusion",
)


def indexed(path):
    rows = choice.read(path)
    group = {r["issue"]: r for r in rows}
    assert len(group) == len(rows) > 0
    return group


def models(stage):
    weights = {}
    for family, names in FAMILIES.items():
        table = choice.read(ROOT / family / stage / "weights.csv")
        assert {r["model"] for r in table} == set(names)
        for name in names:
            rows = [r for r in table if r["model"] == name]
            cols = tuple(r["feature"] for r in rows)
            assert len(cols) == len(set(cols))
            beta = np.array([float(r["weight"]) for r in rows])
            assert np.isfinite(beta).all()
            key = "body_" + name if family == "body" else name
            weights[key] = (cols, beta)
    return weights


def predict(rows, terms, weights):
    _, prior, graph, columns, _ = choice.matrix(rows)
    graph = graph.astype(np.float64)
    fields, text = body_rank.features(rows, prior, terms)
    supplier = np.array([r[15] == "0" and r[3] == "1" and r[23] == "1" for r in rows])
    out = {"supplied": prior + 0.25 * supplier, "initialized": prior}
    for model, (keys, beta) in weights.items():
        feature_names, x = (
            (fields, text) if model.startswith("body_") else (columns, graph)
        )
        if keys != feature_names:
            raise ValueError(f"{model} feature mismatch")
        out[model] = x @ beta
    out["fusion"] = sum(
        1 / (10 + choice.worst(out[k])) for k in ("supplied", "mass", "body_boundary")
    )
    assert tuple(out) == ARMS and all(np.isfinite(v).all() for v in out.values())
    return out


def choose(records):
    if not records:
        raise ValueError("empty calibration group")
    totals = {m: sum(0 < int(r[m]) <= 10 for r in records) for m in ARMS}
    return max(ARMS, key=totals.get), totals


def register(development):
    examples = indexed(development)
    if examples.keys() != cohort("fourteenth").keys() or len(examples) != 79:
        raise ValueError("changed development set")
    primary, totals = choose(examples.values())
    paths = [ROOT / f / "future" / "weights.csv" for f in FAMILIES]
    return {
        "primary": primary,
        "top10": totals,
        "development": hashlib.sha256(development.read_bytes()).hexdigest(),
        "weights": {
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in paths
        },
    }


def cohort(wave):
    earlier = [choice.catalog(k) for k in choice.WAVES if k != wave]
    rows = indexed(ROOT / wave / "eligibility.csv")
    assert len(rows) == {"fourteenth": 466, "fifteenth": 91}[wave]
    pairs = indexed(ROOT.parent.parent / "results" / f"{wave}-pairs.csv")
    assert rows.keys() == pairs.keys()
    for key, row in rows.items():
        assert row["repo"] == pairs[key]["repo"]
        flags = [int(row[k]) for k in ("primary", "clean", "strict6")]
        assert set(flags) <= {0, 1} and flags[0] == flags[1] * flags[2]
    choice.separate([*earlier, rows])
    return {k: v for k, v in rows.items() if v["primary"] == "1"}


def stream(wave, cache, registered):
    cohort_ids = set(registered)
    stats = indexed(cache / wave / "source.csv")
    assert stats.keys() == cohort_ids
    source = indexed(ROOT.parent.parent / "results" / f"{wave}-census.csv")
    weights = models("fourteenth" if wave == "fourteenth" else "future")
    with lzma.open(ROOT / wave / "methods.tsv.xz", "rt", encoding="utf-8") as f:
        reader = csv.reader(f, delimiter="\t")
        assert next(reader) == choice.HEADER
        for key, group in groupby(reader, lambda r: r[0]):
            if key not in registered:
                continue
            cohort_ids.remove(key)
            rows = list(group)
            assert all(len(r) == len(choice.HEADER) for r in rows)
            assert len(rows) == len({r[1] for r in rows})
            tree = source[key]
            ref = {
                "issue": key,
                "manifest": tree["java_manifest_sha256"],
                "parent": tree["parent"],
            }
            terms = body_rank.signal(cache / wave, ref, rows, stats[key])
            yield key, rows, predict(rows, terms, weights)
    assert not cohort_ids


def receipt(key, rows, scores):
    order = row_hash(rows)
    for name, vec in scores.items():
        cutoff = np.partition(vec, -10)[-10] if len(vec) >= 10 else -np.inf
        yield {
            "issue": key,
            "model": name,
            "pool": len(rows),
            "candidate_order": order,
            "scores": hashlib.sha256(vec.astype("<f8").tobytes()).hexdigest(),
            "ahead": int((vec > cutoff).sum()),
            "tied": int((vec == cutoff).sum()),
            "cutoff": float(cutoff),
        }


def evaluate(wave, cache, registered, saved=None):
    pool = ROOT / wave
    labels = defaultdict(set)
    for r in choice.tsv(pool / "targets.tsv.gz"):
        labels[r["issue"]].add(r["method"])
    reference = indexed(pool / "all-audit.csv")
    output, top = [], []
    for key, rows, scores in stream(wave, cache, registered):
        if saved is not None:
            for row in receipt(key, rows, scores):
                if next(saved) != {k: str(v) for k, v in row.items()}:
                    raise ValueError(f"unsealed scores for {key}")
        ref = reference[key]
        assert all(
            ref[k] == registered[key][k]
            for k in (
                "repo",
                "gold",
                "primary",
                "clean",
                "strict6",
                "unique",
                "outside",
            )
        )
        y = choice.labels_for([r[2] for r in rows], labels[key])
        assert len(rows) == int(ref["pool"])
        assert len(labels[key]) == int(ref["gold"]) and y.sum() == int(ref["mapped"])
        result = {
            k: ref[k]
            for k in ("issue", "repo", "gold", "mapped", "unique", "outside", "pool")
        }
        for name, vec in scores.items():
            ranks = choice.worst(vec)
            result[name] = choice.place(vec, y)
            cutoff = np.partition(vec, -10)[-10] if len(vec) >= 10 else -np.inf
            for i in np.flatnonzero(vec >= cutoff):
                top.append(
                    {
                        "issue": key,
                        "model": name,
                        "id": rows[i][1],
                        "rank": int(ranks[i]),
                        "score": float(vec[i]),
                        "target": int(y[i]),
                    }
                )
        for name in ("initialized", "supplied"):
            assert result[name] == int(ref[name])
        output.append(result)
    assert len(output) == len(registered)
    if saved is not None:
        assert next(saved, None) is None
    return output, top


def run(stage, cache, dest):
    dest.mkdir(parents=True, exist_ok=True)
    policy = dest / "policy.json"
    development = dest / "development.csv"
    seal = dest / "predictions.csv"
    if stage == "calibrate":
        old = cohort("fourteenth")
        assert len(old) == 79
        records, _ = evaluate("fourteenth", cache, old)
        for family, names in FAMILIES.items():
            prior = indexed(ROOT / family / "fourteenth" / "cases.csv")
            assert set(prior) == set(old)
            for r in records:
                for m in names:
                    k = "body_" + m if family == "body" else m
                    assert r[k] == int(prior[r["issue"]][m])
        choice.save(development, records)
        policy.write_text(json.dumps(register(development), indent=2) + "\n")
        return
    specified = json.loads(policy.read_text())
    if specified != register(development):
        raise ValueError("policy, calibration records or weights changed")
    registered = cohort("fifteenth")
    if not registered:
        raise ValueError("empty primary group")
    if stage == "seal":
        rows = [
            r
            for key, methods, scores in stream("fifteenth", cache, registered)
            for r in receipt(key, methods, scores)
        ]
        choice.save(seal, rows)
        return
    result, top = evaluate("fifteenth", cache, registered, iter(choice.read(seal)))
    primary = specified["primary"]
    for row in result:
        row["registered"] = row[primary]
    choice.save(dest / "cases.csv", result)
    choice.save(dest / "top.tsv", top, "\t")
    groups = list(any_edit.groups(result, ["registered", *ARMS]))
    for flag in ("unique", "outside"):
        subset = [r for r in result if r[flag] == "1"]
        if subset:
            for group in any_edit.groups(subset, ["registered", *ARMS]):
                if group["group"] == "all":
                    groups.append({**group, "group": flag})
    for g in groups:
        g["need"] = (4 * g["n"] + 4) // 5
    choice.save(dest / "groups.csv", groups)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("calibrate", "seal", "evaluate"))
    parser.add_argument("cache", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    with threadpool_limits(1):
        run(args.stage, args.cache, args.destination)
