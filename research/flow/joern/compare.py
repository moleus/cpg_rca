"""The same two questions to Joern and to this graph: are the calls that really happened in the graph, does the walk back from the log line reach the cause.

python compare.py cases DIR                         sources of the conformance programs and their log lines
python compare.py bugs DIR COUNT FIXTURES.zip ...   sources of COUNT bugs of every Defects4J project, chosen by a hash of the name
python compare.py flows REACHED.tsv                 table for the conformance programs
python compare.py calls GRAPH.tsv FIXTURES.zip ...  table for the calls"""

import collections
import json
import re
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / "scale")]
CASES = HERE.parent / "cases"


def write_cases(out):
    rows = []
    for folder in sorted(p for p in CASES.iterdir() if p.is_dir()):
        for p in sorted(folder.rglob("*.java")):
            f = out / "src" / folder.name / p.relative_to(folder)
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(p.read_bytes())
            rows += [f"{folder.name}\t{p.relative_to(folder)}\t{i}" for i, line in enumerate(p.read_text().split("\n"), 1) if re.search(r"//\s*LOG\b(?!\w)", line)]
    (out / "marks.tsv").write_text("\n".join(rows) + "\n")


def chosen(store, count):
    by = collections.defaultdict(list)
    for n in store.bugs:
        by[n.rsplit("-", 1)[0]].append(n)
    return sorted(n for ns in by.values() for n in sorted(ns, key=lambda n: zlib.crc32(n.encode()))[:count])


def write_bugs(out, count, zips):
    import bench
    store = bench.Store(zips, 10 ** 9)
    names = [n for n in (HERE / "BUGS.txt").read_text().split() if n in store.bugs] if (HERE / "BUGS.txt").exists() else chosen(store, count)
    for n in names:
        for path, sha in store.bug(n)["files"]:
            f = out / "src" / n / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(store.source(sha))
        print(n)


def flows(reached):
    import check_cases
    rows, state = collections.defaultdict(list), {}
    for line in open(reached):
        r = line.rstrip("\n").split("\t")
        if r[0] == "R":
            rows[r[1]].append((int(r[2]), r[3], int(r[4])))
        else:
            state[r[1]] = r[0] + (" " + r[2] if len(r) > 2 else "")
    total, lost = collections.Counter(), []
    for folder in sorted(p for p in CASES.iterdir() if p.is_dir()):
        marks, ours_lost, ours_extra, _ = check_cases.check(folder)
        import javafacts
        from snapshot import Snapshot
        snap = Snapshot([(str(p.relative_to(folder)), javafacts.parse(p.read_bytes())) for p in sorted(folder.rglob("*.java"))])
        places = {}
        for step, path, line in rows[folder.name]:
            path = path.split(f"/{folder.name}/")[-1]
            for key in ((path, line), check_cases.owner(snap, path, line)):
                if key is not None:
                    places[key] = min(step, places.get(key, 99))
        found = lambda path, line, m: places.get((path, line) if m is None else m, 99)
        total["programs"] += 1
        total["broken"] += not state.get(folder.name, "").startswith("DONE")
        for kind in ("CAUSE", "NOT"):
            for mark in marks[kind]:
                step = found(*mark)
                total[kind] += 1
                total[kind, "joern data"] += step == 0
                total[kind, "joern data and conditions"] += step < 99
                if kind == "CAUSE" and step == 99:
                    lost.append(folder.name)
        total["CAUSE", "this graph"] += len(marks["CAUSE"]) - len(ours_lost)
        total["NOT", "this graph"] += len(ours_extra)
    print("programs", total["programs"], "broken", total["broken"], [k + ": " + v for k, v in state.items() if v != "DONE"][:5])
    for who in ("joern data", "joern data and conditions", "this graph"):
        print(f"{who:28s} causes found {total['CAUSE', who]} of {total['CAUSE']}, unrelated methods taken {total['NOT', who]} of {total['NOT']}")
    print("programs whose cause Joern does not reach:", " ".join(dict.fromkeys(lost)))


