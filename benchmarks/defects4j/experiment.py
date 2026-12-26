"""Does the graph help to find the cause when only one line of the failure is known? 818 bugs of Defects4J.
Every project is judged by a model that has not seen it.

python -m benchmarks.defects4j.experiment tables OUT PACKS.zip ...     features of every method of every bug
python -m benchmarks.defects4j.experiment rank TABLES OUT METHOD       place of the cause, METHOD is a key of METHODS
python -m benchmarks.defects4j.experiment report RANKS                 the comparison
python -m benchmarks.defects4j.experiment model TABLES                 train the model of the command on all bugs
"""

import csv
import json
import os
import sys
import zlib
from collections import defaultdict
from math import comb
from pathlib import Path

import numpy as np

from src.javagraph.dependence import Dependences, method_of
from src.javagraph.pruning import Pruning
from src.javagraph.ranking import TRAINED, Candidates, scores, train, training_rows
from src.javagraph.walk import Walk

from .packs import Bug, Packs, in_processes

TEXT = ("text", "form", "failing_method")
# name -> (the methods to choose from, features). 10 and 30: per cent of the methods that write a log line.
METHODS = {
    "text": ("all", TEXT),
    "text+graph": ("all", (*TEXT, "distance_all")),
    "text+logs10": ("no_absent_10", (*TEXT, "logs_10")),
    "text+logs10+graph": ("kept_10", (*TEXT, "logs_10", "distance_10", "calls_to_logs_10")),
    "text+logs30": ("no_absent_30", (*TEXT, "logs_30")),
    "text+logs30+graph": ("kept_30", (*TEXT, "logs_30", "distance_30", "calls_to_logs_30")),
}
COMPARE = [("text+graph", "text"), ("text+logs10+graph", "text+logs10"), ("text+logs30+graph", "text+logs30")]
SHARES = (10, 30)
LETTERS_PER_TOKEN = 3.5
CUTS, BUDGETS = (1, 3, 5, 10, 20, 50, 100), (2000, 8000, 32000)
FACTS = ("steps", "is_hard", "in_production", "place", "letters", "choices")
PARTS = [("the cause is not in the method that reported the failure", lambda r: r["is_hard"]),
         ("the same, the cause is three or more steps away", lambda r: r["is_hard"] and r["steps"] >= 3),
         ("the same, the failing line is in the code of the project, not in the test", lambda r: r["is_hard"] and r["in_production"]),
         ("all bugs", lambda r: True)]


# ---------- what is known ----------
def log_lines(bug, share):
    """Log lines of the failing run when `share` % of the methods write one: (methods whose line is there, methods whose line is absent).
    A hash of the name decides which methods write a line, the real run decides whether the line is there."""
    project = bug.project
    logged = {m for m in bug.candidates if not project.methods[m].is_initializer            # the record of the run has no static blocks
              and zlib.crc32(f"{project.label(m)}/{len(project.methods[m].params)}".encode()) % 100 < share}
    return logged & bug.ran, logged - bug.ran


def kept_methods(bug, pruning, share):
    """Methods that stay when these log lines are known."""
    present, absent = log_lines(bug, share)
    return pruning.may_have_run(bug.roots, absent | bug.not_run, present) & bug.candidates


def walk_inside(bug, dependences, kept):
    """The walk without the removed methods. A constructor that nobody wrote is no candidate, the tests are none either, but both stay."""
    initializers = {m for ms in bug.graph.calls.implicit.values() for m in ms}
    return Walk(dependences, bug.starts, only=kept | {bug.failing} | bug.tests | initializers)


def steps_to_cause(walk, truth):
    """Steps from method to method on the way to the cause, 99 without a way."""
    methods = [m for m in map(method_of, walk.path(truth)) if m >= 0]
    return sum(a != b for a, b in zip(methods, methods[1:])) if methods else 99


def table(bug, message):
    graph, project, candidates = bug.graph, bug.project, Candidates(bug.graph, bug.candidates)
    dependences, pruning = Dependences(graph, ignored_callers=bug.other_tests, keep_edges=True), Pruning(graph)
    methods, everywhere = candidates.methods, Walk(dependences, bug.starts)
    source_of = {f: bug.source(f) for f in {project.method_file[m] for m in [*methods, bug.failing]}}
    out = {"text": candidates.text(message, bug.starts), "form": candidates.form(bug.starts, {bug.failing}),
           "failing_method": candidates.named_in_failing_method(bug.failing, source_of[project.method_file[bug.failing]]),
           "distance_all": candidates.distances(everywhere), "in_all": np.ones(len(methods), bool)}
    for share in SHARES:
        present, absent = log_lines(bug, share)
        kept = kept_methods(bug, pruning, share)
        inside = walk_inside(bug, dependences, kept)
        out |= {f"distance_{share}": candidates.distances(inside), f"logs_{share}": candidates.near_logs(present),
                f"calls_to_logs_{share}": candidates.calls_to_logs(pruning, kept, present),
                f"in_kept_{share}": np.array([m in kept for m in methods]), f"in_no_absent_{share}": np.array([m not in absent for m in methods])}
    lines = {f: [len(line) + 1 for line in source.split(b"\n")] for f, source in source_of.items()}
    letters = [sum(lines[project.method_file[m]][project.methods[m].start - 1:project.methods[m].end]) for m in methods]
    return out | {"is_cause": np.array([m in bug.truth for m in methods]), "letters": np.array(letters, np.int32), "is_hard": bug.is_hard,
                  "steps": steps_to_cause(everywhere, bug.truth), "in_production": bug.failing not in bug.tests}


