"""Stage five: find the cause among the methods that stay after pruning. Defects4J, every project is judged by a model that has not seen it.

python last.py table OUT RECORDS FIXTURES.zip ...      features of every bug
python last.py rank TABLES OUT POOL VARIANT            place of the cause for one set of features
python last.py report RANKS                            the comparison

POOL, the methods to choose from: all; lines10, lines30 (10 or 30 % of the methods write a log line; without those whose line is absent); logs10, logs30 (what the graph leaves
with the same log lines); ran (every call recorded).
VARIANT, letters: t text of the failure, s form of the method and the stack, p methods with a log line, their classes and files, g distances in the graph from the failure,
l distances in the graph from the log lines, u names in the text of the whole method that reported the failure, c what the way to the method is like, n share of normal runs that execute the method.
BENCH_VIEW=line: of the failure only the line that reported it is known, no stack trace."""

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
FAR = 40.0
CHARS = 3.5                      # letters of Java code in one token of a language model, roughly


def around(graph, kept, present):
    """Calls between a method and the nearest log line of the run: down from a line, up from a line. Only through methods that stay."""
    import prune
    down, up = defaultdict(set), defaultdict(set)
    for m in kept:
        direct, groups = prune.callees(graph, m)
        for t in [t for t in direct if t in kept] + [("g", g) for g in groups]:
            down[m].add(t)
            up[t].add(m)
    for g in {t for ts in down.values() for t in ts if type(t) is tuple}:
        for t in graph.groups[g[1]]:
            if t in kept:
                down[g].add(t)
                up[t].add(g)
    out = []
    for links in (down, up):
        got, front, step = dict.fromkeys(present, 0), list(present), 0
        while front and step < 8:
            step, later = step + 1, []
            while front:
                for t in links.get(front.pop(), ()):
                    if t not in got:
                        got[t] = step
                        (front if type(t) is tuple else later).append(t)       # a group is not a step of its own
            front = later
        out.append(got)
    return out


def message_words(record):
    from javafacts import token, words
    return {token(w) for m in record["messages"] for w in words(m) if len(w) > 1}


