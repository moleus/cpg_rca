"""Compare the data dependences of real runs with the graph. The rules are in README.md.

python check.py OUT.json PACK.zip ...        packs of run.py; FLOW_DIR=... takes the graph code from another directory, BUGS=A-1,B-2 only these, JOBS=processes
python check.py cases PROGRAMS_DIR OUT.json  records of cases.py
"""

import collections
import json
import os
import re
import resource
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLOW = Path(os.environ.get("FLOW_DIR", HERE.parent)).resolve()
sys.path[:0] = [str(FLOW), str(FLOW.parent / "scale")]

import flowfacts
import javafacts
import flowgraph
from flowgraph import FILL, FlowGraph
from javafacts import F_ABSTRACT, F_CLINIT, M_END, M_FLAGS, M_NAME, M_PARAMS, M_START
from snapshot import Snapshot

THIS = getattr(flowgraph, "THIS", None)       # name of the content that a class inherits from the library, in later versions of the graph
FIRST_VIA = 1 << 28
MANY = 1
EXCUSED = ("TIME", "java.lang.OutOfMemoryError", "java.lang.StackOverflowError")


class Walk(FlowGraph):
    """The graph with a walk that can be limited to data: no conditions, no reasons why a method runs, no exceptions."""
    data_only = False
    statements = property(lambda self: self.__dict__.setdefault("kept_statements", {}))
    used = frozenset()                # calls and places that the walk used without a node of their own

    def push(self, node, cost):
        if not (self.data_only and node[0] in "EKQXY"):
            super().push(node, cost)

    # both are remembered by the graph, so they must not depend on the calls of the present walk
    def raises(self, t):
        real, self.real = self.real, None
        out = super().raises(t)
        self.real = real
        return out

    def fills(self, t, k):
        real, self.real = self.real, None
        out = super().fills(t, k)
        self.real = real
        return out

    def slice(self, *a, **k):
        self.used = set()
        return super().slice(*a, **k)

    def entered_from(self, sites, cost):
        self.used.update(sites)
        super().entered_from(sites, cost)

    def given(self, sites, k, cost):
        self.used.update(sites)
        super().given(sites, k, cost)

    def changes(self, place, direct, cost, up):
        self.used.add(place)                                        # the content of a kept object is asked for without a node
        self.used.update((m, i) for m, i, k in self.passed.get(place, ()) if any(self.fills(t, k) for t in self.targets(m, i)))
        super().changes(place, direct, cost, up)

    def uses_line(self, m, line):
        """Did the last walk use the statement that holds the line? None when the graph has no element there."""
        if (m, line) not in self.statements:
            real, self.real = self.real, None
            self.statements[m, line] = self.statement(m, line)
            self.real = real
        nodes, calls = self.statements[m, line]
        return None if not nodes and not calls else any(n in self.best or n in self.used for n in nodes) or any(c in self.used for c in calls)

    def statement(self, m, line):
        """Nodes of the walk and calls that stand for the smallest statement with the line."""
        F, nodes, calls = self.facts(m), set(), set()
        spots = [s for s in F.spots if s.start <= line <= s.end]
        size = min((s.end - s.start for s in spots), default=0)
        spots = [s for s in spots if s.end - s.start == size]
        a, b = min((s.start for s in spots), default=line), max((s.end for s in spots), default=line)

        def either(*node):
            nodes.update(((*node, True), (*node, False)))

        def content(p):
            if p and p[0] == "F":
                nodes.add(p)
            elif p:
                either("L", p[1], p[2])
                if p[2] in self.facts(p[1]).params:
                    nodes.add(("M", p[1], self.facts(p[1]).params.index(p[2])))
        for v, ds in F.defs.items():
            if any(a <= d.line <= b for d in ds):
                either("L", m, v)
        for w in F.writes:
            if a <= w.line <= b:
                content(self.place(m, w.recv, w.name))
        nodes.update((k, m) for k, ds in (("R", F.returns), ("X", F.throws)) if any(a <= d.line <= b for d in ds))
        for i, c in F.calls.items():
            if a <= c.line <= b:
                either("C", m, i)
                either("Y", m, i)
                calls.add((m, i))
                if THIS and self.on_this(m, i, c):                   # super.put(x) changes what the library parent keeps
                    nodes.add(("F", (self.s.m_type[m], THIS)))
                for r in (c.root,) + (c.roots if c.name in FILL else ()):
                    for p in self.holders(m, r) if r else ():
                        content(p)
        words = set(re.findall(r"\w+", " ".join(self.text[self.s.path(m)][a - 1:b])))
        for s in spots if words & {"if", "while", "for", "switch", "case", "do"} or not nodes and not calls else ():
            wider = [(len(atoms), k) for k, atoms in enumerate(F.conds) if (s.atoms <= atoms if s.atoms else not atoms)]        # the condition of a loop also has the conditions of its breaks
            for n, k in wider:
                either("Q", m, k)
        for root, atoms, ctrl in F.stores:                          # an element of an array; the facts do not keep its line
            if str(root[-1]).split("~")[0] in words and any(s.atoms <= atoms for s in spots):
                for p in self.holders(m, root):
                    content(p)
        return nodes, calls


