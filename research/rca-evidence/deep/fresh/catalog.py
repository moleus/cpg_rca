"""Use original Apache matching policy with JIRA project names distinct from repo names."""

import csv
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "apache"))
from concurrent.futures import ProcessPoolExecutor

import build
import verify
from trees import tree

P = Path
projects = json.loads(P("projects.json").read_text())


def read(file):
    with open(file) as f:
        return list(csv.DictReader(f))


def initialize(root):
    if not P("heads.json").exists():
        heads = {
            repo: subprocess.check_output(
                ["git", "-C", str(root / repo), "rev-parse", "HEAD"], text=True
            ).strip()
            for repo in projects.values()
        }
        P("heads.json").write_text(json.dumps(heads, indent=2) + "\n")
    build.HEADS = verify.HEADS = json.loads(P("heads.json").read_text())
    build.PROJECTS = projects
    build.KEY = re.compile(r"(?<![A-Z0-9])(" + "|".join(projects) + r")-(\d+)\b", re.I)


def exclusion(root):
    keys = set()
    shas = set()
    for name, archive, digest, targets, records in [
        (
            "atlas",
            "rca-graph-atlas-lab.zip",
            "13728b5290bdd76de32c32e5f2436ae20690e94d1a00b1a0aef474a8165a773f",
            "targets.json",
            "catalog.json",
        ),
        (
            "order",
            "rca-log-order-lab.zip",
            "c7e9d0bfc12a93a4631ba8f98a8503d41a59fcef83f1f12310eeb27b31db7944",
            "gold.json",
            "records.json",
        ),
    ]:
        file = root / (name + ".zip")
        if not file.exists():
            subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "--retry",
                    "3",
                    "https://raw.githubusercontent.com/moleus/cpg_rca/65e46880829154ed9044b107c185eb6f576d28a5/research/graph-atlas/"
                    + archive,
                    "-o",
                    str(file),
                ],
                check=True,
            )
        assert hashlib.sha256(file.read_bytes()).hexdigest() == digest
        with zipfile.ZipFile(file) as z:
            gold = json.loads(z.read(targets))
            src = json.loads(z.read(records))
            keys.update(gold)
            shas.update(x["fix"] for x in gold.values())
            shas.update(x["base"] for x in src.values())
    for r in read("../../apache/cases.csv"):
        if int(r["log_lines"]):
            keys.add(r["issue"])
            shas.update((r["parent"], r["fix"]))
    return keys, shas


def select(root):
    keys, shas = exclusion(root)
    cases = []
    sample = []
    removed = []
    issues = {r["issue"]: r for r in read("issues.csv")}
    targets = defaultdict(list)
    for r in read("targets.csv"):
        targets[r["issue"]].append(r["path"])
    for link in read("links.csv"):
        k = link["issue"]
        x = issues[k]
        if link["strict"] != "1" or not int(x["log_lines"]):
            continue
        row = dict(
            key=k, repo=link["repo"], parent=link["parent"], split="fresh", prior=0
        )
        if k in keys or link["fix"] in shas or link["parent"] in shas:
            removed.append(row)
            continue
        sample.append(row)
        cases.append(
            {
                **x,
                "repository": link["repo"],
                "fix": link["fix"],
                "parent": link["parent"],
                "paths": json.dumps(targets[k]),
                "java_files": len(targets[k]),
            }
        )
    build.write("cases.csv", cases)
    build.write("sample.csv", sample)
    if removed:
        build.write("removed.csv", removed)
    print(
        "sample",
        Counter(x["repo"] for x in sample),
        "removed",
        Counter(x["repo"] for x in removed),
        flush=True,
    )
    (root / "trees").mkdir(exist_ok=True)
    with ProcessPoolExecutor(2) as pool:
        list(
            pool.map(tree, sorted(set((root, x["repo"], x["parent"]) for x in sample)))
        )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    initialize(root)
    if "--build" in sys.argv:
        build.build(root)
    verify.verify(root)
    select(root)
