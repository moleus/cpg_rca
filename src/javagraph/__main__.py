"""Lists the methods that most probably caused a failure in a log.

python -m src.javagraph --repo SOURCES --log FILE [--at TEXT] [--entry Class.method] [--top 20] [--json OUT]
"""

import argparse
import json
import sys
from pathlib import Path

from .dependence import Dependences
from .explain import Explainer
from .graph import Graph
from .logs import LogIndex, find_failure, observe, read_records
from .pruning import Pruning
from .ranking import Candidates, load_model, scores
from .reading import read_project
from .walk import Walk


def arguments():
    parser = argparse.ArgumentParser(prog="python -m src.javagraph", description=__doc__.split("\n")[0])
    parser.add_argument("--repo", required=True, type=Path, help="directory with the Java sources")
    parser.add_argument("--log", required=True, type=Path, help="log file of the run that failed")
    parser.add_argument("--at", metavar="TEXT", help="text of the line that reports the failure (default: the last error of the log)")
    parser.add_argument("--entry", metavar="CLASS.METHOD", help="method where the logged run begins, usually Main.main; what it cannot reach is removed")
    parser.add_argument("--top", type=int, default=20, help="number of methods to print")
    parser.add_argument("--json", type=Path, metavar="OUT", help="also write the result as JSON")
    return parser.parse_args()


def entry_methods(graph, pruning, entry):
    """Methods where the run can begin. Without --entry: those that no call in the project enters, and all that they do not reach."""
    project = graph.project
    every = range(len(project.methods))
    if entry:
        cls, _, name = entry.rpartition(".")
        found = [m for m in every if project.methods[m].name == name and (project.full_names[project.method_type[m]] == cls
                                                                          or project.types[project.method_type[m]].name.replace("$", ".") == cls)]
        return found or sys.exit(f"no method {entry} in the sources")
    uncalled = [m for m in every if not graph.callers.get(m) and not graph.groups.of_method.get(m)]
    return uncalled + sorted(set(every) - pruning.may_have_run(uncalled, ()))


class Analysis:
    """The failure in the log and the methods that can have caused it, the most probable first."""

    def __init__(self, repo, log, at=None, entry=None):
        self.project = project = read_project(repo)
        if not project.methods:
            sys.exit(f"no Java sources in {repo}")
        with open(log, encoding="utf8", errors="replace") as h:
            records = read_records(h)
        self.record = find_failure(records, at) or sys.exit("no such line in the log" if at else "no line with a level in the log")
        index = LogIndex(project)
        self.observed = observe(index, self.record)
        if not self.observed.starts:
            sys.exit(f"no log statement in the sources fits line {self.record.number}: {self.record.text[0]}")
        graph, pruning = Graph(project), None
        pruning = Pruning(graph)
        ran, absent = index.ran_and_absent(records)
        ran |= {s.method for s in self.observed.starts}
        self.failing = {s.method for s in self.observed.starts if s.cost == 0}
        kept = pruning.may_have_run(entry_methods(graph, pruning, entry), absent, ran)
        self.written = [m for m, d in enumerate(project.methods) if not d.is_abstract and not d.is_field]
        self.kept = [m for m in self.written if m in kept]
        dependences = Dependences(graph, self.observed.stack_callers)
        self.walk = Walk(dependences, self.observed.starts, only=kept)
        self._rank(graph, pruning, ran, Path(repo))
        self.explainer = Explainer(self.walk)

    def _rank(self, graph, pruning, ran, repo):
        project, starts = self.project, self.observed.starts
        candidates = Candidates(graph, self.kept)
        source = (repo / project.path(starts[0].method)).read_bytes()
        kept = set(self.kept)
        features = candidates.table(self.observed.message, starts, self.failing, source, ran & kept, pruning, kept, self.walk)
        found = zip(candidates.methods, scores(load_model(), features).tolist())
        self.ranked = sorted(((m, score) for m, score in found if m not in self.failing), key=lambda x: (-x[1], x[0]))

    def rows(self, top):
        project, out = self.project, []
        for m, score in self.ranked[:top]:
            decl = project.methods[m]
            out.append({"method": self.explainer.name(m), "file": project.path(m), "line": decl.start, "end": decl.end, "score": round(score, 3),
                        "distance": self.walk.cost.get(m), "path": self.explainer.steps(m)})
        return out


def main():
    args = arguments()
    found = Analysis(args.repo, args.log, args.at, args.entry)
    project, rows = found.project, found.rows(args.top)
    places = [f"{found.explainer.name(s.method)} ({project.path(s.method)}:{s.line or project.methods[s.method].start})" for s in found.observed.starts if s.cost == 0]
    print(f"Failure, line {found.record.number} of the log: {found.record.text[0]}")
    print(f"Written by {', '.join(places)}")
    print(f"{len(found.written)} methods in {len(project.paths)} files, {len(found.kept)} can have run\n")
    for place, row in enumerate(rows, 1):
        print(f"{place:3d}  {row['method']}  {row['file']}:{row['line']}  score {row['score']:.2f}")
        print("     " + (" <- ".join(row["path"]) or "no data path from the failure"))
    if args.json:
        args.json.write_text(json.dumps({"failure": {"log_line": found.record.number, "text": found.record.text[0], "written_by": places},
                                         "methods": len(found.written), "can_have_run": len(found.kept), "ranked": rows}, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
