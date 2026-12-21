"""Conditional method ranking using only measurements available before a fix."""

import argparse
import csv
import lzma
import re
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp
from threadpoolctl import threadpool_limits

from verify import read, tsv

ROOT = Path(__file__).resolve().parent / "results"
WAVES = ("ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth")
SIZES = dict(zip(WAVES, (215, 180, 313, 178, 91, 466), strict=True))
PRIMARY = dict(zip(WAVES[:-1], (32, 41, 45, 26, 9), strict=True))
PARTS = re.compile(r"[A-Z]+(?=[A-Z][a-z]|\d|$)|[A-Z]?[a-z]+|[A-Z]+")
FIELDS = "role values receiver deep_values deep_receiver raw_exact raw_methods store supply literal".split()
VIEWS = ("prior", "all")
HEADER = ["issue", "id", "method", "production", "prior_score"] + [
    v + "_" + f for v in VIEWS for f in FIELDS
]


def worst(scores):
    return len(scores) - np.searchsorted(np.sort(scores), scores)


def place(scores, labels):
    return int(np.count_nonzero(scores >= scores[labels].max())) if labels.any() else 0


def labels_for(names, targets):
    counts = Counter(names)
    return np.array([s in targets and counts[s] == 1 for s in names], bool)


def tokens(value):
    return frozenset(w.lower() for w in PARTS.findall(value) if len(w) >= 3)


def overlap(words, roots):
    counts = Counter(t for terms in words for t in terms)
    observed = set().union(*(words[i] for i in np.flatnonzero(roots)))
    return np.array(
        [
            max((1 / np.sqrt(counts[t]) for t in terms & observed), default=0.0)
            for terms in words
        ]
    )


def matrix(rows):
    names = [r[2] for r in rows]
    prior = np.array([float(r[4] or 0) for r in rows])
    assert np.isfinite(prior).all() and (prior >= 0).all()
    rank = worst(prior)
    graph = np.array([r[5:] for r in rows], dtype=np.int32)
    old, full = np.split(graph, 2, axis=1)
    role, value, receiver, deep, wide, exact, raw, store, supply, literal = full.T
    assert (literal <= supply).all() and (supply <= store).all()
    files, file_tokens, words, shape = {}, [], [], []
    for key in names:
        path, tail = key.rsplit(":", 1)
        span, method = tail.split(" ", 1)
        lo, hi = map(int, span.split("-"))
        stem = path.rsplit("/", 1)[-1][:-5]
        if path not in files:
            files[path] = len(files)
            file_tokens.append(tokens(stem))
        terms = tokens(method)
        words.append(terms)
        shape.append(
            (
                files[path],
                max(1, hi - lo + 1),
                method == stem,
                bool(
                    terms & {"set", "put", "write", "add", "remove", "update", "save"}
                ),
                bool(
                    terms & {"init", "create", "build", "load", "read", "parse", "open"}
                ),
                bool(terms & {"run", "handle", "process", "execute", "call"}),
            )
        )
    file, span, ctor, change, make, handler = np.asarray(shape).T
    size = np.bincount(file)

    def peak(values):
        maxima = np.zeros(len(files))
        np.maximum.at(maxima, file, values)
        return maxima[file]

    def count(mask):
        return np.bincount(file, weights=mask)[file]

    def specific(mask):
        return mask / np.sqrt(max(1, mask.sum()))

    roots = role != 0
    file_roots = np.bincount(file, weights=roots) > 0
    columns = dict(
        prior_rank=-np.log1p(rank / 10),
        prior_score=prior,
        relative=prior / max(prior.max(), 1e-10),
        retrieved=[bool(r[4]) for r in rows],
        production=[int(r[3]) for r in rows],
        span=np.log(span),
        ctor=ctor,
        change=change,
        make=make,
        handler=handler,
        methods=np.log(size[file]),
        file_best=peak(prior),
        file_votes=np.log1p(count(rank <= 20)),
        prior_root=old[:, 0] != 0,
        log_root=(role & 1) != 0,
        frame_root=(role & 2) != 0,
        root_file=file_roots[file],
        method_terms=overlap(words, roots),
        file_terms=overlap(file_tokens, file_roots)[file],
    )
    cut = len(columns)
    reached = receiver > 0
    writers = store.astype(bool) & ~roots
    passed = supply.astype(bool) & ~roots
    columns.update(
        value=value > 0,
        receiver=reached,
        unbounded_value=deep > 0,
        unbounded_receiver=wide > 0,
        exact=exact > 0,
        frames=raw > 0,
        short=np.where(reached, 1 / (receiver + 2), 0),
        rare=specific(reached),
        only_full=reached & (old[:, 2] <= 0),
        connected_file=np.log1p(count(reached)),
        connected_share=count(reached) / size[file],
        nearest_in_file=peak(np.where(wide > 0, 1 / (wide + 2), 0)),
        writer=writers,
        supplier=passed,
        constant=(literal > 0) & ~roots,
        rare_writer=specific(writers),
        rare_supplier=specific(passed),
        writer_file=np.log1p(count(writers)),
        off_stack_writer=writers & ~file_roots[file],
        new_writer=writers & (old[:, 7] == 0),
    )
    x = np.column_stack(list(columns.values())).astype(np.float32)
    assert np.isfinite(x).all()
    return names, prior, x, tuple(columns), cut


