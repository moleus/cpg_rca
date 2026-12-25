"""Stage five: find the cause among the methods that stay after pruning. Defects4J, every project is judged by a model that has not seen it.

python last.py table OUT RECORDS FIXTURES.zip ...      features of every bug
python last.py rank TABLES OUT POOL VARIANT            place of the cause for one set of features
python last.py report RANKS                            the comparison

POOL, the methods to choose from: all, logs10, logs30 (what stays when 10 or 30 % of the methods write a log line), ran (every call recorded).
VARIANT, letters: t text of the failure, s form of the method and the stack, g distances in the graph, n share of normal runs that execute the method."""

import csv
import gzip
import json
import math
import os
import sys
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale")]

POOLS = {"all": None, "logs10": 10, "logs30": 30, "ran": 100}
VARIANTS = ("ts", "tsg", "tsn", "tsgn", "g", "gn")
FAR = 40.0


def message_words(record):
    from javafacts import token, words
    return {token(w) for m in record["messages"] for w in words(m) if len(w) > 1}


def table(x, record):
    from javafacts import (F_ABSTRACT, F_CTOR, F_NULLRET, F_PUBLIC, F_STATIC, M_CALLS, M_END, M_FLAGS, M_LOGS, M_NAME, M_PARAMS, M_READS, M_START, M_THROWS,
                           M_TOKENS, M_WRITES, token, words)
    snap, graph = x.snap, x.graph
    ms = sorted(x.good)
    at = {m: i for i, m in enumerate(ms)}
    n = len(ms)
    # text
    said = message_words(record)
    seen_lines = {token(w) for m, line, *_ in x.starts[:3] for i, c in graph.facts(m).calls.items() if not line or c.line == line for w in words(c.name) if len(w) > 1}
    common = Counter(t for m in ms for t in set(snap.m(m)[M_TOKENS]))
    idf = lambda t: math.log(1 + n / (1 + common[t]))
    whole = lambda said: sum(idf(t) for t in said) or 1.0
    text = []
    for m in ms:
        own = set(snap.m(m)[M_TOKENS])
        name = {token(w) for w in words(snap.m(m)[M_NAME])}
        home = {token(w) for w in words(snap.type_facts(snap.m_type[m])[0])}
        text.append([f(part, said) for said in (said, seen_lines) for part in (own, name, home) for f in (
            lambda a, b: sum(idf(t) for t in a & b) / whole(b), lambda a, b: sum(idf(t) for t in a & b) / math.sqrt(1 + len(a)))])
    # form and stack
    frames = {}
    for k, (m, *_ ) in enumerate(x.starts):
        frames.setdefault(m, k)
    near = {snap.m_type[m] for m in x.seen}
    files = {snap.m_file[m] for m in x.seen}
    form = []
    for m in ms:
        f = snap.m(m)
        form.append([f[M_END] - f[M_START] + 1, len(f[M_PARAMS]), len(f[M_CALLS]), len(f[M_READS]), len(f[M_WRITES]), len(f[M_THROWS]), len(f[M_LOGS]),
                     *[bool(f[M_FLAGS] & b) for b in (F_CTOR, F_STATIC, F_PUBLIC, F_NULLRET)], frames.get(m, 99), snap.m_type[m] in near, snap.m_file[m] in files])
    # graph
    def distances(only):
        cost = graph.slice(x.starts, x.known, barred=x.barred, only=only)
        silent = graph.silent()
        a = np.full((n, 5), FAR)
        for m, c in cost.items():
            if m in at:
                a[at[m], 0] = c
        for m, c in silent.items():
            if m in at:
                a[at[m], 1] = c
        for (kind, m, *_), c in graph.best.items():
            if kind in "RX" and m in at:                       # by its result, by its exception
                a[at[m], 2 if kind == "R" else 3] = min(a[at[m], 2 if kind == "R" else 3], c)
        order = np.sort(a[:, :2].min(1))
        a[:, 4] = np.searchsorted(order, a[:, :2].min(1)) / n * 100
        return a
    import bench
    keep, graphs = {}, {}
    for pool, share in POOLS.items():
        kept = set(ms) if share is None else bench.pruned(x, share) if share < 100 else x.ran & x.good
        keep[pool] = np.array([m in kept for m in ms])
        graphs[pool] = distances(None if share is None else kept | x.seen | x.tests | x.parts)
    # normal runs
    by = defaultdict(list)
    for i, m in enumerate(record["methods"]):
        by[m["file"], m["name"]].append((m["start"], m["end"], i))
    tests, failing = max(1, record["tests_run"]), record["failing_covered"]
    usual = np.zeros((n, 2))
    for m in ms:
        f = snap.m(m)
        same = [(abs(a - f[M_START]), i) for a, b, i in by.get((snap.path(m), f[M_NAME]), ()) if a - 3 <= f[M_START] <= b]
        if same:
            i = str(min(same)[1])
            usual[at[m]] = max(0, record["counts"].get(i, [0, 0])[1] - failing.get(i, 0)) / tests
    usual[:, 1] = np.log2(1 + 1000 * usual[:, 0])
    y = np.array([m in x.truth for m in ms])
    return dict(t=np.array(text, np.float32), s=np.array(form, np.float32), n=usual.astype(np.float32), y=y, hard=x.b["hard"],
                **{"g_" + k: v.astype(np.float32) for k, v in graphs.items()}, **{"in_" + k: v for k, v in keep.items()})


