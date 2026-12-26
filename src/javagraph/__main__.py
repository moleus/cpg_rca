"""Lists the methods that most probably caused a failure in a log.

python -m src.javagraph --repo SOURCES --log FILE [--at TEXT] [--entry Class.method] [--top 20] [--json OUT]
"""

import argparse
import gc
import json
import sys
from pathlib import Path

from .dependence import Dependences
from .explain import Explainer
from .graph import Graph
from .logs import LogIndex, find_failure, observe, read_records
from .pruning import Pruning
from .ranking import Candidates, load_models, scores
from .reading import read_project
from .walk import Walk


def arguments():
    parser = argparse.ArgumentParser(prog="python -m src.javagraph", description=__doc__.split("\n")[0])
    parser.add_argument("--repo", required=True, type=Path, help="directory with the Java sources")
    parser.add_argument("--log", required=True, type=Path, help="log file of the run that failed")
    parser.add_argument("--at", metavar="TEXT", help="text of the line that reports the failure (default: the last error of the log)")
    parser.add_argument("--entry", metavar="CLASS.METHOD", help="method where the request or the program enters; what it cannot reach is removed "
                        "(default: every method that the project never calls)")
    parser.add_argument("--top", type=int, default=20, help="number of methods to print")
    parser.add_argument("--json", type=Path, metavar="OUT", help="also write the result as JSON")
    return parser.parse_args()


def entry_methods(pruning, entry):
    """Methods where the run can begin. Without --entry: those that the project never calls, and those that these do not reach, such as a method that only
    calls itself."""
    project, graph = pruning.project, pruning.graph
    every = range(len(project.methods))
    if entry:
        cls, _, name = entry.rpartition(".")
        names = lambda t: (project.full_names[t].replace("$", "."), project.types[t].name.replace("$", "."))
        return [m for m in every if project.methods[m].name == name and cls in names(project.method_type[m])] or sys.exit(f"no method {entry} in the sources")
    never_called = [m for m in every if not graph.callers.get(m) and not graph.groups.of_method.get(m)]
    return never_called + sorted(set(every) - pruning.may_have_run(never_called, ()))


class Analysis:
    """The failure in the log and the methods that can have caused it, the most probable first."""

    def __init__(self, repo, log, at=None, entry=None):
        self.project = project = read_project(repo)
        if not project.methods:
            sys.exit(f"no Java sources in {repo}")
        index = LogIndex(project)
        with open(log, encoding="utf8", errors="replace") as h:
            records = read_records(h)
        self.record = find_failure(records, at) or sys.exit("no such line in the log" if at else "no line with a level in the log")
        self.observed = observe(index, self.record)
        starts = self.observed.starts or sys.exit(f"no log statement of the sources fits line {self.record.number}: {self.record.text[0]}")
        self.failing = {s.method for s in starts if s.cost == 0}
        graph = Graph(project)
        pruning = Pruning(graph)
        ran, absent = index.ran_and_absent(records)
        kept = pruning.may_have_run(entry_methods(pruning, entry), absent, ran | {s.method for s in starts})
        self.written = {m for m, d in enumerate(project.methods) if not d.is_abstract and not d.is_field}
        self.kept = kept & self.written
        self.walk = Walk(Dependences(graph, self.observed.stack_callers), starts, only=kept)
        self.explainer = Explainer(self.walk)
        source = (Path(repo) / project.path(starts[0].method)).read_bytes()
        candidates = Candidates(graph, self.kept)
        features = candidates.table(self.observed.message, starts, self.failing, source, ran & self.kept, pruning, self.kept, self.walk)
        found = zip(scores(load_models(), features).tolist(), candidates.methods)
        self.ranked = sorted(((score, m) for score, m in found if m not in self.failing), key=lambda x: (-x[0], x[1]))

    def rows(self, top):
        project, forgotten, out = self.project, self.walk.forgotten(), []
        for score, m in self.ranked[:top]:
            decl = project.methods[m]
            out.append({"method": self.explainer.name(m), "file": project.path(m), "line": decl.start, "end": decl.end, "score": round(score, 3),
                        "distance": self.walk.cost.get(m), "path": self.explainer.steps(m), "forgotten": m in forgotten})
        return out


def main():
    args = arguments()
    gc.disable()                # nearly all objects live to the end, the search for unused ones only takes time
    found = Analysis(args.repo, args.log, args.at, args.entry)
    project, rows = found.project, found.rows(args.top)
    observed = [(s.method, s.line or project.methods[s.method].start) for s in found.observed.starts if s.cost == 0]
    places = [f"{found.explainer.name(m)} ({project.path(m)}:{line})" for m, line in observed]
    print(f"Failure, line {found.record.number} of the log: {found.record.text[0]}")
    print(f"Written by {', '.join(places)}")
    print(f"{len(found.written)} methods in {len(project.paths)} files, {len(found.kept)} can have run\n")
    for place, row in enumerate(rows, 1):
        print(f"{place:3d}  {row['method']}  {row['file']}:{row['line']}  score {row['score']:.2f}")
        no_way = "could have changed a field on the way, but does not" if row["forgotten"] else "no way from the failure"
        print("     " + (" <- ".join(row["path"]) or no_way))
    if args.json:
        args.json.write_text(json.dumps({"failure": {"log_line": found.record.number, "text": found.record.text[0], "written_by": places},
                                         "methods": len(found.written), "can_have_run": len(found.kept), "ranked": rows}, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