def ways(graph):
    """For every method on the walk, what its nearest way from the failure is like: steps between methods, fields, returns, callers, and how many turns were possible on it."""
    children = Counter(graph.link.values())
    memo = {None: (0, 0, 0, 0, 0.0, None)}

    def kind(node):
        chain = []
        while node not in memo:
            chain.append(node)
            node = graph.link.get(node)
        for x in reversed(chain):
            steps, fields, returns, callers, turns, last = memo[graph.link.get(x)]
            m = x[1] if x[0] not in "FHGKP" else last
            memo[x] = (steps + (m != last and last is not None), fields + (x[0] == "F"), returns + (x[0] in "RX"), callers + (x[0] in "EK"),
                       turns + math.log2(max(1, children[graph.link.get(x)])) * (graph.link.get(x) is not None), m)
            node = x
        return memo[node][:5]
    best = {}
    for x, c in graph.best.items():
        if x[0] not in "FHGKP" and c < best.get(x[1], (1e9,))[0]:
            best[x[1]] = c, x
    return {m: kind(x) for m, (_, x) in best.items()}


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
    # the whole text of the method that reported the failure: what it calls and names
    import re
    here = x.starts[0][0] if x.starts else None
    shown, tokens = set(), set()
    if here is not None:
        f = snap.m(here)
        shown = set(re.findall(rb"\w+", b"\n".join(x.text(snap.m_file[here]).split(b"\n")[f[M_START] - 1:f[M_END]])))
        tokens = set(f[M_TOKENS])
    same = Counter(snap.m(m)[M_NAME] for m in ms)
    report_text = []
    for m in ms:
        name, home = snap.m(m)[M_NAME], snap.type_facts(snap.m_type[m])[0].split("$")[-1]
        called = (home if name[0] == "<" else name).encode() in shown
        own = set(snap.m(m)[M_TOKENS])
        report_text.append([called, home.encode() in shown, called and home.encode() in shown, math.log2(same[name]), sum(idf(t) for t in own & tokens) / whole(tokens),
                            sum(idf(t) for t in own & tokens) / math.sqrt(1 + len(own))])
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
        w = np.full((n, 5), FAR)
        for m, kinds in ways(graph).items():
            if m in at:
                w[at[m]] = kinds
        return a, w
    import bench
    keep, graphs, kinds, known, logs, path = {}, {}, {}, {}, {}, None
    for pool, share in POOLS.items():
        kept = set(ms) if share is None else bench.pruned(x, share) if share < 100 else x.ran & x.good
        keep[pool] = np.array([m in kept for m in ms])
        graphs[pool], kinds[pool] = distances(None if share is None else kept | x.seen | x.tests | x.parts)
        if share is None:
            path = bench.way(x, x.truth)
        elif share < 100:
            present, absent = bench.lines(x, share)
            classes, homes = {snap.m_type[m] for m in present}, {snap.m_file[m] for m in present}
            keep["lines" + pool[4:]] = np.array([m not in absent for m in ms])
            graphs["lines" + pool[4:]] = graphs["all"]
            known[pool[4:]] = np.array([[m in present, snap.m_type[m] in classes, snap.m_file[m] in homes] for m in ms])
            below, above = around(graph, kept, present)
            logs[pool[4:]] = np.array([[below.get(m, 9), above.get(m, 9)] for m in ms])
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
    code = {}
    for m in ms:
        fi = snap.m_file[m]
        if fi not in code:
            code[fi] = [len(line) + 1 for line in x.text(fi).split(b"\n")]
    size = np.array([sum(code[snap.m_file[m]][snap.m(m)[M_START] - 1:snap.m(m)[M_END]]) for m in ms], np.int32)
    here = {snap.path(s[0]) for s in x.starts[:1]}
    return dict(t=np.array(text, np.float32), u=np.array(report_text, np.float32), s=np.array(form, np.float32), n=usual.astype(np.float32), y=y, hard=x.hard, size=size,
                far=path[0] if path else 99, field=bool(path and path[1]), production=bool(x.starts) and x.starts[0][0] not in x.tests,
                other=not {snap.path(m) for m in x.truth} & here,
                **{"p_" + k: v.astype(np.float32) for k, v in known.items()}, **{"l_" + k: v.astype(np.float32) for k, v in logs.items()},
                **{"c_" + k: v.astype(np.float32) for k, v in kinds.items()},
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
    return np.hstack([z[{"g": "g_" + pool, "c": "c_" + pool, "p": "p_" + pool[-2:], "l": "l_" + pool[-2:]}.get(c, c)] for c in variant])


def rank(folder, out, pool, variant):
    import lightgbm as lgb
    bugs = []
    for f in sorted(Path(folder).rglob("*.npz")):
        z = np.load(f)
        inside = np.flatnonzero(z["in_" + pool])
        X, y = features(z, pool, variant)[inside], z["y"][inside].astype(int)
        rng = np.random.default_rng(zlib.crc32(f.stem.encode()))
        near = lambda key: set(np.argsort(key, kind="stable")[:100])                 # wrong methods that look right: by the text, with a graph also by the distance
        fit = set(np.flatnonzero(y)) | near(-z["t"][inside].sum(1)) | set(rng.permutation(len(y))[:200]) if y.any() else set()
        if fit and "g" in variant:
            fit |= near(z["g_" + pool][inside][:, :2].min(1))
        bugs.append((f.stem, X, y, sorted(int(i) for i in fit), int(z["hard"]), z["size"][inside], [int(z[k]) for k in ("far", "field", "production", "other")], inside))
    params = dict(objective="lambdarank", learning_rate=0.05, num_leaves=31, min_data_in_leaf=50, feature_fraction=0.6, bagging_fraction=0.8, bagging_freq=1,
                  lambda_l2=5.0, lambdarank_truncation_level=20, label_gain=[0, 1], verbose=-1, deterministic=True, force_row_wise=True)
    places, read, tops, keep = {}, {}, {}, int(os.environ.get("LAST_TOP", 0))         # LAST_TOP: how many first methods of every list to write down
    project = lambda name: name.rsplit("-", 1)[0]
    for held in sorted({project(b[0]) for b in bugs}):
        train = [b for b in bugs if project(b[0]) != held and b[3]]
        data = lambda: lgb.Dataset(np.vstack([b[1][b[3]] for b in train]), np.concatenate([b[2][b[3]] for b in train]), group=[len(b[3]) for b in train])
        models = [lgb.train(dict(params, seed=s), data(), 200) for s in (1, 2, 3)]
        for name, X, y, _, hard, size, _, inside in bugs:
            if project(name) == held:
                score = sum(m.predict(X, raw_score=True) for m in models)
                tops[name] = [int(i) for i in inside[np.argsort(-score, kind="stable")[:keep]]]
                if not y.any():
                    places[name] = read[name] = 0
                    continue
                before = score >= score[y > 0].max()
                places[name], read[name] = int(before.sum()), int(size[before].sum())
    Path(out).mkdir(parents=True, exist_ok=True)
    with open(Path(out) / f"{pool}.{variant}.csv", "w") as h:
        csv.writer(h).writerows([[b[0], b[4], len(b[2]), places[b[0]], read[b[0]], *b[6]] for b in bugs])
    if keep:
        (Path(out) / f"{pool}.{variant}.tops.json").write_text(json.dumps(tops))
    r = list(places.values())
    print(pool, variant, len(r), [sum(0 < x <= q for x in r) for q in (1, 3, 5, 10)])


COMPARE = [("all.tsg", "all.ts", "only the failing line is known: the graph adds to the text"), ("all.tsug", "all.tsu", "R1 the same, the text of the whole failing method is known"),
           ("logs10.tspgl", "lines10.tsp", "the same log lines in 10 % of the methods, with and without the graph"),
           ("logs10.tsupgl", "lines10.tsup", "R2 the same, the text of the whole failing method is known"),
           ("logs30.tsupgl", "lines30.tsup", "R2 with log lines in 30 % of the methods"),
           ("logs10.tsupglc", "logs10.tsupgl", "what the way is like"), ("logs30.tsupglc", "logs30.tsupgl", "what the way is like, 30 %"),
           ("logs10.tsupgln", "logs10.tsupgl", "normal runs"), ("logs10.tsupgln", "lines10.tsupn", "graph with normal runs against the same without the graph"),
           ("all.tsu", "all.ts", "the text of the whole failing method")]
CUTS, BUDGETS = (1, 3, 5, 10, 20, 50, 100), (2000, 8000, 32000)
PARTS = [("the cause is not in the method that reported the failure", lambda r: r["hard"]),
         ("the same, the cause is three or more steps away", lambda r: r["hard"] and r["far"] >= 3),
         ("the same, the failing line is in the code of the project, not in the test", lambda r: r["hard"] and r["production"]),
         ("the same, the way goes through a field that another method wrote", lambda r: r["hard"] and r["field"]), ("all bugs", lambda r: True)]


def compare(ranks, a, b, names, hit):
    """Exact McNemar test and sign flips by project."""
    from math import comb
    up, down = (sum(hit(ranks[p][n]) and not hit(ranks[q][n]) for n in names) for p, q in ((a, b), (b, a)))
    n = up + down
    p = min(1.0, 2 * sum(comb(n, i) for i in range(min(up, down) + 1)) / 2 ** n) if n else 1.0
    gain = defaultdict(int)
    for x in names:
        gain[x.rsplit("-", 1)[0]] += hit(ranks[a][x]) - hit(ranks[b][x])
    g = np.array([v for v in gain.values() if v])
    signs = np.array(np.meshgrid(*[[1, -1]] * len(g))).reshape(len(g), -1) if 0 < len(g) <= 17 else np.ones((1, 1))
    by = float(np.mean(np.abs(g @ signs) >= abs(g.sum()))) if len(g) else 1.0
    return f"+{up} -{down}, McNemar p {p:.2g}, by project p {by:.2g}"


def report(folder):
    ranks = {}
    for f in sorted(Path(folder).rglob("*.csv")):
        ranks[f.stem] = {r[0]: dict(zip(("hard", "n", "place", "read", "far", "field", "production", "other"), map(int, r[1:]))) for r in csv.reader(open(f))}
    curves = {}
    for title, part in PARTS:
        print("\n" + title)
        for k, table in ranks.items():
            rows = [r for r in table.values() if part(r)]
            if not rows:
                continue
            found = [sum(0 < r["place"] <= q for r in rows) for q in CUTS]
            cheap = [sum(0 < r["read"] <= q * CHARS for r in rows) for q in BUDGETS]
            curves[f"{title}|{k}"] = [len(rows), found, cheap]
            print(f"{k:14s} of {len(rows)} found among the first {'/'.join(map(str, CUTS))}: {'/'.join(map(str, found))}; within {'/'.join(map(str, BUDGETS))} tokens of code: "
                  f"{'/'.join(map(str, cheap))}; methods to choose from {int(np.median([r['n'] for r in rows]))}")
        for a, b, what in COMPARE:
            if a in ranks and b in ranks:
                names = [n for n in ranks[a] if n in ranks[b] and part(ranks[a][n])]
                print(f"{what}: {a} against {b}\n      first 5: {compare(ranks, a, b, names, lambda r: 0 < r['place'] <= 5)}\n"
                      f"      first 1: {compare(ranks, a, b, names, lambda r: r['place'] == 1)}\n      8000 tokens: {compare(ranks, a, b, names, lambda r: 0 < r['read'] <= 8000 * CHARS)}")
    Path("curves.json").write_text(json.dumps(curves))


if __name__ == "__main__":
    command, *args = sys.argv[1:]
    {"table": lambda: tables(args[0], args[1], args[2:]), "rank": lambda: rank(*args), "report": lambda: report(*args)}[command]()