def tables(out, records, zips):
    import bench
    sys.setrecursionlimit(20000)
    store = bench.Store(zips, 10 ** 9)
    store.fresh()
    files = {f.name.split(".")[0]: f for f in sorted(Path(records).rglob("*.json.gz"))}
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)

    def work(name):
        np.savez_compressed(out / f"{name}.npz", **table(bench.opened(store, name), json.load(gzip.open(files[name], "rt"))))
        print(name, flush=True)
        return [name]
    names = sorted(n for n in store.bugs if n in files)
    done = bench.split(names, int(os.environ.get("BENCH_JOBS", os.cpu_count())), work)
    print(len(done), "of", len(store.bugs))
    if len(done) < 0.97 * len(store.bugs):
        sys.exit("too many bugs without a table")


def features(z, pool, variant):
    return np.hstack([z["g_" + pool] if c == "g" else z[c] for c in variant])


def rank(folder, out, pool, variant):
    import lightgbm as lgb
    bugs = []
    for f in sorted(Path(folder).rglob("*.npz")):
        z = np.load(f)
        inside = np.flatnonzero(z["in_" + pool])
        X, y = features(z, pool, variant)[inside], z["y"][inside].astype(int)
        rng = np.random.default_rng(zlib.crc32(f.stem.encode()))
        g = z["g_" + pool][inside][:, :2].min(1)
        fit = set(np.flatnonzero(y)) | set(np.argsort(g, kind="stable")[:100]) | set(rng.permutation(len(y))[:200]) if y.any() else set()
        bugs.append((f.stem, X, y, sorted(int(i) for i in fit), int(z["hard"])))
    params = dict(objective="lambdarank", learning_rate=0.05, num_leaves=31, min_data_in_leaf=50, feature_fraction=0.6, bagging_fraction=0.8, bagging_freq=1,
                  lambda_l2=5.0, lambdarank_truncation_level=20, label_gain=[0, 1], verbose=-1, deterministic=True, force_row_wise=True)
    places = {}
    project = lambda name: name.rsplit("-", 1)[0]
    for held in sorted({project(b[0]) for b in bugs}):
        train = [b for b in bugs if project(b[0]) != held and b[3]]
        data = lambda: lgb.Dataset(np.vstack([b[1][b[3]] for b in train]), np.concatenate([b[2][b[3]] for b in train]), group=[len(b[3]) for b in train])
        models = [lgb.train(dict(params, seed=s), data(), 200) for s in (1, 2, 3)]
        for name, X, y, _, hard in bugs:
            if project(name) == held:
                if not y.any():
                    places[name] = 0
                    continue
                score = sum(m.predict(X, raw_score=True) for m in models)
                places[name] = int((score >= score[y > 0].max()).sum())
    Path(out).mkdir(parents=True, exist_ok=True)
    with open(Path(out) / f"{pool}.{variant}.csv", "w") as h:
        csv.writer(h).writerows([[b[0], b[4], len(b[2]), places[b[0]]] for b in bugs])
    r = list(places.values())
    print(pool, variant, len(r), [sum(0 < x <= q for x in r) for q in (1, 3, 5, 10)])


COMPARE = [("logs10.tsg", "logs10.ts", "H1 the graph adds to the text"), ("logs10.tsg", "all.tsg", "H2 pruning helps to find the cause"),
           ("logs10.tsgn", "logs10.tsn", "H3 the graph adds to the text and the normal runs"), ("logs30.tsgn", "all.ts", "all together against the text alone"),
           ("ran.tsgn", "ran.tsn", "the graph, when every call is recorded"), ("logs10.tsgn", "logs10.tsg", "the normal runs add to the graph"), ("all.tsg", "all.ts", "the graph without pruning")]


def report(folder):
    from math import comb
    ranks = {}
    for f in sorted(Path(folder).rglob("*.csv")):
        ranks[f.stem] = {r[0]: (int(r[1]), int(r[2]), int(r[3])) for r in csv.reader(open(f))}
    for hard in (0, 1):
        print("\n" + ("Hard bugs: the cause is neither in the stack nor in the observed line" if hard else "All bugs"))
        for k, table in ranks.items():
            rows = [r for r in table.values() if r[0] >= hard]
            print(f"{k:14s} first 1/3/5/10/30: " + "/".join(str(sum(0 < r[2] <= q for r in rows)) for q in (1, 3, 5, 10, 30)) +
                  f" of {len(rows)}, mean 1/place {np.mean([1 / r[2] if r[2] else 0 for r in rows]):.3f}, methods to choose from {int(np.median([r[1] for r in rows]))}")
        for a, b, what in COMPARE:
            if a not in ranks or b not in ranks:
                continue
            names = [n for n in ranks[a] if n in ranks[b] and ranks[a][n][0] >= hard]
            for q in (1, 5):
                hit = lambda k, n: 0 < ranks[k][n][2] <= q
                up, down = sum(hit(a, n) and not hit(b, n) for n in names), sum(hit(b, n) and not hit(a, n) for n in names)
                n = up + down
                p = min(1.0, 2 * sum(comb(n, i) for i in range(min(up, down) + 1)) / 2 ** n) if n else 1.0
                gain = defaultdict(int)
                for x in names:
                    gain[x.rsplit("-", 1)[0]] += hit(a, x) - hit(b, x)
                g = np.array([v for v in gain.values() if v])
                signs = np.array(np.meshgrid(*[[1, -1]] * len(g))).reshape(len(g), -1) if 0 < len(g) <= 17 else np.ones((1, 1))
                by = float(np.mean(np.abs(g @ signs) >= abs(g.sum()))) if len(g) else 1.0
                print(f"{what}: {a} against {b}, first {q}: +{up} -{down}, McNemar p {p:.2g}, by project p {by:.2g}")


if __name__ == "__main__":
    command, *args = sys.argv[1:]
    {"table": lambda: tables(args[0], args[1], args[2:]), "rank": lambda: rank(*args), "report": lambda: report(*args)}[command]()
