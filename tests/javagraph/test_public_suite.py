"""The public test suite of Reif et al. for Java call graphs (github.com/opalj/JCG): small programs with the expected calls in annotations.

JCG=directory of the suite python -m pytest tests/javagraph/test_public_suite.py

As in the matcher of the authors, a call counts only when the entry of the program can reach the method that makes it. Expected calls of methods of the Java
library are not judged, because the graph has no text of them."""

import os
import re
from collections import Counter
from pathlib import Path

import pytest

from src.javagraph.graph import Graph
from src.javagraph.project import Project
from src.javagraph.pruning import Pruning
from src.javagraph.reading import parse

SUITE = os.environ.get("JCG")
EXPECTED = {"expected": 111, "found": 104, "prohibited": 13, "taken": 4, "programs": 101, "passed": 91}


def programs(suite):
    """(name, class with the entry or None, {path: text}) of every program; the suite keeps them in Markdown files."""
    for file in sorted((Path(suite) / "jcg_testcases/src/main/resources/java").glob("*.md")):
        for part in re.split(r"^## ", file.read_text(), flags=re.M)[1:]:
            entry = re.search(r"\(MAIN: ([\w.$]+)\)", part)
            codes = re.findall(r"```java\n(.*?)```", part, flags=re.S)
            paths = [re.match(r"\s*//\s*(\S+\.java)", code) for code in codes]
            sources = {path.group(1): code for path, code in zip(paths, codes) if path}
            if sources:
                yield f"{file.stem}.{part.split(chr(10), 1)[0].strip()}", entry and entry.group(1), sources


def annotations(text):
    """(line, is a direct call, name, targets, prohibited targets) of every @DirectCall and @IndirectCall."""
    for m in re.finditer(r"@(Direct|Indirect)Call\s*\(", text):
        depth, i, in_string = 1, m.end(), False
        while depth:
            in_string ^= text[i] == '"'
            depth += 0 if in_string else {"(": 1, ")": -1}.get(text[i], 0)
            i += 1
        body = text[m.end():i - 1]
        names = lambda key: re.findall(r'"([^"]+)"', (re.search(rf"\b{key}\s*=\s*(\{{.*?\}}|\"[^\"]*\")", body, flags=re.S) or [None, ""])[1])
        yield text.count("\n", 0, m.start()) + 1, m.group(1) == "Direct", names("name")[0], names("resolvedTargets"), names("prohibitedTargets")


def reached_from(m, callees):
    seen, front = set(), [m]
    while front:
        new = callees(front.pop()) - seen
        seen |= new
        front += new
    return seen


def judge(entry, sources, total):
    project = Project([(path, *parse(code.encode())) for path, code in sorted(sources.items())])
    graph = Graph(project)
    pruning = Pruning(graph)

    def callees(m):
        direct, bundles = pruning.callees(m)
        return direct.union(*[graph.groups.methods[g] for b in bundles for g in graph.groups.of_bundle[b]])
    owner = lambda m: project.full_names[project.method_type[m]].replace(".", "/").replace("$", "/")
    roots = [m for m, d in enumerate(project.methods) if (project.full_names[project.method_type[m]] == entry and d.name == "main" if entry else d.is_public)]
    ran, classes = pruning.may_have_run(roots, ()), {name.replace(".", "/").replace("$", "/") for name in project.full_names}
    judged = mistakes = 0
    for path, code in sources.items():
        here = [m for m in range(len(project.methods)) if project.path(m) == path]
        for line, is_direct, name, targets, prohibited in annotations(code):
            inside = [m for m in here if project.methods[m].start <= line <= project.methods[m].end]
            start = lambda m: project.methods[m].start
            caller = max(inside, key=start) if inside else min((m for m in here if start(m) >= line), key=start)
            calls = set() if caller not in ran else callees(caller) if is_direct else reached_from(caller, callees)
            has = {(owner(m), project.methods[m].name) for m in calls}
            clean = lambda target: target.strip("L;").replace("$", "/")
            wanted = [clean(t) in {c for c, n in has if n == name} for t in targets if clean(t) in classes]
            wrong = [(clean(t), name) in has for t in prohibited]
            total.update(expected=len(wanted), found=sum(wanted), prohibited=len(wrong), taken=sum(wrong))
            judged += len(wanted)
            mistakes += len(wanted) - sum(wanted) + sum(wrong)
    total.update(programs=judged > 0, passed=judged > 0 and not mistakes)


@pytest.mark.skipif(not SUITE, reason="JCG does not name the directory of the suite")
def test_expected_calls():
    total = Counter()
    for _, entry, sources in programs(SUITE):
        judge(entry, sources, total)
    assert dict(total) == EXPECTED