def catalog(wave):
    path = ROOT / wave
    meta = read(path / "eligibility.csv")
    audit = read(path / "all-audit.csv")
    index = {r["issue"]: r for r in audit}
    assert len(index) == len(audit) == len(meta) == SIZES[wave]
    assert set(index) == {r["issue"] for r in meta}
    if wave in PRIMARY:
        assert sum(int(r["primary"]) for r in meta) == PRIMARY[wave]
    for r in meta:
        assert all(
            index[r["issue"]][f] == r[f]
            for f in (
                "repo",
                "primary",
                "clean",
                "unique",
                "outside",
                "gold",
                "strict6",
            )
        )
        assert int(r["primary"]) == int(r["clean"]) * int(r["strict6"])
    return index


def separate(sets):
    issues, repos = set(), set()
    for data in sets:
        names = {r["repo"] for r in data.values()}
        if issues.intersection(data) or repos.intersection(names):
            raise ValueError("project or report crosses waves")
        issues.update(data)
        repos.update(names)


def stream(wave, catalog, primary_only):
    path = ROOT / wave
    targets = defaultdict(set)
    for t in tsv(path / "targets.tsv.gz"):
        targets[t["issue"]].add(t["method"])
    assert targets.keys() <= catalog.keys()
    seen = set()
    with lzma.open(path / "methods.tsv.xz", "rt", encoding="utf-8") as f:
        reader = csv.reader(f, delimiter="\t")
        assert next(reader) == HEADER
        for key, group in groupby(reader, lambda r: r[0]):
            assert key not in seen
            seen.add(key)
            ref = catalog[key]
            if primary_only and ref["primary"] != "1":
                continue
            rows = list(group)
            assert all(len(r) == len(HEADER) for r in rows)
            assert len({r[1] for r in rows}) == len(rows) == int(ref["pool"])
            assert len(targets[key]) == int(ref["gold"])
            names, prior, x, columns, cut = matrix(rows)
            y = labels_for(names, targets[key])
            assert y.sum() == int(ref["mapped"])
            assert place(prior, y) == int(ref["initialized"])
            yield ref, rows, prior, x, y, columns, cut
    assert seen == catalog.keys()


def objective(beta, cases):
    diff = beta.copy()
    diff[0] -= 1
    loss = diff @ diff
    grad = 2 * diff
    for x, y in cases:
        scores = x @ beta
        z = logsumexp(scores)
        loss += z - scores[y].mean()
        residual = np.exp(scores - z)
        residual[y] -= 1 / y.sum()
        grad += residual @ x
    return loss, grad


def fit(cases, n):
    assert cases and all(y.any() and len(x) == len(y) for x, y in cases)
    start = np.zeros(n)
    start[0] = 1
    result = minimize(
        objective,
        start,
        args=([(x[:, :n], y) for x, y in cases],),
        method="L-BFGS-B",
        jac=True,
        options=dict(ftol=1e-10, maxiter=300),
    )
    if not result.success or not np.isfinite(result.x).all():
        raise ValueError(result.message)
    return result.x


