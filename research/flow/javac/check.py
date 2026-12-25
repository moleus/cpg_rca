"""The graph against the compiler. The rules are in README.md.

python check.py dump OUT PART/PARTS FIXTURES.zip ...     checkout and compile the chosen bugs, run Dump.java on each (needs D4J_HOME)
python check.py local OUT NAME FIXTURES.zip ...          Dump.java on the packed sources, with the libraries of JAVAC_CLASSPATH
python check.py compare OUT PART/PARTS FIXTURES.zip ...  compare the dumps in OUT with the graph
python check.py table OUT                                table and causes from the results in OUT
python check.py defects OUT                              the minimal programs of defects/
"""

import collections
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / "scale"), str(HERE.parent / "joern")]

import bench
from compare import chosen
from javafacts import F_ABSTRACT, F_CLINIT, LEVELS, M_CALLS, M_FLAGS, M_NAME, M_PARAMS, M_START


def java(folder, files, classpath, out):
    """files: [(path, name in the pack)]. The encoding and the source level of a project are not exported; keep the run with the fewest errors."""
    listing = folder / "files.tsv"
    listing.write_text("".join(f"{p}\t{n}\n" for p, n in files))
    best = None
    for encoding, level in (("UTF-8", "-"), ("ISO-8859-1", "-"), ("UTF-8", "6"), ("ISO-8859-1", "6")):
        trial = folder / f"dump-{encoding}-{level}.jsonl"
        r = subprocess.run(["java", "-Xss16m", "-Xmx6g", str(HERE / "Dump.java"), str(trial), str(listing), classpath or str(folder), encoding, level],
                           capture_output=True, text=True)
        if r.returncode or not trial.exists():
            print(encoding, level, "failed:", r.stderr[-2000:])
            continue
        meta = json.loads(trial.read_text().rstrip("\n").rsplit("\n", 1)[-1])
        print("   encoding", encoding, "source", level, "errors", meta["errors"], meta["first"][:2], flush=True)
        if best is None or meta["errors"] < best[0]:
            best = meta["errors"], trial, encoding, level
        if not meta["errors"]:
            break
    out.write_bytes(best[1].read_bytes())


def part(store, spec):
    k, n = map(int, spec.split("/"))
    return chosen(store, 2)[k::n]


def dump(out, spec, zips):
    import d4j
    store = bench.Store(zips, 10 ** 9)
    for name in part(store, spec):
        project, bug = name.rsplit("-", 1)
        folder = Path(tempfile.mkdtemp(prefix=name))
        work = folder / "w"
        print(name, flush=True)
        try:
            d4j.tool("checkout", "-p", project, "-v", bug + "b", "-w", str(work))
            r = subprocess.run([str(d4j.D4J / "framework/bin/defects4j"), "compile", "-w", str(work)], capture_output=True, text=True)
            if r.returncode:
                print("   defects4j compile failed:", r.stderr[-1500:])

            def export(p):
                return d4j.tool("export", "-p", p, "-w", str(work)).strip().split("\n")[-1]
            entries = []
            for p in ("cp.compile", "cp.test"):
                try:
                    entries += [e for e in export(p).split(":") if e not in entries]
                except subprocess.CalledProcessError:
                    print("   no", p, "- the jars of Defects4J for the project instead")
                    entries += sorted(map(str, (d4j.D4J / "framework/projects" / project / "lib").rglob("*.jar")))
            print("   classpath entries", len(entries), "absent", [e for e in entries if not (work / e).exists()][:5])
            entries += sorted(map(str, (d4j.D4J / "framework/projects/lib").glob("junit-4*.jar")))[-1:]
            classpath = ":".join(str(work / e) for e in entries)
            files = []
            for prefix, prop in (("", "dir.src.classes"), ("T/", "dir.src.tests")):
                root = work / export(prop)
                files += [(p, prefix + p.relative_to(root).as_posix()) for p in sorted(root.rglob("*.java"))]
            packed = dict(store.bug(name)["files"])
            here = {n: hashlib.sha1(p.read_bytes()).hexdigest() for p, n in files}
            print("   files", len(files), "different from the pack", sum(packed.get(n) != h for n, h in here.items()) + len(packed.keys() - here.keys()))
            java(folder, files, classpath, out / f"{name}.jsonl")
        except Exception as e:
            print("FAILED", name, e)


