"""Exact output of the graph on 20 bugs, one small bug per project and every bug that once showed an error of the graph. A change of the code that should not
change the result must give "same".

python -m benchmarks.defects4j.reference save|check PACKS.zip ..."""

import hashlib
import json
import sys
from pathlib import Path

from src.javagraph.dependence import Dependences
from src.javagraph.pruning import Pruning
from src.javagraph.ranking import Candidates
from src.javagraph.walk import Walk

from .experiment import kept_methods, walk_inside
from .packs import Bug, Packs, in_processes

FILE = Path(__file__).with_name("REFERENCE.json")
SHARES = (10, 30)


def short(rows):
    return hashlib.sha1(json.dumps(sorted(rows)).encode()).hexdigest()[:16]


def output(packs, name):
    bug = Bug(packs, name)
    project, graph = bug.project, bug.graph
    label = lambda m: f"{project.path(m)}:{project.methods[m].start}:{project.methods[m].name}"
    candidates = Candidates(graph, bug.candidates)
    distances = lambda walk: hashlib.sha1(candidates.distances(walk).round(4).tobytes()).hexdigest()[:16]
    calls = [[label(m), i, sorted(map(label, ts))] for m, targets in enumerate(graph.targets.of_method) for i, ts in enumerate(targets) if ts]
    dependences = Dependences(graph, ignored_callers=bug.other_tests, keep_edges=True)
    walk = Walk(dependences, bug.starts)
    out = {"methods": len(project.methods), "calls": len(calls), "calls_sha": short(calls), "reached": len(walk.cost),
           "distances_sha": distances(walk)}
    pruning = Pruning(graph)
    for share in SHARES:
        kept = kept_methods(bug, pruning, share)
        out[f"kept{share}"], out[f"kept{share}_sha"] = len(kept), short(map(label, kept))
        out[f"distances{share}_sha"] = distances(walk_inside(bug, dependences, kept))
    return name, out


def main():
    command, *paths = sys.argv[1:]
    sys.setrecursionlimit(20000)
    packs, old = Packs(paths), json.loads(FILE.read_text())
    found = dict(in_processes(sorted(old), 3, lambda name: output(packs, name)))
    if command == "save":
        FILE.write_text(json.dumps(found, indent=1, sort_keys=True) + "\n")
        return
    different = [(name, key, old[name][key], value) for name, row in found.items() for key, value in row.items() if old[name][key] != value]
    print("same" if not different and len(found) == len(old) else f"DIFFERENT: {different[:10]}", len(found), "bugs")
    sys.exit(bool(different) or len(found) != len(old))


if __name__ == "__main__":
    main()
