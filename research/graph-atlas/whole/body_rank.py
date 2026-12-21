"""Train only on preceding projects, lock the fresh arm before reading test labels."""

import argparse
import hashlib
from pathlib import Path

import any_edit
import choice
import numpy as np
from body_signal import CHANNELS, row_hash
from threadpoolctl import threadpool_limits


def features(rows, prior, terms):
    if (
        terms.shape != (len(prior), 5)
        or not np.isfinite(terms).all()
        or terms.min() < 0
    ):
        raise ValueError("invalid signal table")
    prod = np.array([int(r[3]) == 1 for r in rows])
    off = np.array([int(r[15]) == 0 for r in rows])
    inputs = {
        "prior_rank": -np.log1p(choice.worst(prior) / 10),
        "production": prod,
        "off_root": off,
        "prior_score": prior,
        "retrieved": [bool(r[4]) for r in rows],
    }
    for name, vec in zip((*CHANNELS, "mutation"), terms.T, strict=True):
        active = (vec > 0) & prod & off
        rank = choice.worst(vec)
        inputs[name + "_strength"] = np.log1p(vec)
        inputs[name + "_share"] = vec / max(1e-10, vec.max())
        inputs[name + "_producer"] = active / (1 + rank / 10)
    return tuple(inputs), np.column_stack(list(inputs.values()))


def signal(cache, ref, rows, audit):
    if audit["parent"] != ref["parent"] or audit["manifest"] != ref["manifest"]:
        raise ValueError("wrong source revision")
    if len(rows) != int(audit["rows"]) or row_hash(rows) != audit["order"]:
        raise ValueError("different candidates")
    with np.load(cache / (ref["issue"] + ".npz"), allow_pickle=False) as data:
        if data["digest"].item() != audit["order"]:
            raise ValueError("different order")
        if tuple(data["names"]) != (*CHANNELS, "mutation"):
            raise ValueError("different columns")
        values = data["scores"]
    if hashlib.sha256(values.tobytes()).hexdigest() != audit["signals"]:
        raise ValueError("different scores")
    return values.astype(np.float64)


def run(cache, destination, test):
    waves = choice.WAVES
    training = waves if test == "future" else waves[: waves.index(test)]
    selected = training if test == "future" else (*training, test)
    catalogs = {k: choice.catalog(k) for k in selected}
    choice.separate(catalogs.values())
    census = {
        w: {
            r["issue"]: r
            for r in choice.read(choice.ROOT.parents[1] / "results" / f"{w}-census.csv")
        }
        for w in selected
    }
    destination.mkdir(parents=True, exist_ok=True)
    train, schema, reports, top, counts = [], set(), [], [], []
    for wave in (*training, test):
        if wave == test:
            (columns,) = schema
            assert len(train) == sum(choice.PRIMARY.get(k, 79) for k in training)
            models = {k: any_edit.fit(train, k) for k in ("mass", "boundary")}
            choice.save(
                destination / "weights.csv",
                [
                    {"model": k, "feature": col, "weight": v}
                    for k, beta in models.items()
                    for col, v in zip(columns, beta, strict=True)
                ],
            )
            if wave == "future":
                return
        stats = choice.read(cache / wave / "source.csv")
        index = {s["issue"]: s for s in stats}
        assert len(stats) == len(index) == choice.PRIMARY.get(wave, 79)
        for ref, rows, prior, _, y, _, _ in choice.stream(wave, catalogs[wave], True):
            audit = index.pop(ref["issue"])
            reference = {**ref, "parent": census[wave][ref["issue"]]["parent"]}
            terms = signal(cache / wave, reference, rows, audit)
            names, x = features(rows, prior, terms)
            assert np.isfinite(x).all()
            if wave != test:
                assert y.sum() == int(ref["gold"]) > 0
                schema.add(names)
                train.append((x, y))
                continue
            assert columns == names
            scores = choice.predict(prior, x, models)
            result = {k: ref[k] for k in ("issue", "repo", "gold", "pool", "mapped")}
            for name, v in scores.items():
                ranks = choice.worst(v)
                result[name] = choice.place(v, y)
                tenth = np.partition(v, -10)[-10] if len(v) >= 10 else -np.inf
                for i in np.flatnonzero(v >= tenth):
                    top.append(
                        {
                            "issue": ref["issue"],
                            "model": name,
                            "id": rows[i][1],
                            "rank": ranks[i],
                            "score": v[i],
                            "target": int(y[i]),
                        }
                    )
            reports.append(result)
            for name, vec in zip((*CHANNELS, "mutation"), terms.T, strict=True):
                counts.append(
                    {
                        "issue": ref["issue"],
                        "channel": name,
                        "positive": int(np.count_nonzero(vec)),
                        "edits": int(np.count_nonzero(vec[y])),
                        "prior_missed_edits": sum(
                            bool(hit and r[4] == "" and s > 0)
                            for hit, r, s in zip(y, rows, vec, strict=True)
                        ),
                        "rank": choice.place(vec, y) if vec[y].any() else 0,
                    }
                )
        assert not index
    choice.save(destination / "cases.csv", reports)
    choice.save(destination / "top.tsv", top, "\t")
    choice.save(destination / "coverage.csv", counts)
    choice.save(
        destination / "groups.csv",
        list(any_edit.groups(reports, ["initialized", "mass", "boundary"])),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cache", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("test", choices=("fourteenth", "future"))
    args = parser.parse_args()
    with threadpool_limits(1):
        run(args.cache, args.destination, args.test)
