"""Learn when full-project connectivity is specific enough to change a method ranking."""

import csv
import gzip
import hashlib
import itertools
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits

from .ninth import dest, write_csv
from .report import by_key

sys.path.insert(0, str(Path("whole").resolve()))
from rescue import PINS
from source import prod, work

published = Path("whole/results")
historical = by_key("through-eight")
prior_keys = by_key("project-new")
actions = re.compile(
    r"^(get|set|is|has|put|read|load|write|save|init|create|start|stop|open|close|parse|convert|check|validate|encode|decode|handle|process|run|execute|build)(?:[A-Z_0-9]|$)"
)
groups = (
    {"get", "is", "has"},
    {"set", "put", "write", "save"},
    {"read", "load", "parse", "decode", "encode", "convert"},
    {"init", "start", "open", "create", "build"},
    {"check", "validate"},
    {"close", "stop"},
    {"run", "execute", "process", "handle"},
)


def worst(v):
    return len(v) - np.searchsorted(np.sort(v), v, side="left")


def lookup(folder, key, build):
    folders = [
        folder,
        work / "historical-methods",
        work / ("repaired" if key in PINS else "main"),
    ]
    for parent in folders:
        path = parent / (key + ".all.tsv.gz")
        if path.exists():
            if build.get("sha256"):
                assert hashlib.sha256(path.read_bytes()).hexdigest() == build["sha256"]
            return path
    raise FileNotFoundError(key)


def matrix(path, build, base):
    names, values, ids = [], [], set()
    digest = None
    with gzip.open(path, "rb") as f:
        for line in f:
            if line.startswith(b"R\t"):
                _, idx, name, *row = line.rstrip(b"\n").split(b"\t")
                assert int(idx) == len(names) + 1 and len(row) == 23
                key = name.decode()
                ids.add(key)
                names.append(key)
                values.append(list(map(int, row[:7] + row[7::2])))
            elif line.startswith(b"D\t"):
                digest = line.strip().split(b"\t")[1].decode()
    assert digest == build["digest"] and len(names) == int(build["methods"])
    for key in sorted(base.keys() - ids):
        names.append(key)
        values.append([0] * 7 + [-1] * 8)
    a = np.array(values, dtype=np.int32)
    b = np.array([base.get(k, 0) for k in names], dtype=np.float64)
    rank = worst(b)
    columns = [b, np.log1p(rank), b / max(1e-10, b.max()), [k in base for k in names]]
    files, rows = {}, []
    for k in names:
        filename, label = k.rsplit(":", 1)
        span, method = label.split(" ", 1)
        lo, hi = map(int, span.split("-"))
        name = actions.match(method)
        verb = name.group(1) if name else ""
        rows.append(
            (
                files.setdefault(filename, len(files)),
                prod(filename),
                hi - lo + 1,
                filename.rsplit("/", 1)[-1][:-5] == method,
                len(method),
                *(verb in group for group in groups),
            )
        )
    info = np.array(rows, dtype=np.int32)
    file = info[:, 0]
    count = np.bincount(file)
    maxima = np.zeros(len(files))
    np.maximum.at(maxima, file, b)
    columns += [
        *info[:, 1:].T,
        count[file],
        maxima[file],
        maxima[file] - b,
        np.bincount(file, weights=b)[file],
        np.bincount(file, weights=(rank <= 20))[file],
        *a[:, :7].T,
    ]
    plain = len(columns)
    # Exact-line roots were only archived in the eighth wave.
    d = a[:, [7, 8, 9, 10, 12, 13, 14]]
    reached = d > 0
    columns.extend([reached.sum(axis=1), reached[:, :4].sum(axis=1)])
    for distance in d.T:
        exists = distance > 0
        local = np.bincount(file, weights=exists)[file]
        closeness = np.where(exists, 1 / (distance + 3), 0)
        q = worst(closeness)
        columns += [
            distance,
            q,
            q / len(names),
            local,
            local / count[file],
            np.full(len(names), exists.mean()),
            closeness / np.sqrt(q),
        ]
    x = np.column_stack(columns).astype(np.float32)
    assert np.isfinite(x).all()
    return names, b, x, plain


def targets(names, gold):
    counts = Counter(names)
    return np.array([k in gold and counts[k] == 1 for k in names], dtype=bool)