def calls(graph, zips):
    import bench
    from javafacts import M_CALLS, M_END, M_NAME, M_START
    sys.setrecursionlimit(20000)
    store = bench.Store(zips, 10 ** 9)
    store.fresh()
    methods, edges = collections.defaultdict(dict), collections.defaultdict(lambda: collections.defaultdict(set))
    for line in open(graph):
        r = line.rstrip("\n").split("\t")
        if r[0] == "M":
            methods[r[1]][r[2]] = (r[3], r[4].split(f"/src/{r[1]}/")[-1], int(r[5]), int(r[6]))
        else:
            edges[r[1]][r[2]].add(r[3])
    out, kinds = [], collections.Counter()
    for bug in sorted(methods):
        x = bench.opened(store, bug)
        snap, graph = x.snap, x.graph
        by_file = collections.defaultdict(list)
        for m in range(snap.n):
            by_file[snap.path(m)].append(m)
        mine = {}
        for i, (name, path, a, b) in methods[bug].items():
            here = by_file.get(path, ())
            same = [m for m in here if snap.m(m)[M_NAME] == name and snap.m(m)[M_START] - 3 <= a <= snap.m(m)[M_END]]
            if same:
                mine[i] = min(same, key=lambda m: abs(snap.m(m)[M_START] - a))
            elif "lambda" in name:
                inside = [m for m in here if snap.m(m)[M_START] <= a <= snap.m(m)[M_END]]
                if inside:
                    mine[i] = max(inside, key=lambda m: snap.m(m)[M_START])
        got = collections.defaultdict(set)
        for i, u in mine.items():
            front, seen = [i], {i}
            for _ in range(4):                                   # through methods without a text of their own, for example a default constructor
                later = []
                for j in front:
                    for t in edges[bug].get(j, ()):
                        if t in mine:
                            got[u].add(mine[t])
                        elif t not in seen:
                            seen.add(t)
                            later.append(t)
                front = later
        real = [e for e in x.real if graph.can_call(*e) or not bench.through_test(x, *e)]
        row = collections.Counter(bug=1)
        for u, v in real:
            direct = snap.m(v)[M_NAME] in {c[0] for m in [u] + graph.implicit.get(u, []) for c in snap.m(m)[M_CALLS]}
            kind = "written in the caller" if direct else "made by a library or the language"
            row[kind] += 1
            row[kind, "joern"] += v in got[u]
            row[kind, "this graph"] += graph.can_call(u, v)
            if direct and v not in got[u]:
                kinds[f"{x.label(u)} -> {x.label(v)} ({bug})"] += 1
        row["methods"], row["methods found by joern"], row["edges joern"] = snap.n, len(set(mine.values())), sum(map(len, got.values()))
        out.append((bug, row, round(x.built, 1)))
        print(bug, {str(k): v for k, v in row.items() if k != "bug"}, "built in", round(x.built, 1), "s", flush=True)
    total = sum((r for _, r, _ in out), collections.Counter())
    print("bugs", total["bug"])
    for kind in ("written in the caller", "made by a library or the language"):
        print(f"calls {kind}: {total[kind]}, in the graph of Joern {total[kind, 'joern']}, in this graph {total[kind, 'this graph']}")
    print("examples that Joern does not have:", *list(kinds)[:40], sep="\n   ")
    Path("calls.json").write_text(json.dumps([(b, {str(k): v for k, v in r.items()}, s) for b, r, s in out]))


if __name__ == "__main__":
    command, *a = sys.argv[1:]
    {"cases": lambda: write_cases(Path(a[0])), "bugs": lambda: write_bugs(Path(a[0]), int(a[1]), a[2:]), "flows": lambda: flows(a[0]), "calls": lambda: calls(a[0], a[1:])}[command]()
