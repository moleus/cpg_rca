"""Pack real bugs for quick local runs: every source file once, and per bug the list of files, the observed lines and the truth.

python fixtures.py d4j --shard 0 --shards 14 --records DIR --traces DIR --out out      (needs D4J_HOME)
python fixtures.py apache --name kafka --labels DIR --work work --out out --limit 24
"""

import argparse
import gzip
import hashlib
import json
import shutil
import sys
import tempfile
import traceback
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale")]


class Pack:
    def __init__(self, path):
        self.zip, self.have = zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=6), set()

    def blob(self, data):
        sha = hashlib.sha1(data).hexdigest()
        if sha not in self.have:
            self.have.add(sha)
            self.zip.writestr("blobs/" + sha, data)
        return sha

    def bug(self, name, record):
        self.zip.writestr(f"bugs/{name}.json", json.dumps(record))


def defects(a):
    import d4j
    records = {f.name.split(".")[0]: f for f in sorted(a.records.rglob("*.json.gz"))}
    traces = {f.name.split(".")[0]: f for f in a.traces.rglob("*.json.gz")}
    bugs = json.loads((HERE / "D4J.json").read_text())
    pack = Pack(a.out / f"d4j-{a.shard}.zip")

    def one(name):
        project, bug = name.rsplit("-", 1)
        work = Path(tempfile.mkdtemp(prefix=name)) / "w"
        try:
            d4j.tool("checkout", "-p", project, "-v", bug + "b", "-w", str(work))
            files = []
            for prefix, prop in (("", "dir.src.classes"), ("T/", "dir.src.tests")):
                root = work / d4j.tool("export", "-p", prop, "-w", str(work)).strip().split("\n")[-1]
                files += [(prefix + p.relative_to(root).as_posix(), p.read_bytes()) for p in sorted(root.rglob("*.java"))]
            rec, run = json.load(gzip.open(records[name], "rt")), json.load(gzip.open(traces[name], "rt"))["runs"][0]
            key = [(m["file"], m["start"], m["name"]) for m in rec["methods"]]
            used = sorted({int(k) for k in run["nodes"]} | set(rec["truth"]))
            place = {k: i for i, k in enumerate(used)}
            return name, files, {"hard": bugs[name], "stack": d4j.stack(project, bug), "trigger": d4j.triggers(project, bug), "methods": [key[k] for k in used],
                                 "truth": [place[t] for t in rec["truth"]], "ran": [place[int(k)] for k in run["nodes"]],
                                 "edges": [(place[u], place[v]) for u, v, _ in run["edges"] if u in place and v in place]}
        except Exception:
            print("FAILED", name)
            traceback.print_exc()
        finally:
            shutil.rmtree(work.parent, ignore_errors=True)

    names = [k for k in bugs if k in records and k in traces][a.shard::a.shards]
    with ThreadPoolExecutor(4) as pool:
        for x in pool.map(one, names):
            if x:
                name, files, rec = x
                pack.bug(name, rec | {"files": [(rel, pack.blob(data)) for rel, data in files]})
                print(name, len(files), flush=True)
    pack.zip.close()


def apache(a):
    import subprocess
    import llm_input
    import observe
    import project
    from snapshot import production
    conf = {k: v for part in json.loads((HERE.parent / "scale/projects.json").read_text()).values() for k, v in part.items()}[a.name]
    rows = {}
    for f in sorted(a.labels.rglob(f"labels-{a.name}-*.jsonl*")):
        with (gzip.open(f, "rt") if f.suffix == ".gz" else f.open()) as h:
            for r in map(json.loads, h):
                if 1 <= len(r["truth"]) <= 10 and not any(t["observed"] for t in r["truth"]) and (r["info"]["frames"] or r["info"]["emitters"]):
                    rows[r["key"]] = r
    keys = sorted(rows, key=lambda k: (rows[k]["created"], k))
    keys = [keys[int(i * len(keys) / a.limit)] for i in range(a.limit)] if len(keys) > a.limit else keys
    text = llm_input.descriptions(keys)
    a.work.mkdir(parents=True, exist_ok=True)
    repo = a.work / f"{a.name}.git"
    subprocess.run(["git", "clone", "-q", "--bare", f"https://github.com/{conf['repo']}.git", str(repo)], check=True)
    blobs, pack = project.Blobs(repo), Pack(a.out / f"apache-{a.name}.zip")
    import javafacts
    for k in keys:
        if k not in text:
            continue
        observed = observe.parse(text[k])
        files, others = [], defaultdict(list)
        for line in project.git(repo, "ls-tree", "-r", rows[k]["parent"]).decode("utf8", "replace").splitlines():
            meta, path = line.split("\t", 1)
            if path.endswith(".java") and meta.startswith("100"):
                (files if production(path) else others[path.rsplit("/", 1)[-1]]).append((path, meta.split()[2]))
        tests = project.test_sources(observed, others)
        for path, sha in list(tests.items()):
            tests.update(project.parents_of(javafacts.parse(blobs(sha)), path, others))
        files += sorted(tests.items())
        observed.pop("prose")
        pack.bug(k, {"project": a.name, "observed": observed, "truth": [(t["path"], t["start"], t["name"].split(".")[-1]) for t in rows[k]["truth"]],
                     "files": [(path, pack.blob(blobs(sha))) for path, sha in files]})
        print(k, len(files), flush=True)
    pack.zip.close()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("kind", choices=["d4j", "apache"])
    p.add_argument("--shard", type=int, default=0)
    p.add_argument("--shards", type=int, default=1)
    p.add_argument("--name")
    p.add_argument("--limit", type=int, default=24)
    for x in ("records", "traces", "labels", "work", "out"):
        p.add_argument("--" + x, type=Path)
    a = p.parse_args()
    sys.setrecursionlimit(20000)
    a.out.mkdir(parents=True, exist_ok=True)
    {"d4j": defects, "apache": apache}[a.kind](a)


if __name__ == "__main__":
    main()
