"""The public test suite of Reif et al. for Java call graphs (github.com/opalj/JCG): 109 small programs with the expected calls in annotations. Not used to build this graph.

python jcg.py sources SUITE DIR            the programs as files, one directory each
python jcg.py check DIR [GRAPH.tsv]        this graph and, when given, the graph of Joern written by graph.sc

As in the matcher of the authors, a call counts only when the method that makes it can be reached from the entry of the program (`main`; all public methods of a library).
A test passes when every expected call to a method of the program is in the graph and no prohibited one is. Expected targets in the Java library cannot be judged: no graph has its text."""

import collections
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / "scale")]


def sources(suite, out):
    n = 0
    for md in sorted((Path(suite) / "jcg_testcases/src/main/resources/java").glob("*.md")):
        for part in re.split(r"^## ", md.read_text(), flags=re.M)[1:]:
            name = part.split("\n", 1)[0].strip()
            entry = re.search(r"\(MAIN: ([\w.$]+)\)", part)
            for code in re.findall(r"```java\n(.*?)```", part, flags=re.S):
                path = re.match(r"\s*//\s*(\S+\.java)", code)
                if path:
                    f = Path(out) / f"{md.stem}.{name}" / path.group(1)
                    f.parent.mkdir(parents=True, exist_ok=True)
                    f.write_text(code)
                    (Path(out) / f"{md.stem}.{name}" / "entry.txt").write_text(entry.group(1) if entry else "")
            n += 1
    print(n, "programs")


def expected(text):
    """(line of the annotation, direct or not, name, line of the call, targets, prohibited targets) of every annotation."""
    for m in re.finditer(r"@(Direct|Indirect)Call\s*\(", text):
        depth, i = 1, m.end()
        while depth:
            depth += {"(": 1, ")": -1}.get(text[i], 0) if text[i] in "()" and not in_string(text, m.end(), i) else 0
            i += 1
        body = text[m.end():i - 1]
        names = lambda key: re.findall(r'"([^"]+)"', (re.search(key + r"\s*=\s*(\{.*?\}|\"[^\"]*\")", body, flags=re.S) or [None, ""])[1])
        line = re.search(r"\bline\s*=\s*(\d+)", body)
        yield text.count("\n", 0, m.start()) + 1, m.group(1) == "Direct", names(r"\bname")[0], int(line.group(1)) if line else 0, names("resolvedTargets"), names("prohibitedTargets")


def in_string(text, a, b):
    return text.count('"', a, b) % 2 == 1


