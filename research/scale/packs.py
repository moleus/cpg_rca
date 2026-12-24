"""Collect the source text of ranked candidates, so that a language model can reorder them.

python packs.py --name kafka --tops DIR --work WORK --out OUT
Reads top-*.jsonl written by train.py --save-top. Writes one JSON line per case with code of every listed method.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

import javafacts
import project
from javafacts import M_END, M_NAME, M_PARAMS, M_START
from snapshot import Snapshot, production

HERE = Path(__file__).parent
MAX_LINES = 40


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--name", required=True)
    p.add_argument("--tops", type=Path, required=True)
    p.add_argument("--labels", type=Path, required=True, help="directory with label and feature files")
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--cases", type=Path, help="only the bugs listed in this file")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    sys.setrecursionlimit(20000)
    conf = {k: v for part in json.loads((HERE / "projects.json").read_text()).values() for k, v in part.items()}[a.name]
    parents = {}
    for f in a.labels.rglob(f"labels-{a.name}-*.jsonl"):
        for line in f.open():
            r = json.loads(line)
            parents[r["key"]] = r["parent"]
    chosen = set(a.cases.read_text().split()) if a.cases else set(parents)
    wanted = {}
    for f in a.tops.rglob("top-*.jsonl"):
        for line in f.open():
            r = json.loads(line)
            if r["case"] in parents and r["case"] in chosen:
                wanted.setdefault(r["case"], set()).update(r["top"])
    graph = {}
    for f in sorted(a.labels.rglob(f"features-{a.name}-*.parquet")):
        pf = pq.ParquetFile(f)
        cols = [c for c in pf.schema_arrow.names if c.startswith("g_")]
        for g in range(pf.num_row_groups):
            key = pf.read_row_group(g, columns=["case"]).column("case")[0].as_py()
            if key in wanted:
                t = pf.read_row_group(g, columns=["method"] + cols)
                m = t.column("method").to_numpy()
                graph[key] = {int(m[i]): {c: round(float(t.column(c)[int(i)].as_py()), 3) for c in cols} for i in np.flatnonzero(np.isin(m, list(wanted[key])))}
    repo = a.work / f"{a.name}.git"
    if not repo.exists():
        a.work.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--bare", f"https://github.com/{conf['repo']}.git", str(repo)], check=True)
    blobs, facts = project.Blobs(repo), {}
    a.out.mkdir(parents=True, exist_ok=True)
    with (a.out / f"packs-{a.name}.jsonl").open("w") as out:
        for key in sorted(wanted):
            files = []
            for line in project.git(repo, "ls-tree", "-r", parents[key]).decode("utf8", "replace").splitlines():
                meta, path = line.split("\t", 1)
                if path.endswith(".java") and meta.startswith("100") and production(path):
                    files.append((path, meta.split()[2]))
            for _, sha in files:
                if sha not in facts:
                    try:
                        facts[sha] = javafacts.parse(blobs(sha))
                    except (RecursionError, AttributeError, IndexError, TypeError):
                        facts[sha] = ("", [], [], [])
            snap = Snapshot([(path, facts[sha]) for path, sha in files])
            code = {}
            for mid in wanted[key]:
                m, fi = snap.m(mid), snap.m_file[mid]
                lines = blobs(files[fi][1]).decode("utf8", "replace").split("\n")[m[M_START] - 1:m[M_END]]
                body = lines if len(lines) <= MAX_LINES else lines[:MAX_LINES] + [f"... {len(lines) - MAX_LINES} more lines"]
                code[mid] = {"path": files[fi][0], "name": snap.binary(snap.m_type[mid]) + "." + m[M_NAME], "params": list(m[M_PARAMS]),
                             "start": m[M_START], "end": m[M_END], "graph": graph.get(key, {}).get(mid, {}), "code": "\n".join(x[:200] for x in body)}
            out.write(json.dumps({"case": key, "project": a.name, "code": code}) + "\n")


if __name__ == "__main__":
    main()