class Happened:
    """unseen: methods of the stack that the record does not have, their class is not among the instrumented ones; their calls are not known."""

    def __init__(self, links, roots, unseen=()):
        self.links, self.roots, self.unseen = links, roots, unseen

    def __contains__(self, pair):
        return pair in self.links or pair[1] in self.roots or bool(self.unseen) and (pair[0] in self.unseen or pair[1] in self.unseen)


class Bug:
    def __init__(self, files, record):
        """files: [(path, source)], a path of a test starts with T/."""
        facts = []
        for _, data in files:
            try:
                f = javafacts.parse_file(data)
                a = f.package, f.imports, f.types, f.methods
            except (RecursionError, AttributeError, IndexError, TypeError):
                f, a = None, ("", [], [], [])
            facts.append((a, flowfacts.safe(data, len(a[3]), f)))
        self.text = {p: d.decode("utf8", "replace").split("\n") for p, d in files}
        self.snap = snap = Snapshot([(p, f[0]) for (p, _), f in zip(files, facts)])
        snap.build(False)
        self.graph = Walk(snap, [f[1] for f in facts])
        self.graph.text = self.text
        self.r = record
        self.in_file = collections.defaultdict(list)
        for m in range(snap.n):
            self.in_file[snap.path(m)].append(m)
        self.placed, self.fields_of = {}, {}

    def label(self, m):
        return self.snap.type_facts(self.snap.m_type[m])[0] + "." + self.snap.m(m)[M_NAME]

    def line_of(self, m, line):
        t = self.text[self.snap.path(m)]
        return t[line - 1].strip()[:140] if 0 < line <= len(t) else ""

    # ---------- from bytecode to source ----------
    def path(self, source, cls):
        file, kind = source[cls]
        return ("T/" if kind == "T" else "") + (cls.rsplit("/", 1)[0] + "/" if "/" in cls else "") + file

    def is_type(self, tid, cls):
        """Is the class of the source this class of the bytecode? The numbers of anonymous classes are not compared, their lines are."""
        name, kind = self.snap.type_facts(tid)[:2]
        full = cls.rsplit("/", 1)[-1]
        last = full.rsplit("$", 1)[-1]
        if last.isdigit():
            return kind == "anonymous"
        return kind != "anonymous" and (name == full or name.rsplit("$", 1)[-1] == last.lstrip("0123456789") and bool(re.search(r"\$\d", full)))

    def node(self, source, cls, name, lines):
        """Method of the source, -1 when there is none."""
        key = (cls, name, lines)
        if key not in self.placed:
            self.placed[key] = self.find_node(self.path(source, cls), cls, name, lines) if cls in source else -1
        return self.placed[key]

    def find_node(self, path, cls, name, lines):
        snap = self.snap
        if not lines:
            return -1
        inside = lambda m, n: snap.m(m)[M_START] <= n <= snap.m(m)[M_END]
        span = lambda m: snap.m(m)[M_END] - snap.m(m)[M_START]
        ms = [m for m in self.in_file.get(path, ()) if not snap.m(m)[M_FLAGS] & F_ABSTRACT]
        if not name.startswith("lambda$"):
            ms = [m for m in ms if self.is_type(snap.m_type[m], cls) and (snap.m(m)[M_NAME] == name or name == "<clinit>" and snap.m(m)[M_NAME] == "<init>" and
                                                                         snap.type_facts(snap.m_type[m])[1] == "interface")]
        found = [m for m in ms if inside(m, min(lines))] or [m for m in ms if any(inside(m, n) for n in lines)]
        return min(found, key=span) if found else -1

    # ---------- calls ----------
    def happened(self, runs):
        """runs: [(source files of the classes, rows, call pairs)]. Methods that ran, calls that happened, methods that a library entered first."""
        ran, links, roots = set(), set(), set()
        for source, rows, calls in runs:
            at, whole = {0: None}, {}
            for i, (kind, cls, name, desc, lines, *_) in rows.items():
                if kind not in "ML":
                    continue
                lines = tuple(int(x) for x in lines.split(",") if x)
                if kind == "M" and name in ("<init>", "<clinit>"):
                    whole[cls, name, desc] = i
                    at[i] = -1
                else:
                    at[i] = self.node(source, cls, name, lines)
            out = collections.defaultdict(set)
            for u, v in calls:
                if u == v and rows[u][0] == "L":
                    out[whole[tuple(rows[u][1:4])]].add(u)
                else:
                    out[u].add(v)
            ran |= {at[v] for vs in out.values() for v in vs} - {-1}
            for u, m in at.items():
                if m == -1:
                    continue
                front, seen = list(out[u]), set()
                while front:
                    v = front.pop()
                    if v in seen:
                        continue
                    seen.add(v)
                    if at[v] == -1:
                        front += out[v]
                    elif m is None:
                        roots.add(at[v])
                    else:
                        links.add((m, at[v]))
        links |= {(c, p) for c, ps in self.graph.implicit.items() if c in ran for p in ps if p in ran}
        return ran, links, roots

    # ---------- part 1 ----------
    def atoms(self, m):
        F = self.graph.facts(m)
        for d in [d for ds in F.defs.values() for d in ds] + F.writes + F.returns + F.throws + F.spots:
            yield from d.atoms
        for c in F.calls.values():
            yield from c.recv
            for a in c.args:
                yield from a
        for a in F.conds:
            yield from a
        for _, atoms, _ in F.stores:
            yield from atoms

    def reads(self, m):
        """{name: places of the graph that the method reads under this name}"""
        if m not in self.fields_of:
            out = collections.defaultdict(set)
            for a in self.atoms(m):
                if a[0] == "f":
                    out[a[2]].add(self.graph.place(m, a[1], a[2]))
            self.fields_of[m] = out
        return self.fields_of[m]

    def writes(self, m):
        out = collections.defaultdict(set)
        for w in self.graph.facts(m).writes:
            out[w.name].add(self.graph.place(m, w.recv, w.name))
        return out

    def is_field(self, place, path, owner, name):
        return bool(place) and place[0] == "F" and place[1][1] == name and self.is_type(place[1][0], owner) and self.snap.files[self.snap.types[place[1][0]][0]][0] == path

    def data(self):
        r, snap, graph = self.r, self.snap, self.graph
        source, rows = r["source"], r["rows"]
        ran, links, roots = self.happened([(source, rows, r["calls"])])
        real = Happened(links, roots)
        self.ran, self.links = ran, links
        counts, lost, distinct, strength, walks = collections.Counter(), [], {}, [], {}
        via = {v: (rows[k], rows[f]) for v, k, f in r["via"]}

        def place(i):
            """kind, method, line, field, literal initializer?"""
            if i in via:
                k, f = via[i]
                kind, field, (_, cls, name, desc, line) = f[0], f[5], k[:5]
            else:
                kind, cls, name, desc, line, field = rows[i]
            m = self.node(source, cls, name, (int(line),)) if name in ("<init>", "<clinit>") or name.startswith("lambda$") else self.node(source, cls, name, self.lines(cls, name, desc) or (int(line),))
            bare = m < 0 and name in ("<init>", "<clinit>") and field and bool(re.search(r"\b%s\b[\s\[\]]*(=|[,;}]|//|/\*|$)" % re.escape(field.rsplit(".", 1)[-1]), self.at(source, cls, int(line))))
            return kind, m, int(line), field, bare

        pairs, odd = {}, []
        for w, x in r["data"]:
            kind, reader, line, field, _ = place(x)
            what = {"F": "field", "S": "static", "V": "captured", "A": "array", "C": "collection", "B": "text"}[kind[0]]
            if what == "captured":
                writer, wline, bare = None, 0, False
            elif w == 0:
                counts[what, "nobody wrote" if what in ("field", "static") else "a library wrote"] += 1
                continue
            elif w == MANY:
                counts[what, "two places"] += 1
                continue
            else:
                _, writer, wline, _, bare = place(w)
            if reader < 0:
                counts[what, "not placed"] += 1
                odd.append(("reader", *(via[x][0] if x in via else rows[x])))
                continue
            if bare:
                counts[what, "bare literal"] += 1
                continue
            if writer == -1:
                counts[what, "not placed"] += 1
                odd.append(("writer", *(via[w][0] if w in via else rows[w])))
                continue
            pairs.setdefault((what, writer, reader, field), (wline, line))
        reached = collections.Counter()
        for (what, writer, reader, field), (wline, line) in pairs.items():
            inner = "inside" if writer == reader else "between"
            counts[what, inner] += 1
            why = None
            if what in ("field", "static"):
                owner, name = field.rsplit(".", 1)
                path = self.path(source, owner)
                seen, written = self.reads(reader)[name], self.writes(writer)[name]
                read_ok = any(self.is_field(p, path, owner, name) for p in seen)
                write_ok = any(self.is_field(p, path, owner, name) for p in written)
                kept = [t for t in range(len(snap.types)) if self.is_type(t, owner) and snap.files[snap.types[t][0]][0] == path and name in snap.type_facts(t)[5]] if not read_ok else ()
                if kept and re.search(r"(^|\.)(Log|Logger)$", snap.type_facts(kept[0])[5][name]):
                    counts[what, "logger"] += 1
                    counts[what, inner] -= 1
                    continue
                stored = not read_ok and any(self.is_field(graph.place(reader, x[1], x[2]), path, owner, name) for x, _, _ in graph.facts(reader).stores if x[0] == "f")
                if stored and write_ok:
                    why = "reader: only the place of a store into an element"
                elif not read_ok or not write_ok:
                    side = "both" if not read_ok and not write_ok else "reader" if not read_ok else "writer"
                    other = [p for p in (seen if not read_ok else written)]
                    why = side + (": not in the text of the method" if not other else ": no class" if None in other else ": wrong class " + str(sorted(self.show(p) for p in other)))
            elif what == "captured":
                name = field.rsplit("$", 1)[-1]
                seen = self.reads(reader)[name]
                if not any(p and p[0] == "L" and p[1] != reader for p in seen):
                    why = "reader: " + str([self.show(p) if p else None for p in seen])
            elif inner == "between":
                if (reader, line) not in walks:
                    walks[reader, line] = self.walk(reader, line, ran, real, 40.0)
                    strength.append(len(walks[reader, line][0] & ran) / max(1, len(ran)))
                got, whole = walks[reader, line]
                if writer not in got:
                    why = "far" if writer in self.walk(reader, line, ran, real, 1e9)[0] else "no spot" if whole else "no way"
                    if why == "no way":
                        why += "" if writer in self.walk(reader, 0, ran, real, 1e9)[0] else " from the whole method"
            key = (what, inner, snap.path(writer) if writer is not None else "", self.label(writer) if writer is not None else "", snap.path(reader), self.label(reader), field)
            distinct[" ".join(key)] = why is None
            if why:
                counts[what, inner + " lost"] += 1
                lost.append({"what": what, "inner": inner, "why": why, "field": field, "reader": f"{self.label(reader)} {snap.path(reader)}:{line}", "read": self.line_of(reader, line),
                             "writer": f"{self.label(writer)} {snap.path(writer)}:{wline}" if writer is not None else "", "written": self.line_of(writer, wline) if writer is not None else ""})
        return {"counts": {" / ".join(k): v for k, v in counts.items()}, "lost": lost, "distinct": distinct, "strength": sorted(strength)[len(strength) // 2] if strength else None, "ran": len(ran), "odd": odd[:40]}

    def lines(self, cls, name, desc):
        if "spans" not in vars(self):
            self.spans = {(x[1], x[2], x[3]): tuple(int(n) for n in x[4].split(",") if n) for x in self.r["rows"].values() if x[0] == "M"}
        return self.spans.get((cls, name, desc))

    def at(self, source, cls, line):
        t = self.text.get(self.path(source, cls), ())
        return t[line - 1] if 0 < line <= len(t) else ""

    def show(self, p):
        return "none" if p is None else self.snap.type_facts(p[1][0])[0] + "." + p[1][1] if p[0] == "F" else "local " + self.label(p[1]) + "/" + p[2]

    def walk(self, m, line, ran, real, limit):
        """(methods reached by data from the line, whether the line has no place in the graph so that the whole method was taken)"""
        g = self.graph
        g.data_only = True
        spots = not line or any(s.start <= line <= s.end for s in g.facts(m).spots)
        got = set(g.slice([(m, line if spots else 0, True, 0.0)], only=ran, real=real, limit=limit))
        g.data_only, g.real, g.only = False, None, None
        return got, not spots

    # ---------- part 2 ----------
    def mutants(self):
        r, snap, g = self.r, self.snap, self.graph
        out = []
        base = [(r["source"], r["rows"], r["calls"])] + [(r["source"], r["mrows"], r["mcalls"])]
        deadline = time.time() + 1200
        runs, walks = {}, {}                          # many mutants fail in the same place after the same calls
        tried = {(self.line_method(x["class"], x["method"], x["line"]), x["line"]) for x in r["mutants"]}
        for x in r["mutants"]:
            m = self.line_method(x["class"], x["method"], x["line"])
            y = {"id": x["id"], "op": x["op"], "change": x["change"], "line": x["line"], "outcome": x["outcome"], "error": x.get("error", ""), "method": self.label(m) if m >= 0 else x["class"] + "." + x["method"],
                 "path": snap.path(m) if m >= 0 else ""}
            out.append(y)
            if m < 0:
                y["verdict"] = "not placed"
                continue
            if time.time() > deadline or x["outcome"] == "BROKEN":
                y["verdict"] = "no time" if x["outcome"] != "BROKEN" else "no record"
                continue
            if x.get("message", "").startswith("No tests found"):
                y["verdict"] = "test class did not load"              # JUnit hides where that failed
                continue
            if x["outcome"] == "PASS":
                y["verdict"] = "changed nothing"
            calls = frozenset(map(tuple, x.get("calls", ()))) if x["outcome"] != "PASS" else frozenset()       # one walk for all that changed nothing
            if calls not in runs:
                runs[calls] = self.happened(base + [(r["source"], r["mrows"], calls)])
            ran, links, roots = runs[calls]
            if m not in ran:
                y["verdict"] = "not executed"
                continue
            starts, known, seen = self.starts(x["stack"] if x["outcome"] != "PASS" else [])
            if not starts:
                y["verdict"] = "no start"
                continue
            real, key = Happened(links, roots, seen - ran), (calls, tuple(starts), tuple(sorted(known.items())))
            if key not in walks:
                cost = g.slice(starts, known, only=ran | seen, real=real)
                g.real = real
                lines = {(a, b): g.uses_line(a, b) for a, b in tried if a in cost}
                walks[key] = cost, lines, round(len(set(cost) & ran) / len(ran), 3)
            cost, lines, y["share"] = walks[key]
            y["reached"] = m in cost
            y["hard"] = m not in seen
            if x["outcome"] == "PASS":
                g.real = g.only = None
                continue
            y["kind"] = "excused" if x["outcome"] == "TIME" or y["error"] in EXCUSED else "fail"
            y["statement"] = starts[0][:2] == (m, x["line"]) or lines[m, x["line"]] if m in cost else False
            y["line_share"] = round(sum(map(bool, lines.values())) / max(1, len(tried)), 3)
            if m not in cost and (key, "far") not in walks:
                walks[key, "far"] = set(g.slice(starts, known, only=ran | seen, real=real, limit=1e9))
            y["verdict"] = "found" if m in cost else "far" if m in walks[key, "far"] else "lost"
            g.real = g.only = None
            if m not in cost or not y["statement"]:
                y["start"] = [f"{self.label(a)}:{b} {self.line_of(a, b)}" for a, b, *_ in starts[:6]]
                y["text"] = self.line_of(m, x["line"])
                y["callers"] = [self.label(a) + ("" if a in cost else " (not reached)") + ("" if g.can_call(a, b) else " NO CALL") for a, b in sorted(links) if b == m][:6]
        return out

    def line_method(self, cls, name, line):
        cls = cls.replace(".", "/")
        source = self.r["source"]
        if cls not in source:
            return -1
        inside = [m for m in self.in_file.get(self.path(source, cls), ()) if self.snap.m(m)[M_START] <= line <= self.snap.m(m)[M_END] and not self.snap.m(m)[M_FLAGS] & F_ABSTRACT]
        return min(inside, key=lambda m: self.snap.m(m)[M_END] - self.snap.m(m)[M_START], default=-1)

    def starts(self, stack):
        """As bench.opened: the frames of the stack, cause first; without a frame of the project the whole test method."""
        starts, known, seen, top = [], {}, set(), True
        for block in stack:
            before = None
            for cls, method, line in block:
                mid = self.snap.find_frame(cls, method, line)
                if mid < 0:
                    continue
                starts.append((mid, line, top, 0.0 if top else min(0.2 * len(starts), 3)))
                top = False
                if before is not None:
                    known.setdefault(before[0], (mid, line, before[1]))
                before = (mid, self.snap.m(mid)[M_NAME])
                seen.add(mid)
        if not starts:
            cls, method = self.r["trigger"]
            t = self.snap.type_id.get(cls, -1)
            for u in self.graph.line(t) if t >= 0 else ():
                ms = [m for m in self.snap.type_methods[u].get(method, ()) if not self.snap.m(m)[M_PARAMS]]
                if ms:
                    return [(ms[0], 0, True, 0.0)], {}, set()
        return starts, known, seen


def unpack(raw):
    """Rows of the table of places by number."""
    raw["rows"] = {int(k): v for k, v in raw["rows"].items()}
    raw["mrows"] = {int(k): v for k, v in raw.get("mrows", {}).items()}
    return raw


def work(job):
    pack, name = job
    import zipfile
    t0 = time.time()
    try:
        with zipfile.ZipFile(pack) as z:
            r = unpack(json.loads(z.read(f"bugs/{name}.json")))
            if r["status"] != "ok":
                return {"name": name, "status": r["status"], "error": r.get("error", "")[-600:]}
            files = [(p, z.read("blobs/" + sha)) for p, sha in r["files"]]
        b, laps = Bug(files, r), [time.time() - t0]
        data = b.data()
        laps.append(time.time() - t0)
        out = {"name": name, "status": "ok", "data": data, "mutants": b.mutants(), "tried": r.get("tried"), "seconds": [round(x, 1) for x in laps + [time.time() - t0]], "record_seconds": r.get("seconds"),
               "mutation": r.get("mutation", "")[-300:], "weak": r.get("weak")}
        print(name, len(out["data"]["distinct"]), "pairs", len(out["data"]["lost"]), "lost;", len(out["mutants"]), "mutants", collections.Counter(m.get("verdict") for m in out["mutants"]),
              "graph, pairs, mutants", out["seconds"], "s", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss >> 10, "MB", flush=True)
        return out
    except Exception:
        traceback.print_exc()
        return {"name": name, "status": "check broken", "error": traceback.format_exc()[-1500:]}


def programs(folder, out):
    rs = []
    for f in sorted(Path(folder).glob("*/record.json")):
        r = unpack(json.loads(f.read_text()))
        b = Bug([(p, Path(r["dir"], p).read_bytes()) for p in r["files"]], r)
        rs.append({"name": f.parent.name, "status": "ok", "data": b.data(), "mutants": []})
        d = rs[-1]["data"]
        print(rs[-1]["name"], dict(d["counts"]))
        for x in d["lost"]:
            print("     ", x["what"], x["inner"], "|", x["why"], "|", x["field"], "|", x["reader"], "|", x["read"], "|", x["writer"], "|", x["written"])
    Path(out).write_text(json.dumps(rs))


def main():
    sys.setrecursionlimit(20000)
    if sys.argv[1] == "cases":
        return programs(sys.argv[2], sys.argv[3])
    if sys.argv[1] == "one":
        Path(sys.argv[2]).write_text(json.dumps(work((sys.argv[3], sys.argv[4]))))
        return
    import subprocess
    import tempfile
    import zipfile
    from concurrent.futures import ThreadPoolExecutor
    jobs = [(p, n[5:-5]) for p in sys.argv[2:] for n in zipfile.ZipFile(p).namelist() if n.startswith("bugs/") and (not os.environ.get("BUGS") or n[5:-5] in os.environ["BUGS"].split(","))]
    scratch = Path(tempfile.mkdtemp())

    def alone(job):
        """A process of its own: one that hangs or runs out of memory takes nothing with it."""
        out = scratch / (job[1] + ".json")
        try:
            subprocess.run([sys.executable, __file__, "one", str(out), *job], timeout=1500)
        except subprocess.TimeoutExpired:
            print("too long", job[1], flush=True)
        return json.loads(out.read_text()) if out.exists() else {"name": job[1], "status": "check broken", "error": "killed or too long"}
    with ThreadPoolExecutor(int(os.environ.get("JOBS") or os.cpu_count())) as pool:
        Path(sys.argv[1]).write_text(json.dumps(list(pool.map(alone, jobs))))


if __name__ == "__main__":
    main()