def local(out, name, zips):
    store = bench.Store(zips, 10 ** 9)
    folder = Path(tempfile.mkdtemp(prefix=name))
    files = []
    for path, sha in store.bug(name)["files"]:
        f = folder / "src" / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(store.source(sha))
        files.append((f, path))
    java(folder, files, os.environ.get("JAVAC_CLASSPATH", ""), out / f"{name}.jsonl")


def defects(out):
    """The minimal programs of the defects of the graph in defects/: what the compiler finds different in each."""
    pack = out / "defects.zip"
    folders = sorted((HERE / "defects").iterdir())
    with zipfile.ZipFile(pack, "w") as z:
        for d in folders:
            files = []
            for f in sorted(d.rglob("*.java")):
                data = f.read_bytes()
                sha = hashlib.sha1(data).hexdigest()
                z.writestr("blobs/" + sha, data)
                files.append((f.relative_to(d).as_posix(), sha))
            z.writestr(f"bugs/{d.name}-1.json", json.dumps({"stack": [], "trigger": ["p.Use", "run"], "methods": [], "truth": [], "ran": [], "edges": [], "files": files}))
    for d in folders:
        local(out, d.name + "-1", [str(pack)])
        compare(out, d.name + "-1", [str(pack)])
        for f in json.loads((out / f"{d.name}-1.result.json").read_text())["found"]:
            print(f"   {f['category']}  line {f['line']}: {f['code']}")


def atoms(o, found):
    """Every field atom ('f', receiver, name) inside the facts of a method."""
    if isinstance(o, dict):
        for v in o.values():
            atoms(v, found)
    elif isinstance(o, (tuple, list, set, frozenset)):
        if len(o) == 3 and isinstance(o, tuple) and o[0] == "f" and isinstance(o[1], str) and isinstance(o[2], str):
            found[o[2]].add(o[1])
        else:
            for v in o:
                atoms(v, found)