def historical_inputs(label):
    prefix = published / label
    with Path(str(prefix) + "-build.csv").open() as f:
        built = {r["issue"]: r for r in csv.DictReader(f) if r["scope"] == "all"}
    cases = {
        k
        for k, r in historical.items()
        if (r["dataset"] == "eighth") == (label == "new")
    }
    assert built.keys() == cases
    truth = {k: set() for k in cases}
    with gzip.open(str(prefix) + "-targets.tsv.gz", "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            truth[r["issue"]].add(r["method"])
    seen = set()
    with gzip.open(str(prefix) + "-features.tsv.gz", "rt") as f:
        assert next(f).startswith("issue\tscope\tmethod\tinitialized\t")
        rows = (line.split("\t", 4) for line in f)
        for k, grouped in itertools.groupby(rows, key=lambda a: a[0]):
            assert k not in seen and k in cases and truth[k]
            seen.add(k)
            prior = {}
            for _, scope, name, score, _ in grouped:
                if scope == "all":
                    assert name not in prior
                    prior[name] = float(score)
            assert prior and built[k]["repo"] == historical[k]["repo"]
            path = lookup(Path(str(prefix) + "-methods"), k, built[k])
            yield k, built[k]["repo"], path, built[k], prior, truth[k]
    assert seen == cases


def training(label):
    out = []
    for i, (k, repo, path, build, base, gold) in enumerate(historical_inputs(label)):
        names, b, x, cut = matrix(path, build, base)
        y = targets(names, gold)
        if not y.any():
            print("no represented training target", k, flush=True)
            continue
        rng = np.random.default_rng(
            int(hashlib.sha256(k.encode()).hexdigest()[:16], 16)
        )
        head = (worst(b) <= 100) & ~y
        background = np.flatnonzero(~(head | y))
        idx = rng.choice(background, min(300, len(background)), replace=False)
        weight = np.zeros(len(y))
        weight[y] = 1 / y.sum()
        weight[head] = 5 / max(1, head.sum())
        weight[idx] = 2 / max(1, len(idx))
        mask = weight > 0
        out.append((repo, x[mask], y[mask], weight[mask], cut))
        if i % 25 == 0:
            print("training data", label, i, k, flush=True)
    return out


def train(data):
    x, y, w = [np.concatenate([r[j] for r in data]) for j in (1, 2, 3)]
    (cut,) = {r[4] for r in data}
    return [
        HistGradientBoostingClassifier(
            max_iter=70,
            max_leaf_nodes=6,
            learning_rate=0.075,
            min_samples_leaf=40,
            l2_regularization=2,
            random_state=1701,
            early_stopping=False,
        ).fit(x[:, :end], y, sample_weight=w)
        for end in (cut, x.shape[1])
    ]


def predict(models, x, cut, base):
    shape = models[0].decision_function(x[:, :cut])
    learned = models[1].decision_function(x)
    prior = 1 / (10 + worst(base))
    return dict(
        initialized=base,
        shape=shape,
        graph=learned,
        shape_fusion=prior + 1 / (10 + worst(shape)),
        fusion=prior + 1 / (10 + worst(learned)),
    )


def ninth_inputs(meta):
    from .ninth_score import read_inputs

    folder = dest / "graphs-prior"
    for r in meta:
        k = r["issue"]
        path = folder / (k + ".all.tsv.gz")
        info = folder / (k + ".all.json")
        with info.open() as f:
            build = json.load(f)
        assert build["issue"] == k and build["repo"] == r["repo"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == build["sha256"]
        prior, truth = read_inputs(k, r)
        yield k, r["repo"], path, build, prior, truth


def results(models, data, allowed, reference):
    output = []
    for k, repo, path, build, base, gold in data:
        assert repo not in allowed
        names, b, x, cut = matrix(path, build, base)
        v = predict(models, x, cut, b)
        y = targets(names, gold)
        ranks = {
            m: int(np.sum(a >= a[y].max())) if y.any() else 0 for m, a in v.items()
        }
        assert len(b) == int(reference[k]["pool"]) and ranks["initialized"] == int(
            reference[k]["initialized"]
        ), k
        assert int(y.sum()) == int(reference[k]["mapped"])
        output.append(
            dict(issue=k, repo=repo, pool=len(b), mapped=int(y.sum()), **ranks)
        )
    assert {r["issue"] for r in output} == reference.keys()
    return output


def main():
    phase = sys.argv[2]
    assert phase in ("development", "ninth")
    train_rows = training("past")
    reference = prior_keys
    data = historical_inputs("new")
    if phase == "ninth":
        train_rows.extend(training("new"))
        with (dest / "eligibility.csv").open() as f:
            meta = list(csv.DictReader(f))
        with (dest / "prior-audit.csv").open() as f:
            reference = {r["issue"]: r for r in csv.DictReader(f)}
        assert len(reference) == len(meta) == 215 and all(
            int(r["built"]) for r in reference.values()
        )
        data = ninth_inputs(meta)
    fitted = train(train_rows)
    rows = results(fitted, data, {r[0] for r in train_rows}, reference)
    dest.mkdir(parents=True, exist_ok=True)
    write_csv(dest / (phase + "-calibration.csv"), rows)
    print(phase, len(rows), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    with threadpool_limits(limits=1):
        main()