def check(folder, dump=None):
    import flowfacts
    import javafacts
    import prune
    from flowgraph import FlowGraph
    from javafacts import F_PUBLIC, M_END, M_FLAGS, M_NAME, M_START
    from snapshot import Snapshot
    joern = load(dump) if dump else None
    total, rows, lost, taken = collections.Counter(), *(collections.defaultdict(list) for _ in range(3))
    for d in sorted(p for p in Path(folder).iterdir() if p.is_dir()):
        files = {str(p.relative_to(d)): p.read_bytes() for p in sorted(d.rglob("*.java"))}
        snap = Snapshot([(p, javafacts.parse(s)) for p, s in files.items()])
        snap.build(False)
        graph = FlowGraph(snap, [flowfacts.parse(s) for s in files.values()])

        def mine(u):
            direct, groups = prune.callees(graph, u)
            return direct | {t for g in groups for t in graph.groups[g]} | set(graph.implicit.get(u, ()))
        entry = (d / "entry.txt").read_text()
        roots = [m for m in range(snap.n) if (snap.binary(snap.m_type[m]) == entry and snap.m(m)[M_NAME] == "main" if entry else snap.m(m)[M_FLAGS] & F_PUBLIC)]
        assert roots, d.name
        views = {"this graph": mine}
        if joern:
            views["joern"] = joern(d.name, snap)
        for who, calls in views.items():
            good, judged = True, 0
            runs = prune.possible(graph, roots, ()) if who == "this graph" else set(roots) | set().union(*(closure(calls, r) for r in roots))
            for path, s in files.items():
                here = [m for m in range(snap.n) if snap.path(m) == path]
                for at, direct, name, line, targets, prohibited in expected(s.decode()):
                    inside = [m for m in here if snap.m(m)[M_START] <= at <= snap.m(m)[M_END]]
                    u = max(inside, key=lambda m: snap.m(m)[M_START]) if inside else min((m for m in here if snap.m(m)[M_START] >= at), key=lambda m: snap.m(m)[M_START])
                    reached = set() if u not in runs else set(calls(u)) if direct else closure(calls, u)
                    has = {(snap.binary(snap.m_type[v]).replace("$", "/").replace(".", "/"), snap.m(v)[M_NAME]) for v in reached}
                    known = {snap.binary(t).replace("$", "/").replace(".", "/") for t in range(len(snap.types))}
                    for t in targets:
                        cls = t.strip("L;").replace("$", "/")
                        if cls in known:
                            judged += 1
                            total[who, "expected"] += 1
                            total[who, "found"] += (cls, name) in has
                            if (cls, name) not in has:
                                good = False
                                lost[who].append(f"{d.name}: {name} of {t}")
                    for t in prohibited:
                        cls = t.strip("L;").replace("$", "/")
                        total[who, "prohibited"] += 1
                        if (cls, name) in has:
                            good = False
                            total[who, "taken"] += 1
                            taken[who].append(f"{d.name}: {name} of {t}")
            if judged:
                rows[d.name.split(".")[0], who].append(good)
    for who in ("this graph", "joern"):
        if (who, "expected") in total:
            n = [x for (g, w), xs in rows.items() if w == who for x in xs]
            print(f"{who}: expected calls found {total[who, 'found']} of {total[who, 'expected']}, prohibited calls taken {total[who, 'taken']} of {total[who, 'prohibited']}, programs passed {sum(n)} of {len(n)}")
            print("   by group:", ", ".join(f"{g} {sum(xs)}/{len(xs)}" for (g, w), xs in rows.items() if w == who))
            print("   lost:", "; ".join(lost[who]))
            print("   taken:", "; ".join(taken[who]))


def closure(calls, u):
    seen, front = set(), [u]
    while front:
        for v in calls(front.pop()):
            if v not in seen:
                seen.add(v)
                front.append(v)
    return seen


def load(dump):
    from javafacts import M_END, M_NAME, M_START
    methods, edges = collections.defaultdict(dict), collections.defaultdict(lambda: collections.defaultdict(set))
    for line in open(dump):
        r = line.rstrip("\n").split("\t")
        if r[0] == "M":
            methods[r[1]][r[2]] = (r[3], r[4].split(f"/{r[1]}/")[-1], int(r[5]), int(r[6]))
        else:
            edges[r[1]][r[2]].add(r[3])

    def view(name, snap):
        pair = {}
        for i, (method, path, a, b) in methods[name].items():
            here = [m for m in range(snap.n) if snap.path(m) == path and snap.m(m)[M_START] - 3 <= a <= snap.m(m)[M_END]]
            same = [m for m in here if snap.m(m)[M_NAME] == method]
            if same or here and "lambda" in method:
                pair[i] = min(same, key=lambda m: abs(snap.m(m)[M_START] - a)) if same else max(here, key=lambda m: snap.m(m)[M_START])
        back = collections.defaultdict(set)
        for i, m in pair.items():
            back[m].add(i)

        def calls(u):
            out, seen, front = set(), set(back[u]), list(back[u])
            while front:                                             # through methods without a text of their own
                for t in edges[name].get(front.pop(), ()):
                    if t in pair:
                        out.add(pair[t])
                    elif t not in seen:
                        seen.add(t)
                        front.append(t)
            return out
        return calls
    return view


if __name__ == "__main__":
    sources(*sys.argv[2:4]) if sys.argv[1] == "sources" else check(*sys.argv[2:4])
