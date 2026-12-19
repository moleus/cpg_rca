"""Cross-check exported rows and actual git diffs, independently of Jira availability."""

import csv
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

from build import HEADS, prod


def verify(root):
    issues = {r["issue"]: r for r in csv.DictReader(open("issues.csv"))}
    links = list(csv.DictReader(open("links.csv")))
    counts = Counter(r["issue"] for r in links)
    assert all(int(x["links"]) == counts[k] for k, x in issues.items())
    paths = defaultdict(set)
    for x in csv.DictReader(open("targets.csv")):
        assert prod(x["path"]) and x["path"] not in paths[x["issue"]]
        paths[x["issue"]].add(x["path"])
    strict = [r for r in links if r["strict"] == "1"]
    assert len(strict) == len(paths) == len({r["issue"] for r in strict})
    for r in strict:
        assert (
            counts[r["issue"]] == 1
            and int(r["days"]) >= 0
            and int(r["java_m"]) == len(paths[r["issue"]])
        )
    for repo, sha in HEADS.items():
        cmd = ["git", "-C", str(root / repo)]
        parents = {
            line.split()[0]: line.split()[1:]
            for line in subprocess.check_output(
                cmd + ["rev-list", "--parents", sha], text=True
            ).splitlines()
        }
        for r in links:
            if r["repo"] == repo:
                assert parents[r["fix"]] == [r["parent"]]
        keys = {r["fix"]: r["issue"] for r in strict if r["repo"] == repo}
        changes = subprocess.check_output(
            cmd
            + [
                "-c",
                "core.quotepath=false",
                "diff-tree",
                "--stdin",
                "-r",
                "--no-renames",
                "--name-status",
                "--diff-filter=M",
            ],
            input="".join(k + "\n" for k in keys),
            text=True,
        )
        actual = defaultdict(set)
        for line in changes.splitlines():
            if line in keys:
                key = keys[line]
            elif line.startswith("M\t") and prod(line[2:]):
                actual[key].add(line[2:])
        assert all(actual[k] == paths[k] for k in keys.values())
        print(repo, len(keys), sum(map(len, actual.values())), flush=True)
    print(
        "Verified",
        len(strict),
        "unique issue-fix pairs,",
        sum(int(issues[r["issue"]]["log_lines"]) > 0 for r in strict),
        "with log-like lines",
    )


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