class Bug:
    def __init__(self, store, name, records):
        self.name, self.records = name, records
        x = self.x = bench.opened(store, name)
        self.snap, self.graph = x.snap, x.graph
        self.sha = dict(x.b["files"])
        self.store = store
        self.at = collections.defaultdict(list)
        for m in range(self.snap.n):
            self.at[self.snap.path(m), self.snap.m(m)[M_START], self.snap.m(m)[M_NAME]].append(m)
        self.count = collections.Counter()
        self.found = []
        self.texts = {}

    def ids(self, decl):
        path, line, name, params = decl[:4]
        ms = self.at.get((path, line, name), [])
        if len(ms) > 1:
            plain = lambda ps: [p.rsplit(".", 1)[-1] for p in ps]
            ms = [m for m in ms if plain(self.snap.m(m)[M_PARAMS]) == params] or ms
        return ms

    def code(self, path, line):
        if path not in self.texts:
            self.texts[path] = self.store.source(self.sha[path]).decode("utf8", "replace").split("\n")
        t = self.texts[path]
        return t[line - 1].strip()[:160] if 0 < line <= len(t) else ""

    def show(self, m):
        s = self.snap
        return f"{self.x.label(m)}({','.join(s.m(m)[M_PARAMS])}) {s.path(m)}:{s.m(m)[M_START]}"

    def note(self, category, r, **more):
        self.count[category] += 1
        self.found.append({"category": category, "bug": self.name, "file": r["file"], "line": r["line"], "code": self.code(r["file"], r["line"])} | more)

    def calls(self):
        s, graph = self.snap, self.graph
        theirs = collections.defaultdict(list)
        for r in self.records:
            if r["k"] == "call":
                theirs[r["file"], r["in"][0], r["in"][1], r["line"], r["name"]].append(r)
        mine = {}
        for (path, inline, inname, line, name), rs in theirs.items():
            side = "test " if path.startswith("T/") else ""
            us = self.at.get((path, inline, inname), [])
            here = []
            for u in us:
                if u not in mine:
                    mine[u] = collections.defaultdict(list)
                    for i, c in enumerate(s.m(u)[M_CALLS]):
                        if c[0] != "<anonymous>":
                            mine[u][c[2], c[0]].append(i)
                here += [(u, i) for i in mine[u].get((line, name), ())]
            for k, r in enumerate(rs):
                self.count[side + "calls"] += 1
                self.count[side + "calls in a lambda"] += bool(r.get("lambda"))
                self.count[side + "method references"] += r["kind"] == "reference"
                project = bool(r.get("expected")) or bool(r.get("target"))
                self.count[side + "calls to project text"] += project
                if r.get("unknown"):
                    self.note(side + "compiler did not resolve", r)
                    continue
                if k >= len(here):
                    if name in LEVELS:
                        self.note(side + "logger call, not a call of the graph", r, project=project)
                    else:
                        why = "caller not in graph" if not us else "call not in graph"
                        self.note(side + ("unpaired, " if project else "unpaired outside project, ") + why, r, owner=r["owner"])
                    continue
                self.pair(side, r, *here[k])

    def pair(self, side, r, u, i):
        s, graph = self.snap, self.graph
        direct = set(graph.targets(u, i))
        grouped = {m for g in graph.lib.get((u, i), ()) for m in graph.groups[g]}
        if (u, i) in graph.enters:
            grouped |= set(graph.inner[graph.enters[u, i]])
        self.count[side + "paired"] += 1
        self.count[side + "graph targets"] += len(direct)
        self.count[side + "calls with library group"] += bool(grouped)
        expected, allowed, missing_decl = set(), set(), 0
        for d in r["expected"]:
            ms = self.ids(d)
            missing_decl += not ms
            expected.update(ms)
        for d in r["allowed"]:
            allowed.update(self.ids(d))
        target = set(self.ids(r["target"])) if r["target"] else set()
        if missing_decl:
            self.note(side + "expected declaration not found in graph", r, decl=r["expected"][:3])
        fc = graph.facts(u).calls.get(i)
        where = fc.where if fc else None
        info = lambda: dict(compiler=f"{r['owner']}.{r['name']}({','.join(r['params'])})", receiver=r["receiver"], caller=self.show(u), where=where,
                            typed=graph.typed(u, where)[0] if where else "", got=[self.show(m) for m in sorted(direct)[:4]], targets=len(direct))
        self.count[side + "expected bodies"] += len(expected)
        lost = expected - direct - grouped
        self.count[side + "a: calls in a lambda with a lost body"] += bool(lost and r.get("lambda"))
        self.count[side + "a: method references with a lost body"] += bool(lost and r["kind"] == "reference")
        if lost:
            self.count[side + "a: calls with a lost body"] += 1
            self.count[side + "a: lost bodies"] += len(lost)
            self.count[side + "a: lost bodies not even reachable by the caller"] += sum(not graph.can_call(u, v) for v in lost)
            if lost & target:
                kind = "declared method lost"
            elif expected - lost:
                kind = "some overrides lost"
            else:
                kind = "all implementations lost"
            self.count[side + "a: " + kind] += 1
            same = {(s.m_type[v], s.m(v)[M_NAME]) for v in lost}
            if not r["mine"]:
                cause = "override of a library method, receiver type not found" if not (where and graph.typed(u, where)[0]) else "override of a library method, class not known to be below the receiver"
            elif not direct and not grouped:
                cause = "no target"
            elif any((s.m_type[t], s.m(t)[M_NAME]) in same for t in direct):
                cause = "another overload of the same class"
            else:
                cause = "other methods taken"
            self.note(f"{side}lost: {kind}, {cause}", r, lost=[self.show(v) for v in sorted(lost)[:3]], **info())
        if r["virtual"] and direct:
            wide = (direct & allowed) - expected - target
            self.count[side + "b2: targets outside the receiver type"] += len(wide)
        if r["mine"]:
            extra = direct - allowed
            declared = {m for m in extra if s.m(m)[M_FLAGS] & F_ABSTRACT}
            self.count[side + "abstract declarations among the targets"] += len(declared)
            extra -= declared
            if r["name"] == "<init>":
                extra = {m for m in extra if not s.m(m)[M_FLAGS] & F_CLINIT}
            if extra:
                self.count[side + "b: calls with an impossible target"] += 1
                self.count[side + "b: impossible targets"] += len(extra)
                t = next(iter(target or allowed), None)
                if t is None:
                    cause = "compiler target has no text"
                elif all((s.m_type[m], s.m(m)[M_NAME]) == (s.m_type[t], s.m(t)[M_NAME]) for m in extra):
                    cause = "another overload of the same class"
                elif all(s.m_type[m] == s.m_type[t] for m in extra):
                    cause = "another method of the same class"
                else:
                    cause = "another class"
                self.note(f"{side}impossible: {cause}", r, extra=[self.show(m) for m in sorted(extra)[:3]], **info())
        else:
            self.count[side + "library calls"] += 1
            extra = {m for m in direct - allowed if not s.m(m)[M_FLAGS] & F_ABSTRACT}
            if r["name"] == "<init>":
                extra = {m for m in extra if not s.m(m)[M_FLAGS] & F_CLINIT}
            if extra:
                self.count[side + "d: library calls taken as project"] += 1
                self.count[side + "d: project targets of library calls"] += len(extra)
                guessed = {u for ts in graph.like.values() for t in ts for u in graph.line(t)}
                under = r["below"]
                inside = lambda m: under == "all" or [s.files[s.types[s.m_type[m]][0]][0], s.type_facts(s.m_type[m])[3]] in under
                if r["name"] == "<init>":
                    cause = "constructor"
                elif all(inside(m) for m in extra):
                    cause = "another method of a subclass of the receiver"
                elif where and not graph.typed(u, where)[0]:
                    cause = "receiver type not found, any method with this name"
                elif any(s.m_type[m] in guessed for m in extra if not inside(m)):
                    cause = "class with a supertype that the graph guessed"
                else:
                    cause = "class that is not below the receiver"
                self.note(f"{side}library taken as project: {cause}", r, extra=[self.show(m) for m in sorted(extra)[:3]], **info())

    def unknown(self):
        """Calls whose receiver has an unknown type: the graph takes every method with the name."""
        for (u, i), (n, old_limit) in getattr(self.graph, "unknown_calls", {}).items():
            side = "test " if self.snap.path(u).startswith("T/") else ""
            self.count[side + "calls on a receiver of unknown type"] += n > 0
            self.count[side + "calls on a receiver of unknown type: targets"] += n
            self.count[side + "calls on a receiver of unknown type: more methods than the old limit"] += n > old_limit

    def added(self):
        """iterator(), close() and toString() that the language calls."""
        self.count["lambdas"] += sum(r["k"] == "lambda" for r in self.records)
        for r in self.records:
            if r["k"] != "added":
                continue
            side = "test " if r["file"].startswith("T/") else ""
            us = self.at.get((r["file"], r["in"][0], r["in"][1]), [])
            self.count[side + "added calls of " + r["how"]] += 1
            expected = {v for d in r["expected"] for v in self.ids(d)}
            lost = [v for v in expected if us and not any(self.graph.can_call(u, v) for u in us)]
            if lost or not us:
                self.note(f"{side}added call of {r['how']} lost", r, receiver=r["receiver"], lost=[self.show(v) for v in lost[:3]],
                          caller=self.show(us[0]) if us else "caller not in graph")

    def implicit(self):
        for r in self.records:
            if r["k"] == "implicit":
                side = "test " if r["file"].startswith("T/") else ""
                for u in self.at.get((r["file"], r["in"][0], r["in"][1]), [])[:1]:
                    for v in self.ids(r["target"]):
                        self.count[side + "implicit super"] += 1
                        if not self.graph.can_call(u, v):
                            self.note(side + "implicit super lost", r, caller=self.show(u), lost=self.show(v))

    def owner(self, place):
        """(path, first line, simple name, kind) of the class of a field place."""
        fi = self.snap.types[place[1][0]][0]
        f = self.snap.type_facts(place[1][0])
        return self.snap.files[fi][0], f[3], f[0].rsplit("$", 1)[-1], f[1], f[0]

    def same_class(self, declared, owner):
        path, line, name = declared
        if not name:
            return owner[0] == path and owner[3] == "anonymous" and abs(owner[1] - line) <= 3
        return owner[0] == path and owner[1] == line and (owner[4] == name or owner[4].endswith("$" + name) or owner[2].lstrip("0123456789") == name)

    def fields(self):
        graph = self.graph
        memo = {}
        for r in self.records:
            if r["k"] != "field":
                continue
            side = "test " if r["file"].startswith("T/") else ""
            us = self.at.get((r["file"], r["in"][0], r["in"][1]), [])
            if not r["declared"]:
                for u in us[:1]:
                    self.reads(u, memo)
                    places = {graph.place(u, recv, r["name"]) for recv in memo[u][0].get(r["name"], ())}
                    self.count[side + "library field accesses"] += 1
                    mine = any(x["k"] == "field" and x["declared"] and x["name"] == r["name"] and x["in"] == r["in"] and x["file"] == r["file"] for x in self.records)
                    if not mine and any(p and p[0] == "F" for p in places):
                        self.note(side + "library field taken as project", r, compiler=r["owner"] + "." + r["name"])
                continue
            for how in ("read", "write"):
                if not r[how]:
                    continue
                self.count[side + "field " + how + "s"] += 1
                if not us:
                    self.note(f"{side}field {how}: caller not in graph", r, compiler=r["owner"] + "." + r["name"])
                    continue
                places, recvs = set(), set()
                for u in us:
                    self.reads(u, memo)
                    reads, writes, stores = memo[u]
                    if how == "read":
                        recvs |= {(u, x) for x in reads.get(r["name"], ())}
                    elif r["element"]:
                        recvs |= {(u, x) for x in stores.get(r["name"], set()) | {w[0] for w in writes.get(r["name"], ())}}
                    else:
                        found = writes.get(r["name"], ())
                        recvs |= {(u, w[0]) for w in [w for w in found if w[1] == r["line"]] or found}
                places = {graph.place(u, x, r["name"]) for u, x in recvs}
                right = any(p and p[0] == "F" and self.same_class(r["declared"], self.owner(p)) for p in places)
                if right:
                    self.count[side + f"field {how}s right"] += 1
                    continue
                if not recvs:
                    kind = "not found"
                elif not any(places):
                    kind = "owner not resolved"
                else:
                    kind = "wrong owner"
                self.count[side + f"c: field {how}s {kind}"] += 1
                fi = self.snap.m_file[us[0]]
                code = self.code(r["file"], r["line"])
                more = ("case label" if r["label"] else "imported static" if r["name"] in graph.statics[fi] or r["owner"].replace("$", ".") in graph.static_all[fi]
                        else "logger call, not read on purpose" if kind == "not found" and r["name"].lower().startswith(("log", "_log")) else
                        "monitor of synchronized" if kind == "not found" and "synchronized" in code else "constant" if r["constant"] else "plain")
                self.note(f"{side}field {how} {kind}: {more}", r, compiler=r["owner"] + "." + r["name"], caller=self.show(us[0]),
                          receivers=sorted(x for _, x in recvs)[:4],
                          got=[self.show_place(p) for p in list(places)[:4] if p])

    def show_place(self, p):
        if p[0] == "F":
            o = self.owner(p)
            return f"field {p[1][1]} of {o[0]}:{o[1]}"
        return f"local {p[2]}"

    def reads(self, u, memo):
        if u not in memo:
            F = self.graph.facts(u)
            reads, writes, stores = collections.defaultdict(set), collections.defaultdict(list), collections.defaultdict(set)
            atoms(tuple(F), reads)
            for w in F.writes:
                writes[w.name].append((w.recv, w.line))
            for root, _, _ in F.stores:
                if root[0] == "f":
                    stores[root[2]].add(root[1])
            memo[u] = reads, writes, stores