def make_tables(out, *paths):
    sys.setrecursionlimit(20000)
    packs, messages = Packs(paths), json.loads(Path(__file__).with_name("messages.json").read_text())
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)

    def work(name):
        np.savez_compressed(folder / f"{name}.npz", **table(Bug(packs, name), " ".join(messages[name])))
        print(name, flush=True)
        return name
    names = sorted(packs.zip_of_bug)
    done = in_processes(names, os.cpu_count(), work)
    print(len(done), "of", len(names))
    sys.exit(len(done) != len(names))


# ---------- the place of the cause ----------
def read_tables(folder, method):
    """[(bug, features, is_cause, rows to learn from, letters, facts)] for the methods to choose from."""
    choices, blocks = METHODS[method]
    out = []
    for file in sorted(Path(folder).rglob("*.npz")):
        z = np.load(file)
        inside = z["in_" + choices]
        features, is_cause = np.hstack([z[b] for b in blocks])[inside], z["is_cause"][inside]
        distance = next((z[b][inside] for b in blocks if b.startswith("distance")), None)
        chosen = training_rows(file.stem, is_cause, z["text"][inside], distance)
        out.append((file.stem, features, is_cause, chosen, z["letters"][inside], [int(z[k]) for k in FACTS[:3]]))
    return out


def rank(tables, out, method):
    bugs, rows = read_tables(tables, method), []
    for held in sorted({project_of(b[0]) for b in bugs}):
        models = train([(x[chosen], y[chosen]) for name, x, y, chosen, *_ in bugs if chosen and project_of(name) != held])
        for name, x, y, _, letters, facts in bugs:
            if project_of(name) == held:
                rows.append([name, *facts, *place_of_cause(scores(models, x), y, letters), len(y)])
    Path(out).mkdir(parents=True, exist_ok=True)
    with open(Path(out) / f"{method}.csv", "w", newline="") as h:
        csv.writer(h).writerows([("bug", *FACTS), *rows])
    print(method, len(rows), "bugs, cause in the first 1/3/5/10:", [sum(0 < r[4] <= q for r in rows) for q in (1, 3, 5, 10)])


def save_model(tables):
    bugs = [(x[chosen], y[chosen]) for _, x, y, chosen, *_ in read_tables(tables, "text+logs10+graph") if chosen]
    train(bugs, seeds=(1,))[0].save_model(TRAINED)


def place_of_cause(score, is_cause, letters):
    """(place, letters of code to read up to it), the worst place among equal scores, 0 when the cause is not among the methods."""
    if not is_cause.any():
        return 0, 0
    before = score >= score[is_cause].max()
    return int(before.sum()), int(letters[before].sum())


def project_of(bug):
    return bug.rsplit("-", 1)[0]


# ---------- the comparison ----------
def compare(a, b, hit):
    """Exact McNemar test over the bugs, and all changes of the sign over the projects."""
    only_a, only_b = sum(hit(a[n]) and not hit(b[n]) for n in a), sum(hit(b[n]) and not hit(a[n]) for n in a)
    n = only_a + only_b
    by_bug = min(1.0, 2 * sum(comb(n, i) for i in range(min(only_a, only_b) + 1)) / 2 ** n)
    gain = defaultdict(int)
    for name in a:
        gain[project_of(name)] += hit(a[name]) - hit(b[name])
    g = np.array([x for x in gain.values() if x] or [0])
    signs = np.array(np.meshgrid(*[[1, -1]] * len(g))).reshape(len(g), -1)
    by_project = float(np.mean(np.abs(g @ signs) >= abs(g.sum())))
    return f"+{only_a} -{only_b}, McNemar p {by_bug:.2g}, by project p {by_project:.2g}"


def read_ranks(file):
    """bug -> its row of numbers"""
    with open(file) as lines:
        return {row.pop("bug"): {k: int(v) for k, v in row.items()} for row in csv.DictReader(lines)}


def report(folder):
    ranks = {file.stem: read_ranks(file) for file in sorted(Path(folder).rglob("*.csv"))}
    for title, is_in in PARTS:
        print("\n" + title)
        part = {method: {name: r for name, r in rows.items() if is_in(r)} for method, rows in ranks.items()}
        for method in filter(part.get, METHODS):
            rows = part[method].values()
            found = "/".join(str(sum(0 < r["place"] <= q for r in rows)) for q in CUTS)
            cheap = "/".join(str(sum(0 < r["letters"] <= q * LETTERS_PER_TOKEN for r in rows)) for q in BUDGETS)
            print(f"{method:18s} of {len(rows)}: cause among the first {'/'.join(map(str, CUTS))}: {found}; "
                  f"within {'/'.join(map(str, BUDGETS))} tokens of code: {cheap}; methods to choose from {int(np.median([r['choices'] for r in rows]))}")
        for a, b in COMPARE:
            if part.get(a) and part.get(b):
                print(f"{a} against {b}")
                print("      first 5:", compare(part[a], part[b], lambda r: 0 < r["place"] <= 5))
                print("      first 1:", compare(part[a], part[b], lambda r: r["place"] == 1))
                print("      8000 tokens:", compare(part[a], part[b], lambda r: 0 < r["letters"] <= 8000 * LETTERS_PER_TOKEN))


if __name__ == "__main__":
    command, *args = sys.argv[1:]
    {"tables": make_tables, "rank": rank, "report": report, "model": save_model}[command](*args)