def train(waves, catalogs):
    cases, schema = [], set()
    for wave in waves:
        for _, _, _, x, y, features, cut in stream(wave, catalogs[wave], True):
            schema.add((features, cut))
            cases.append((x.astype(np.float64), y))
    assert len(cases) == sum(PRIMARY[w] for w in waves)
    ((features, cut),) = schema
    return features, {
        "context": fit(cases, cut),
        "flow": fit(cases, len(features)),
    }


def predict(prior, x, models):
    out = {"initialized": prior}
    for model, weights in models.items():
        score = x[:, : len(weights)] @ weights
        assert np.isfinite(score).all()
        out[model] = score
    return out


def evaluate(wave, catalog, features, models):
    records, top = [], []
    for ref, rows, prior, x, y, columns, _ in stream(wave, catalog, False):
        assert columns == features
        predictions = predict(prior, x, models)
        result = {
            k: ref[k]
            for k in (
                "issue",
                "repo",
                "clean",
                "primary",
                "unique",
                "outside",
                "pool",
                "mapped",
                "distance",
                "stored",
                "supplied",
                "hard",
            )
        }
        for name, scores in predictions.items():
            ranks = worst(scores)
            result[name] = place(scores, y)
            for i in np.flatnonzero(ranks <= 10):
                top.append(
                    dict(
                        issue=ref["issue"],
                        model=name,
                        id=rows[i][1],
                        method=rows[i][2],
                        rank=ranks[i],
                        score=scores[i],
                        target=int(y[i]),
                        initialized=prior[i],
                        role=rows[i][15],
                        steps=rows[i][17],
                        store=rows[i][22],
                        supply=rows[i][23],
                        **dict(zip(columns, x[i].tolist(), strict=True)),
                    )
                )
        records.append(result)
    return records, top


def groups(records):
    yield "intake", records
    yield "clean", [r for r in records if r["clean"] == "1"]
    primary = [r for r in records if r["primary"] == "1"]
    yield "primary", primary
    for name in ("unique", "outside"):
        yield name, [r for r in primary if r[name] == "1"]
    for repo in sorted({r["repo"] for r in records}):
        yield repo, [r for r in primary if r["repo"] == repo]


def summary(records):
    for group, rows in groups(records):
        for model in (
            "initialized",
            "distance",
            "stored",
            "supplied",
            "hard",
            "context",
            "flow",
        ):
            ranks = [int(r[model]) for r in rows]
            hits = [0 < p <= 10 for p in ranks]
            base = [0 < int(r["initialized"]) <= 10 for r in rows]
            yield dict(
                group=group,
                model=model,
                n=len(rows),
                need=(4 * len(rows) + 4) // 5,
                top1=ranks.count(1),
                top3=sum(0 < p <= 3 for p in ranks),
                top10=sum(hits),
                absent=ranks.count(0),
                gains=sum(a and not b for a, b in zip(hits, base, strict=True)),
                losses=sum(b and not a for a, b in zip(hits, base, strict=True)),
                mrr30=sum(1 / p for p in ranks if 0 < p <= 30) / len(rows)
                if rows
                else "",
            )


def save(path, records, sep=","):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=records[0], delimiter=sep, lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(records)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("test", choices=WAVES[3:])
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    waves = WAVES[: WAVES.index(args.test)]
    catalogs = {key: catalog(key) for key in (*waves, args.test)}
    separate(catalogs.values())
    features, models = train(waves, catalogs)
    weights = [
        dict(model=name, feature=key, weight=value)
        for name, beta in models.items()
        for key, value in zip(features[: len(beta)], beta, strict=True)
    ]
    records, top = evaluate(args.test, catalogs[args.test], features, models)
    path = args.destination
    path.mkdir(parents=True, exist_ok=True)
    save(path / "coefficients.csv", weights)
    save(path / "cases.csv", records)
    save(path / "top.tsv", top, "\t")
    save(path / "groups.csv", list(summary(records)))


if __name__ == "__main__":
    with threadpool_limits(1):
        main()