def compare(out, spec, zips):
    sys.setrecursionlimit(20000)
    store = bench.Store(zips, 10 ** 9)
    store.fresh()
    for name in part(store, spec) if "/" in spec else [spec]:
        dump = out / f"{name}.jsonl"
        if not dump.exists():
            print("NO DUMP", name)
            continue
        records = [json.loads(line) for line in dump.read_text().split("\n") if line]
        try:
            bug = Bug(store, name, records)
            bug.calls()
            bug.implicit()
            bug.fields()
            bug.unknown()
            bug.added()
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("BROKEN", name, e)
            continue
        meta = records[-1]
        (out / f"{name}.result.json").write_text(json.dumps({"bug": name, "meta": meta, "count": bug.count, "found": bug.found}))
        print(name, "errors", meta["errors"], dict(bug.count), flush=True)


def table(out):
    results = [json.loads(p.read_text()) for p in sorted(out.rglob("*.result.json"))]
    total = sum((collections.Counter(r["count"]) for r in results), collections.Counter())
    columns = ["calls", "calls to project text", "paired", "a: calls with a lost body", "a: lost bodies", "b: calls with an impossible target",
               "d: library calls taken as project", "field reads", "field writes"]
    lines = ["bugs %d" % len(results)]
    for side in ("", "test "):
        lines += ["", side + "code" if side else "production code",
                  "| bug | errors of javac | calls | to project | paired | calls with lost body | lost bodies | impossible | library as project | field reads | field writes | fields wrong |",
                  "|" + "---|" * 12]
        for r in results + [{"bug": "all", "meta": {"errors": sum(r["meta"]["errors"] for r in results)}, "count": total}]:
            c = collections.Counter(r["count"])
            wrong = sum(v for k, v in c.items() if k.startswith(side + "c: field"))
            lines.append("| " + " | ".join(map(str, [r["bug"], r["meta"]["errors"]] + [c[side + k] for k in columns] + [wrong])) + " |")
        lines += [""] + [f"{v:9d}  {k}" for k, v in sorted(total.items()) if k.startswith(side) and (side or not k.startswith("test "))]
    found = [f for r in results for f in r["found"]]
    lines += ["", "causes, with examples from different projects"]
    by = collections.defaultdict(list)
    for f in found:
        by[f["category"]].append(f)
    for category, fs in sorted(by.items(), key=lambda x: -len(x[1])):
        lines.append(f"\n## {len(fs)}  {category}  (bugs {len({f['bug'] for f in fs})})")
        seen = collections.Counter()
        for f in fs:
            p = f["bug"].split("-")[0]
            if not seen[p] and len(seen) < 6:
                seen[p] += 1
                lines.append(json.dumps({k: v for k, v in f.items() if k != "category"}))
    text = "\n".join(lines)
    (out / "summary.txt").write_text(text + "\n")
    import gzip
    with gzip.open(out / "found.jsonl.gz", "wt") as h:
        h.writelines(json.dumps(f) + "\n" for f in found)
    print(text)


if __name__ == "__main__":
    command, out, *a = sys.argv[1:]
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    {"dump": lambda: dump(out, a[0], a[1:]), "local": lambda: local(out, a[0], a[1:]), "compare": lambda: compare(out, a[0], a[1:]),
     "table": lambda: table(out), "defects": lambda: defects(out)}[command]()
