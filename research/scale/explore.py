"""Export the neighbourhood of the observed methods, so that a language model can walk the code graph offline.

python explore.py --name kafka --cases CASES.txt --labels DIR --tops DIR --work WORK --out OUT
One JSON line per case: observed methods with the failing line, nodes {id: name, code, ...}, links {id: {relation: [ids]}}.
"""

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import features
import javafacts
import llm_input
import observe
import project
from javafacts import M_END, M_NAME, M_PARAMS, M_START
from snapshot import Snapshot, production

HERE = Path(__file__).parent
CAP = {"calls": 45, "called by": 15, "reads a field written by": 15, "overridden by": 8}


def links_of(snap, case, mid):
    """Neighbours of one method by relation, in source order for calls."""
    out = {"calls": [], "called by": [], "reads a field written by": [], "overridden by": []}
    for call, ts in snap.calls_of(mid):
        out["calls"] += [t for t in ts[:4] if t != mid]
    out["called by"] = [int(x) for x in case.up.indices[case.up.indptr[mid]:case.up.indptr[mid + 1]]]
    out["reads a field written by"] = [int(x) for x in case.data.indices[case.data.indptr[mid]:case.data.indptr[mid + 1]]]
    out["overridden by"] = snap.overrides(mid)
    return {k: [x for x in dict.fromkeys(v) if case.body[x]][:CAP[k]] for k, v in out.items() if v}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--name", required=True)
    p.add_argument("--cases", type=Path, required=True)
    p.add_argument("--labels", type=Path, required=True)
    p.add_argument("--tops", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--nodes", type=int, default=1200)
    a = p.parse_args()
    sys.setrecursionlimit(20000)
    conf = {k: v for part in json.loads((HERE / "projects.json").read_text()).values() for k, v in part.items()}[a.name]
    wanted = set(a.cases.read_text().split())
    rows = {}
    for f in a.labels.rglob(f"labels-{a.name}-*.jsonl"):
        for line in f.open():
            r = json.loads(line)
            if r["key"] in wanted:
                rows[r["key"]] = r["parent"]
    tops = defaultdict(dict)
    for f in a.tops.rglob("top-*.jsonl"):
        for line in f.open():
            r = json.loads(line)
            if r["case"] in rows:
                tops[r["case"]][r["variant"]] = r["top"]
    a.out.mkdir(parents=True, exist_ok=True)
    out = (a.out / f"explore-{a.name}.jsonl").open("w")
    if not rows:
        return
    text = llm_input.descriptions(sorted(rows))
    repo = a.work / f"{a.name}.git"
    if not repo.exists():
        a.work.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--bare", f"https://github.com/{conf['repo']}.git", str(repo)], check=True)
    blobs, facts, cache = project.Blobs(repo), {}, features.FileCache()
    for key in sorted(rows):
        o = observe.parse(text.get(key, ""))
        files, others = [], defaultdict(list)
        for line in project.git(repo, "ls-tree", "-r", rows[key]).decode("utf8", "replace").splitlines():
            meta, path = line.split("\t", 1)
            if path.endswith(".java") and meta.startswith("100"):
                if production(path):
                    files.append((path, meta.split()[2]))
                else:
                    others[path.rsplit("/", 1)[-1]].append((path, meta.split()[2]))

        def load(shas):
            for sha in shas:
                if sha not in facts:
                    try:
                        facts[sha] = javafacts.parse(blobs(sha))
                    except (RecursionError, AttributeError, IndexError, TypeError):
                        facts[sha] = ("", [], [], [])
        tests = project.test_sources(o, others)
        load(tests.values())
        for path, sha in list(tests.items()):
            tests.update(project.parents_of(facts[sha], path, others))
        files += sorted(tests.items())
        load(s for _, s in files)
        snap = Snapshot([(path, facts[sha]) for path, sha in files])
        snap.build()
        case = features.Case(snap, [s for _, s in files], cache, o, "", blobs)
        frames, emitters = case.frames(), case.emitters()
        case.matrices()
        seen = {}
        for _, _, k, mid, at, _ in frames:
            seen.setdefault(mid, at)
        for mid, v in sorted(emitters.items(), key=lambda x: (-x[1][1], -x[1][0])):
            seen.setdefault(mid, v[3])
        seen = dict(list(seen.items())[:12])
        links, queue = {}, [(m, 0) for m in seen]
        nodes = set(seen) | {m for v in tops[key].values() for m in v}
        while queue and len(nodes) < a.nodes:
            mid, depth = queue.pop(0)
            if mid in links:
                continue
            links[mid] = links_of(snap, case, mid)
            for v in links[mid].values():
                nodes.update(v)
                if depth < 2:
                    queue += [(x, depth + 1) for x in v]
        lines = {}
        info = {}
        for mid in nodes:
            m, fi = snap.m(mid), snap.m_file[mid]
            if fi not in lines:
                lines[fi] = blobs(files[fi][1]).decode("utf8", "replace").split("\n")
            body = lines[fi][m[M_START] - 1:m[M_END]]
            if len(body) > 45 and mid in seen and seen[mid]:
                c = max(0, seen[mid] - m[M_START] - 30)
                body = body[:4] + ([f"... {c - 4} lines"] if c > 4 else []) + body[max(4, c):c + 40]
            code = "\n".join(x[:180] for x in body[:45])
            info[mid] = {"name": snap.binary(snap.m_type[mid]) + "." + m[M_NAME], "params": list(m[M_PARAMS]), "path": files[fi][0], "start": m[M_START],
                         "size": m[M_END] - m[M_START] + 1, "test": bool(case.test[mid]), "code": code[:2200]}
        out.write(json.dumps({"case": key, "project": a.name, "seen": {str(k): v for k, v in seen.items()}, "nodes": info,
                              "links": {m: v for m, v in links.items()}, "tops": tops[key]}) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
