"""How close is every candidate to the first answers of the language model, by code graph and, as a control, by file, class and text.

python feedback.py --name kafka --data DIR --models DIR --work WORK --out OUT
Reads the stored answers of the arms flat and turn, scores the candidates with the frozen rankers, writes one parquet table per project.
Prefixes: a_ picks of the model that read the list without the graph, b_ picks of the model that read the two lists in turn.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

import features
import javafacts
import project
import train
from snapshot import Snapshot, production

HERE = Path(__file__).parent
KEEP, NONE = 300, 99.0


def answers():
    out = {}
    for part, folder in enumerate(("", "part2", "part3", "fresh", "dev"), 1):
        for arm in ("flat", "turn"):
            f = HERE / "llm" / folder / f"{arm}.jsonl"
            for x in map(json.loads, f.open()) if f.exists() else ():
                out.setdefault(x["case"], {"part": part, "turn": []})[arm] = x["order"]
    return {k: v for k, v in out.items() if "flat" in v}


def observed_methods(data, name):
    out = {}
    for f in sorted(data.rglob(f"features-{name}-*.parquet")):
        try:
            pf = pq.ParquetFile(f)
        except pa.ArrowInvalid:
            continue
        for g in range(pf.num_row_groups):
            t = pf.read_row_group(g, columns=["case", "method", "observed"])
            out[t.column("case")[0].as_py()] = t.column("method").to_numpy()[t.column("observed").to_numpy()]
    return out


def best_pick(ids, picks, key):
    """Rank of the best pick that shares the key with a candidate."""
    first = {}
    for i, m in enumerate(picks, 1):
        first.setdefault(key[m], i)
    return np.array([first.get(k, NONE) for k in key[ids]], np.float32)


def near(case, ids, picks, wide):
    """Columns of one arm. n_: no graph, k_: code graph."""
    out = {"llm": np.array([dict(zip(picks, range(1, 99))).get(int(m), NONE) for m in ids], np.float32)}
    if not picks:
        blank = lambda x: np.full(len(ids), x, np.float32)
        return out | {k: blank(NONE) for k in ("n_class", "n_file", "n_pack")} | {k: blank(0) for k in ("n_words1", "n_words3", "n_names3")} | \
            {k: blank(features.FAR) for k in ("k_d1", "k_d3", "k_d10", "k_down3", "k_up3", "k_down10", "k_up10")} | \
            {k: blank(0) for k in ("k_wrote3", "k_read3", "k_wrote10", "k_read10")} | {k: blank(-20) for k in ("k_walk", "k_walkdata")}
    out |= {"n_class": best_pick(ids, picks, np.array(case.s.m_type)), "n_file": best_pick(ids, picks, case.file), "n_pack": best_pick(ids, picks, case.pack)}
    rows, docs = case.rows, case.docs
    words = lambda ms, f: {int(t): 1.0 for m in ms for t in docs[f][case.at[f][m]:case.at[f][m + 1]]}
    out |= {"n_words1": case.bm25(words(picks[:1], 0), 0)[0][ids], "n_words3": case.bm25(words(picks[:3], 0), 0)[0][ids], "n_names3": case.bm25(words(picks[:3], 1), 1)[0][ids]}
    d = lambda g, k, depth: case.distance(g, picks[:k], depth)[ids]
    out |= {"k_d1": d(case.both, 1, 4), "k_d3": d(case.both, 3, 3), "k_d10": d(case.both, 10, 2)}
    for k in (3, 10):
        out |= {f"k_down{k}": d(case.down, k, 2), f"k_up{k}": d(case.up, k, 2)}
        seed = np.zeros(case.n, np.float32)
        for i, m in enumerate(picks[:k], 1):
            seed[m] = 1.0 / i
        out |= {f"k_wrote{k}": (case.data.T @ seed)[ids], f"k_read{k}": (case.data @ seed)[ids]}
    seeds = {m: 1.0 / i for i, m in enumerate(picks, 1)}
    small = lambda p: np.log(np.maximum(p[ids], 2e-9))
    out |= {"k_walk": small(case.walk(case.both, seeds)), "k_walkdata": small(case.walk(wide, seeds))}
    return {k: v.astype(np.float32) for k, v in out.items()}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--name", required=True)
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--models", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--without", action="store_true", help="use the rankers trained without this repository")
    a = p.parse_args()
    sys.setrecursionlimit(20000)
    conf = {k: v for part in json.loads((HERE / "projects.json").read_text()).values() for k, v in part.items()}[a.name]
    said = answers()
    truth = {k: r for k, r in train.labels(a.data, {a.name}).items() if k in said}
    models = {v: [lgb.Booster(model_file=str(f)) for f in sorted(a.models.rglob(f"model-{a.name if a.without else 'sealed'}-{v}-*.txt"))] for v in ("flat", "full")}
    a.out.mkdir(parents=True, exist_ok=True)
    if not truth:
        return
    watched = observed_methods(a.data, a.name)
    repo = a.work / f"{a.name}.git"
    if not repo.exists():
        a.work.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--bare", f"https://github.com/{conf['repo']}.git", str(repo)], check=True)
    blobs, facts, cache, tables = project.Blobs(repo), {}, features.FileCache(), []
    for number, (_, key, c, y) in enumerate(train.load(a.data, {a.name}, truth, beyond=True)):
        if a.limit and number >= a.limit:
            break
        available = [x for x in c if x[:2] in ("f_", "g_", "t_", "c_", "m_", "e_")]
        score = {}
        for v, ms in models.items():
            cols, shuffle = train.columns(v, available)
            x = train.design(c, cols, shuffle, 0)
            score[v] = sum(m.predict(x) for m in ms) / len(ms)
        files = []
        for line in project.git(repo, "ls-tree", "-r", truth[key]["parent"]).decode("utf8", "replace").splitlines():
            meta, path = line.split("\t", 1)
            if path.endswith(".java") and meta.startswith("100") and production(path):
                files.append((path, meta.split()[2]))
        for _, sha in files:
            if sha not in facts:
                try:
                    facts[sha] = javafacts.parse(blobs(sha))
                except (RecursionError, AttributeError, IndexError, TypeError):
                    facts[sha] = ("", [], [], [])
        if number % 20 == 0:
            cache.keep({s for _, s in files})
        snap = Snapshot([(path, facts[sha]) for path, sha in files])
        snap.build()
        case = features.Case(snap, [s for _, s in files], cache, None, "", blobs)
        case.matrices()
        case.index_text()
        case.at = [np.concatenate([[0], np.cumsum(n)]) for n in case.lens]
        folder = {}
        case.pack = np.array([folder.setdefault(path.rsplit("/", 1)[0], len(folder)) for path, _ in files], np.int32)[case.file]
        wide = (case.both + case.data + case.data.T).tocsr()
        method = c["method"].astype(np.int64)
        keep = np.zeros(case.n, bool)
        for s in score.values():
            keep[method[np.argsort(-s)[:KEEP]]] = True
        picks = {arm: [int(m) for m in said[key][arm] if m < case.n] for arm in ("flat", "turn")}
        seen = np.zeros(case.n, bool)
        seen[method] = True
        for ms in picks.values():
            keep[ms] = True
            around = (case.distance(case.both, ms[:3], 1) <= 1) | (np.isin(case.file, case.file[ms[:3]]) if ms else False)
            keep |= around & case.body & seen
        # methods that the first stage never listed, next to the first three answers
        fresh = np.zeros(case.n, bool)
        observed = np.zeros(case.n, bool)
        observed[watched[key]] = True
        for ms in picks.values():
            if ms:
                fresh |= (case.distance(case.both, ms[:3], 1) <= 1) | (case.distance(wide, ms[:3], 1) <= 1) | np.isin(case.file, case.file[ms[:3]])
        fresh &= case.body & ~seen & ~observed
        ids = np.flatnonzero(keep | fresh)
        place = np.full(case.n, -1, np.int64)
        place[method] = np.arange(len(method))
        have = place[ids]
        col = lambda s: np.where(have >= 0, s[np.maximum(have, 0)], np.nan).astype(np.float32)
        order = lambda s: np.argsort(np.argsort(-s, kind="stable"), kind="stable") + 1.0
        t = {"case": pa.array([key] * len(ids)).dictionary_encode(), "part": np.full(len(ids), said[key]["part"], np.int8), "method": ids.astype(np.int32), "file": case.file[ids],
             "hit": np.isin(ids, [m["method"] for m in truth[key]["truth"]]), "s_flat": col(score["flat"]), "s_full": col(score["full"]),
             "r_flat": col(order(score["flat"])), "r_full": col(order(score["full"])),
             "distance": np.full(len(ids), min(m["distance"] for m in truth[key]["truth"]), np.float32)}
        for prefix, arm in (("a_", "flat"), ("b_", "turn")):
            t |= {prefix + k: v for k, v in near(case, ids, picks[arm], wide).items()}
        tables.append(pa.table(t))
        print(key, "rows", len(ids), "fresh", int(fresh.sum()), "hit", int(t["hit"].sum()), "of", len(truth[key]["truth"]), flush=True)
    if tables:
        pq.write_table(pa.concat_tables(tables).unify_dictionaries(), a.out / f"feedback-{a.name}.parquet", compression="zstd")


if __name__ == "__main__":
    main()
