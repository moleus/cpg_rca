"""Check (a): in the buggy commit the lines start..end hold the named method, and the fix commit changes lines inside it.

Independent of the parser that made the labels: comments and literals are removed and braces are counted. Needs the network and git.

python check_lines.py [--sample 40] [--seed 1] --work DIR --out check-lines.json
"""

import argparse
import json
import random
import re
import subprocess
from pathlib import Path

import dataset

NOISE = re.compile(r'//[^\n]*|/\*.*?\*/|"""(?:\\.|[^\\])*?"""|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.DOTALL)


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, stdout=subprocess.PIPE).stdout.decode("utf-8", "replace")


def holds(source, t):
    """'' when the lines of t are exactly one declaration of the named method, else the reason."""
    code = NOISE.sub(lambda m: "\n" * m.group(0).count("\n") + (" " if m.group(0)[0] == "/" else '""'), source)
    lines = code.split("\n")
    if not 1 <= t["start"] <= t["end"] <= len(lines):
        return "lines are outside the file"
    region = "\n".join(lines[t["start"] - 1:t["end"]])
    name = t["class"].split("$")[-1] if t["method"] == "<init>" else t["method"]
    found = re.search(r"\bstatic\s*\{" if t["method"] == "<clinit>" else r"(?<![\w$.])%s\s*(?=[({])" % re.escape(name), region)
    if not found:
        return "the name is not declared there"
    head = region[:found.start()]
    while re.search(r"\([^()]*\)", head):
        head = re.sub(r"\([^()]*\)", "", head)
    if re.search(r"[;{}]", head):
        return "another statement stands between the first line and the name"
    depth = parens = 0
    for i in range(found.start(), len(region)):
        c = region[i]
        parens += (c == "(") - (c == ")")
        if parens:
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if not depth:
                return "" if not region[i + 1:].strip(" ;\n\t\r") and "\n" not in region[i + 1:] else "the body ends before the last line"
        elif c == ";" and not depth:
            return "the declaration has no body"
    return "the body does not end by the last line"


def changed(diff, t):
    old = None
    for line in diff.split("\n"):
        if line.startswith("diff --git"):
            old = None
        elif line.startswith("--- "):
            old = line[6:].split("\t")[0] if line.startswith("--- a/") else None
        elif old == t["path"] and line.startswith("@@ "):
            m = re.match(r"@@ -(\d+)(?:,(\d+))? ", line)
            first, count = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
            if count == 0 and t["start"] <= first < t["end"] or count and first <= t["end"] and first + count - 1 >= t["start"]:
                return True
    return False


def check(bug, work):
    repo = work / bug["project"]
    if not repo.exists():
        repo.mkdir(parents=True)
        git(repo, "init", "-q", "--bare")
        git(repo, "remote", "add", "origin", bug["repo"])
    git(repo, "fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", bug["buggy_commit"], bug["fix_commit"])
    diff = git(repo, "diff", "-U0", "-M", "--no-color", "--no-ext-diff", bug["buggy_commit"], bug["fix_commit"])
    out = []
    for t in bug["root_cause"]:
        why = holds(git(repo, "show", bug["buggy_commit"] + ":" + t["path"]), t)
        if not changed(diff, t):
            why = (why + "; " if why else "") + "the fix changes nothing inside"
        out.append({"method": t["id"], "lines": [t["start"], t["end"]], "problem": why})
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sample", type=int, default=40)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    bugs = dataset.load()
    rng = random.Random(a.seed)
    projects = sorted({b["project"] for b in bugs.values()})
    chosen = [rng.choice(sorted(k for k, b in bugs.items() if b["project"] == x)) for x in rng.sample(projects, a.sample)]
    report = {"seed": a.seed, "random": {}, "starter": {}}
    for part, keys in (("random", chosen), ("starter", [k for k, b in bugs.items() if b["starter"]])):
        for k in keys:
            try:
                report[part][k] = check(bugs[k], a.work)
            except Exception as e:  # noqa: BLE001
                report[part][k] = [{"method": "-", "problem": "%s: %s" % (type(e).__name__, e)}]
            print(part, k, [x["problem"] for x in report[part][k] if x["problem"]] or "ok", flush=True)
    for part in ("random", "starter"):
        rows = [x for v in report[part].values() for x in v]
        report[part + "_summary"] = {"bugs": len(report[part]), "bugs_ok": sum(not any(x["problem"] for x in v) for v in report[part].values()),
                                     "methods": len(rows), "methods_ok": sum(not x["problem"] for x in rows)}
        print(part, report[part + "_summary"])
    a.out.write_text(json.dumps(report, indent=1) + "\n")


if __name__ == "__main__":
    main()
