"""Small programs that each show one feature of Java. A change at CAUSE changes the output at LOG, a change in a NOT method does not:
prove_cases.py proves it by execution. The walk back from LOG must reach every CAUSE and no NOT method.

To add a program copy its directory into cases/."""

import re
from pathlib import Path

import pytest

from src.javagraph.dependence import FIELD, Dependences
from src.javagraph.graph import Graph
from src.javagraph.project import Project
from src.javagraph.reading import parse
from src.javagraph.walk import Start, Walk

CASES = sorted(p for p in (Path(__file__).parent / "cases").iterdir() if p.is_dir())
MARK = re.compile(r"//\s*(LOG|CAUSE|NOT)\b")

# Code that nobody wrote has no line to reach: found only by Walk.forgotten.
FORGOTTEN = {"59_missing_update_guard": {"Election.resign"}, "73_missing_put_causes_logged_failure": {"Assignments.addRecovered"}}
# The graph does not tell apart two objects of one class, the order of writes, and the values of keys and conditions.
TAKEN_BY_MISTAKE = {
    "109_nested_class_by_static_import": {"Main$Counter.clear"},
    "29_switch_expression": {"Main.fallback"},
    "46_registry_lookup_by_key": {"Bootstrap.registerAuth"},
    "47_config_string_keys": {"UiSetup.apply"},
    "48_two_implementations_one_created": {"AvroSerializer.encode"},
    "49_two_objects_same_class": {"Main.onRequest"},
    "51_overwritten_early_assignment": {"Main.preload"},
    "68_snapshot_copy_before_mutation": {"Main.grow"},
    "76_write_after_the_log": {"Main.finish"},
    "81_two_instances_config_objects": {"Main.makeStandbyTimeout"},
}


def innermost_method(project, path, line):
    inside = [m for m, d in enumerate(project.methods) if project.path(m) == path and d.start <= line <= d.end]
    return max(inside, key=lambda m: (project.methods[m].start, -project.methods[m].end), default=None)


def read_case(folder):
    """(project, {mark: [(path, text of the line, method)]})"""
    sources = {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*.java"))}
    project = Project([(path, *parse(data)) for path, data in sources.items()])
    marks = {"LOG": [], "CAUSE": [], "NOT": []}
    for path, data in sources.items():
        for number, line in enumerate(data.decode().split("\n"), 1):
            found = MARK.search(line)
            if found:
                marks[found.group(1)].append((path, number, line, innermost_method(project, path, number)))
    return project, marks


@pytest.mark.parametrize("folder", CASES, ids=lambda p: p.name)
def test_walk_reaches_the_causes_only(folder):
    project, marks = read_case(folder)
    assert marks["LOG"], "the program has no LOG line"
    walk = Walk(Dependences(Graph(project)), [Start(m, number) for _, number, _, m in marks["LOG"]])
    fields = {node[1] for node in map(walk.dependences.nodes.__getitem__, walk.best) if node[0] == FIELD}

    def is_reached(path, line, m):
        if m is not None:
            return m in walk.cost
        return any(project.paths[project.type_file[f.owner]] == path and re.search(rf"\b{re.escape(f.name)}\b", line) for f in fields)

    lost = {project.label(m) if m is not None else line.strip() for path, _, line, m in marks["CAUSE"] if not is_reached(path, line, m)}
    taken = {project.label(m) for *_, m in marks["NOT"] if m in walk.cost}
    assert lost == FORGOTTEN.get(folder.name, set())
    assert taken == TAKEN_BY_MISTAKE.get(folder.name, set())
    assert lost <= {project.label(m) for m in walk.forgotten()}
