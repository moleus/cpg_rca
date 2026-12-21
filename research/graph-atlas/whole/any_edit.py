"""Compare report-level losses on complete method lists, in wave order."""

import argparse
from pathlib import Path

import choice
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logsumexp, softmax
from threadpoolctl import threadpool_limits


def residual(scores, target, model):
    if not target.any():
        raise ValueError("no mapped training target")
    positives = scores[target]
    if model == "mass":
        diff = softmax(scores)
        diff[target] -= softmax(positives)
        return logsumexp(scores) - logsumexp(positives), diff
    if model != "boundary":
        raise ValueError(model)
    temperature = 0.15
    anchor = temperature * logsumexp(positives / temperature)
    ahead = expit((scores[~target] - anchor) / temperature)
    u = ahead.sum()
    loss = u / (u + 9.5) + 0.1 * np.log1p(u)
    slope = 9.5 / (u + 9.5) ** 2 + 0.1 / (u + 1)
    diff = np.empty_like(scores, dtype=float)
    neg = slope * ahead * (1 - ahead) / temperature
    diff[~target] = neg
    diff[target] = -neg.sum() * softmax(positives / temperature)
    return loss, diff


def objective(beta, cases, model):
    shift = beta.copy()
    shift[0] -= 1
    penalty = {"mass": 1.0, "boundary": 0.15}[model]
    loss = penalty * (shift @ shift)
    grad = 2 * penalty * shift
    for x, y in cases:
        value, diff = residual(x @ beta, y, model)
        loss += value
        grad += diff @ x
    return loss, grad


def fit(cases, model):
    start = np.zeros(cases[0][0].shape[1])
    start[0] = 1
    result = minimize(
        objective,
        start,
        args=(cases, model),
        method="L-BFGS-B",
        jac=True,
        options={"ftol": 1e-10, "maxiter": 300},
    )
    if not result.success or not np.isfinite(result.x).all():
        raise ValueError(result.message)
    return result.x


def evaluate(wave, catalog, features, models, cases, path):
    records, top = [], []
    for ref, rows, prior, x, y, columns, _ in choice.stream(wave, catalog, True):
        assert columns == features
        assert int(ref["gold"]) == y.sum() > 0
        x = x.astype(np.float64)
        scores = choice.predict(prior, x, models)
        record = {k: ref[k] for k in ("issue", "repo", "gold", "pool", "mapped")}
        for name, vector in scores.items():
            ranks = choice.worst(vector)
            record[name] = choice.place(vector, y)
            tenth = np.partition(vector, -10)[-10] if len(vector) >= 10 else -np.inf
            for i in np.flatnonzero(vector >= tenth):
                top.append(
                    {
                        "issue": ref["issue"],
                        "model": name,
                        "id": rows[i][1],
                        "method": rows[i][2],
                        "rank": ranks[i],
                        "score": vector[i],
                        "target": int(y[i]),
                    }
                )
        records.append(record)
        cases.append((x, y))
    assert len(records) == choice.PRIMARY.get(wave, 79)
    choice.save(path / "cases.csv", records)
    choice.save(path / "top.tsv", top, "\t")
    choice.save(path / "groups.csv", list(groups(records, ["initialized", *models])))


def groups(records, names):
    for key in ["all", "single", "multiple", *sorted({r["repo"] for r in records})]:
        rows = [
            r
            for r in records
            if key
            in {"all", r["repo"], "single" if int(r["gold"]) == 1 else "multiple"}
        ]
        for model in names:
            ranks = np.array([r[model] for r in rows])
            base = np.array([r["initialized"] for r in rows])
            success = (ranks > 0) & (ranks <= 10)
            before = (base > 0) & (base <= 10)
            yield {
                "group": key,
                "model": model,
                "n": len(rows),
                "top1": (ranks == 1).sum(),
                "top10": success.sum(),
                "gains": (success & ~before).sum(),
                "losses": (~success & before).sum(),
                "missing": (ranks == 0).sum(),
            }


def run(destination):
    waves = choice.WAVES
    catalogs = {wave: choice.catalog(wave) for wave in waves}
    choice.separate(catalogs.values())
    cases, schema = [], set()
    for wave in waves[:3]:
        for ref, _, _, x, y, columns, _ in choice.stream(wave, catalogs[wave], True):
            assert y.sum() == int(ref["gold"]) > 0
            cases.append((x.astype(np.float64), y))
            schema.add(columns)
    (features,) = schema
    assert features[0] == "prior_rank" and len(cases) == 118
    for wave, count in zip((*waves[3:], "future"), (118, 144, 153, 232), strict=True):
        assert len(cases) == count
        path = destination / wave
        path.mkdir(parents=True, exist_ok=True)
        models = {"flow": choice.fit(cases, len(features))}
        for name in ("mass", "boundary"):
            models[name] = fit(cases, name)
        choice.save(
            path / "weights.csv",
            [
                {"model": name, "feature": key, "weight": value}
                for name, beta in models.items()
                for key, value in zip(features, beta, strict=True)
            ],
        )
        if wave != "future":
            evaluate(wave, catalogs[wave], features, models, cases, path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    with threadpool_limits(1):
        run(parser.parse_args().destination)
