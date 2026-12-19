"""Reconstruct the public Apache Jira to Git links without shipping report text."""

import csv
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from fetch import HOLDOUT, PROJECTS

HEADS = {
    "hive": "f96e3ce3bb035db2f8ff07d18362773bcdc79c7f",
    "hadoop": "9fe1b1d8bace8d146ef0bc6b3e8f2d60e63d8719",
    "flink": "60ea82f5d6f547dc00b7b4b1d197b67237615b8a",
    "zookeeper": "5fcecd59ad5135777b5256fbceb2f40f8d921703",
}
if HOLDOUT.exists():
    HEADS = json.loads(HOLDOUT.read_text())
KEY = re.compile(r"(?<![A-Z0-9])(" + "|".join(PROJECTS) + r")-(\d+)\b", re.I)
TEST = re.compile(
    r"/(?:test[s]?|itest[s]?|test[^/]*-sources|examples?|benchmarks?|src/test[^/]*|test-classes|testutils|testkit|generated[^/]*)/|/(?:Test[A-Z]|ITCase)|(?:Tests?|ITCase|TestCase)\.java$"
)
LEVEL = re.compile(r"\b(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\b")
CLOCK = re.compile(r"\b\d{1,2}:\d\d:\d\d\b")
FRAME = re.compile(r"\bat [\w.$]+\([^()]*\.java:\d+\)")


def prod(path):
    return (
        path.endswith(".java")
        and not TEST.search("/" + path)
        and not path.endswith(("/package-info.java", "/module-info.java"))
    )


def lines(text):
    for line in text.splitlines():
        level = LEVEL.search(line[:180])
        if (
            level
            and (
                CLOCK.search(line[:180])
                or (
                    not line[: level.start()].strip(" []\t")
                    and line[level.end() :].lstrip().startswith((":", "-", "]"))
                )
            )
            and not FRAME.search(line)
        ):
            yield line[:2000]


def reports(root):
    for project in PROJECTS:
        files = sorted((root / "jira" / project).glob("*.json"))
        if not files:
            raise FileNotFoundError(project)
        seen = set()
        for file in files:
            for issue in json.loads(file.read_bytes())["issues"]:
                key = issue["key"]
                if key in seen:
                    raise ValueError(f"Jira pagination moved: {key}")
                seen.add(key)
                yield key, issue["fields"]


def digest(fields):
    return hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()


def history(root, repo):
    clone = root / repo
    sha = HEADS[repo]
    if not clone.exists():
        subprocess.run(
            [
                "git",
                "clone",
                "--no-checkout",
                "--single-branch",
                f"https://github.com/apache/{repo}.git",
                str(clone),
            ],
            check=True,
        )
    file = root / f"{sha}.log"
    if not file.exists():
        with file.with_suffix(".partial").open("wb") as out:
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(clone),
                    "-c",
                    "core.quotepath=false",
                    "log",
                    "--no-merges",
                    "--name-status",
                    "--no-renames",
                    "--format=!%H %P %ct %s",
                    sha,
                ],
                stdout=out,
                check=True,
            )
        file.with_suffix(".partial").rename(file)
    current = None
    for line in file.open(errors="replace"):
        if line.startswith("!"):
            if current:
                yield current
            current = None
            commit, parent, time, title = (
                line[1:].strip().split(" ", 3)
                if line.strip().count(" ") >= 3
                else ("", "", "", "")
            )
            if len(parent) != 40 or re.search(r"\brevert(?:ed|s|ing)?\b", title, re.I):
                continue
            keys = {
                f"{p.upper()}-{n}"
                for p, n in KEY.findall(title)
                if PROJECTS[p.upper()] == repo
            }
            if len(keys) == 1:
                current = dict(
                    key=keys.pop(),
                    repo=repo,
                    fix=commit,
                    parent=parent,
                    time=int(time),
                    modified=[],
                    changed=0,
                )
        elif current and "\t" in line:
            status, path = line.rstrip("\n").split("\t", 1)
            current["changed"] += 1
            if status == "M" and prod(path):
                current["modified"].append(path)
    if current:
        yield current


def write(file, rows):
    with open(file, "w") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build(root):
    links = defaultdict(list)
    for repo in HEADS:
        for record in history(root, repo):
            links[record["key"]].append(record)
    inventory = []
    pairs = []
    files = []
    counts = defaultdict(Counter)
    for key, fields in reports(root):
        project = key.split("-")[0]
        text = fields["description"] or ""
        nlines = sum(1 for _ in lines(text))
        created = datetime.fromisoformat(fields["created"])
        found = links[key]
        item = dict(
            issue=key,
            created=fields["created"][:10],
            resolved=(fields["resolutiondate"] or "")[:10],
            fields_sha256=digest(fields),
            log_lines=nlines,
            frames=len(FRAME.findall(text)),
            links=len(found),
        )
        inventory.append(item)
        counts[project]["reports"] += 1
        if found:
            counts[project]["linked"] += 1
        for match in found:
            paths = match["modified"]
            lag = (match["time"] - int(created.timestamp())) // 86400
            strict = int(len(found) == 1 and lag >= 0 and bool(paths))
            pairs.append(
                dict(
                    issue=key,
                    repo=match["repo"],
                    fix=match["fix"],
                    parent=match["parent"],
                    days=lag,
                    changed=match["changed"],
                    java_m=len(paths),
                    strict=strict,
                )
            )
            if strict:
                counts[project]["strict"] += 1
                counts[project]["logs"] += int(nlines > 0)
                for path in paths:
                    files.append(dict(issue=key, path=path))
    write("issues.csv", inventory)
    write("links.csv", pairs)
    write("targets.csv", files)
    for p, c in counts.items():
        print(p, dict(c))
    print("Total", dict(sum(counts.values(), Counter())))


if __name__ == "__main__":
    build(Path(sys.argv[1]))
