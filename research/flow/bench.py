"""Quick loop for work on the graph. A small server keeps the libraries loaded; every request is answered by a fork that imports the graph code
again, so an edit is tested without a restart. Parsed files are kept on disk, one per source file and version of the parser.

python bench.py serve FIXTURES.zip ... [--max-size BYTES]     start the server
python bench.py cases [prefix ...]      conformance programs
python bench.py bug NAME ...            one bug in detail: place of the cause, the path to it, lost calls
python bench.py calls [NAME ...]        real calls that the graph does not have, with the line of code (default: the bugs in CALLS.txt)
python bench.py quick                   the bugs of QUICK.txt: one small bug per project and every bug that was once a defect of the graph
python bench.py misses                  only the bugs whose cause was not reached in the last full run
python bench.py all [PROJECT ...]       every loaded bug: summary and what changed since the last full run
python bench.py batch OUT.json FIXTURES.zip ...     without a server: study every bug and store the records
"""

import collections
import gc
import glob
import hashlib
import io
import json
import os
import pickle
import re
import resource
import signal
import socket
import sys
import threading
import time
import traceback
import types
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale")]
STATE = Path(os.environ.get("BENCH_STATE", "/tmp/flowbench"))
SOCK = str(STATE / "sock")
PARSERS = [HERE / "flowfacts.py", HERE.parent / "scale/javafacts.py"]
CODE = ("jdk", "jdktyping", "prune", "check_cases", "flowgraph", "snapshot", "flowfacts", "javafacts")
FAR = 99
VIEW = os.environ.get("BENCH_VIEW") or "stack"     # what is known about the failure: "stack" all frames of the stack trace, "line" only the line that reported it


def parser_version():
    return hashlib.sha1(b"".join(p.read_bytes() for p in PARSERS)).hexdigest()[:12]


def parse_file(data):
    import flowfacts
    import javafacts
    try:
        f = javafacts.parse_file(data)
        a = f.package, f.imports, f.types, f.methods
    except (RecursionError, AttributeError, IndexError, TypeError):
        f, a = None, ("", [], [], [])
    return a, flowfacts.safe(data, len(a[3]), f)


class Store:
    """Index of the packed bugs; sources and parsed files are read when a bug needs them."""

    def __init__(self, paths, limit):
        self.bugs, self.limit = {}, limit
        self.where, self.open = {}, {}
        for p in paths:
            z = zipfile.ZipFile(p)
            for n in z.namelist():
                if n.startswith("blobs/"):
                    self.where[n[6:]] = p
                else:
                    self.bugs[n[5:-5]] = p, z.getinfo(n).file_size

    @classmethod
    def like(cls, other):
        new = cls([], other.limit)
        new.where, new.bugs = other.where, other.bugs
        return new

    def bug(self, name):
        with zipfile.ZipFile(self.bugs[name][0]) as z:
            return json.loads(z.read(f"bugs/{name}.json"))

    def source(self, sha):
        """Every process opens the archives itself: a fork shares the file position."""
        key = os.getpid(), self.where[sha]
        if key not in self.open:
            self.open[key] = zipfile.ZipFile(key[1])
        return self.open[key].read("blobs/" + sha)

    def facts(self, sha):
        file = STATE / "parsed" / self.version / sha
        if file.exists():
            return pickle.loads(file.read_bytes())
        got = parse_file(self.source(sha))
        temporary = file.with_name(f"{sha}.{os.getpid()}")
        temporary.write_bytes(pickle.dumps(got, 5))
        temporary.replace(file)
        return got

    def fresh(self):
        self.version = parser_version()
        (STATE / "parsed" / self.version).mkdir(parents=True, exist_ok=True)


class Happened:
    """Calls seen in the run. The record has no calls from or to the code of the test, and a method that ran out of memory is not in it although
    the failing line is there; these calls all count as possible."""

    def __init__(self, links, snap, unseen=()):
        self.links, self.snap, self.unseen = links, snap, unseen

    def __contains__(self, pair):
        return pair in self.links or pair[1] in self.unseen or any(self.snap.path(m).startswith("T/") for m in pair)


def opened(store, name):
    """One bug with its graph: methods as numbers, the observed places, the truth, what ran."""
    from flowgraph import FlowGraph, starts_of
    from javafacts import F_ABSTRACT, F_FIELD, M_FLAGS, M_NAME, M_START
    from snapshot import Snapshot
    x = types.SimpleNamespace(b=store.bug(name), t0=time.time())
    b = x.b
    x.text = lambda fi: store.source(b["files"][fi][1])
    facts = [store.facts(s) for _, s in b["files"]]
    built = time.time()
    x.snap = snap = Snapshot([(p, f[0]) for (p, _), f in zip(b["files"], facts)])
    snap.build(False)
    x.graph = graph = FlowGraph(snap, [f[1] for f in facts])
    x.built = time.time() - built
    x.label = lambda m: snap.type_facts(snap.m_type[m])[0] + "." + snap.m(m)[M_NAME]
    ids = {(snap.path(m), snap.m(m)[M_START], snap.m(m)[M_NAME]): m for m in range(snap.n)}
    x.tests = {m for m in range(snap.n) if snap.path(m).startswith("T/")}
    x.parts = {p for ps in graph.implicit.values() for p in ps}
    x.barred, x.homes, x.seen, x.ran, x.real, skip = set(), set(), set(), set(), set(), set()
    if "stack" in b:
        here = [ids.get(tuple(k), -1) for k in b["methods"]]
        x.truth, x.ran = {here[t] for t in b["truth"]} - {-1}, {here[k] for k in b["ran"]} - {-1}
        x.real = {(here[u], here[v]) for u, v in b["edges"] if here[u] >= 0 and here[v] >= 0 and here[u] != here[v]}
        x.starts, x.known, top = [], {}, True
        for block in b["stack"]:
            before = None
            for cls, method, line in block:
                mid = snap.find_frame(cls, method, line)
                if mid < 0:
                    continue
                x.starts.append((mid, line, top, 0.0 if top else min(0.2 * len(x.starts), 3)))
                top = False
                if before is not None:
                    x.known.setdefault(before[0], (mid, line, before[1]))
                before = (mid, snap.m(mid)[M_NAME])
                x.seen.add(mid)
        if not x.starts:
            cls, method = b["trigger"]
            for m in range(snap.n):
                if snap.m(m)[M_NAME] == method and snap.path(m) == "T/" + cls.replace(".", "/") + ".java":
                    x.starts.append((m, 0, True, 0.0))
                    x.seen.add(m)
        if VIEW == "line" and x.starts:
            x.starts, x.known = [(*x.starts[0][:2], True, 0.0)], {}
            x.seen = {x.starts[0][0]}
        x.homes = {snap.path(m) for m in x.seen}
        test = snap.type_id.get(b["trigger"][0], -1)
        x.homes |= {snap.files[snap.types[t][0]][0] for t in (graph.line(test) if test >= 0 else ())}
        x.barred = {m for m in x.tests if snap.path(m) not in x.homes}
    else:
        import features
        case = features.Case(snap, [s for _, s in b["files"]], features.FileCache(), b["observed"], "", None)
        x.starts, x.known = starts_of(case.frames(), case.emitters())
        x.truth = {ids.get(tuple(k), -1) for k in b["truth"]} - {-1}
        skip = {s[0] for s in x.starts}
    x.hard = not x.truth & (x.seen | skip)
    x.roots, x.others = entered(x, b.get("trigger"))
    x.good = {m for m in range(snap.n) if m not in x.tests and not snap.m(m)[M_FLAGS] & (F_ABSTRACT | F_FIELD)} - skip
    return x


TEST = re.compile(r"@(?:[\w.]+\.)?(?:Test|Theory|ParameterizedTest|RepeatedTest|TestFactory|TestTemplate)\b")


def entered(x, trigger):
    """Where the failing run enters the project: the files of the failing test without its other tests, because the framework runs only the one that failed.
    Returns (entry points, other tests that no method calls)."""
    from javafacts import M_END, M_NAME, M_PARAMS, M_START
    snap, texts = x.snap, {}
    homes = [m for m in range(snap.n) if snap.path(m) in x.homes]
    name = trigger[1].split("[")[0] if trigger else ""
    if not any(snap.m(m)[M_NAME] == name for m in homes):
        return homes, set()

    def is_test(m):
        fi = snap.m_file[m]
        if fi not in texts:
            texts[fi] = x.text(fi).decode("utf8", "replace").split("\n")
        text = "\n".join(texts[fi][snap.m(m)[M_START] - 1:snap.m(m)[M_END]])
        head = re.split(rf"\b{re.escape(snap.m(m)[M_NAME])}\s*\(", text, maxsplit=1)[0]      # the annotations and the return type
        return snap.m(m)[M_NAME].startswith("test") and not snap.m(m)[M_PARAMS] or bool(TEST.search(head))
    others = {m for m in homes if snap.m(m)[M_NAME] != name and snap.path(m).startswith("T/") and is_test(m)}
    return [m for m in homes if m not in others], {m for m in others if not x.graph.callers.get(m)}


def lines(x, share):
    """Log lines of the failing run when `share` % of the methods write one: (methods with a line, methods whose line is absent). The real run gives the lines."""
    import zlib
    from javafacts import F_CLINIT, M_FLAGS
    logged = {m for m in x.good if not x.snap.m(m)[M_FLAGS] & F_CLINIT       # the record has no static blocks
              and zlib.crc32(f"{x.label(m)}/{len(x.snap.m(m)[2])}".encode()) % 100 < share}
    return logged & x.ran, logged - x.ran


def pruned(x, share):
    """Methods that stay when the log lines of the failing run are known."""
    import prune
    present, absent = lines(x, share)
    return prune.possible(x.graph, x.roots, absent | x.others, present) & x.good


def way(x, targets):
    """The path of the last walk to the nearest of the targets: (steps from method to method, does it go through a field that another method wrote), None without a path."""
    ends = [n for n in x.graph.best if n[0] not in "FHGKP" and n[1] in targets]
    if not ends:
        return None
    nodes = x.graph.why(min(ends, key=lambda n: x.graph.best[n]))
    ms = [n[1] for n in nodes if n[0] not in "FHGKP"]
    return sum(a != b for a, b in zip(ms, ms[1:])), any(n[0] == "F" for n in nodes)


def study(store, name, detail=False, quick=False):
    """The walk of one bug. Returns a small record; with detail also a text. quick leaves out the walks inside the executed methods."""
    from javafacts import M_START
    x = opened(store, name)
    b, snap, graph, label, truth, ran, real, seen = x.b, x.snap, x.graph, x.label, x.truth, x.ran, x.real, x.seen
    starts, known, barred, tests, parts, good, t0 = x.starts, x.known, x.barred, x.tests, x.parts, x.good, x.t0
    cuts, ranks, gone = {}, {}, set()
    out = io.StringIO()
    cost = graph.slice(starts, known, barred=barred)
    path = way(x, truth)
    absent = sorted((u, v) for u, v in real if not graph.can_call(u, v))
    lost = [(u, v) for u, v in absent if not through_test(x, u, v)]
    silent = graph.silent()
    inner = {}
    if ran and not quick:
        inner = {m: c for m, c in graph.slice(starts, known, barred=barred, only=ran | seen | tests).items() if m in good and m in ran}
    inner_order = sorted((c, m) for m, c in inner.items())
    track = {}
    if ran and not quick:
        links = real | {(c, p) for c, ps in graph.implicit.items() for p in ps} | {(p, v) for c, ps in graph.implicit.items() for u, v in real if u == c for p in ps}
        track = {m: c for m, c in graph.slice(starts, known, barred=barred, only=ran | seen | tests | parts, real=Happened(links, snap, seen - ran)).items() if m in good and m in ran}
    if ran:
        graph.real = None
        for share in (10, 30) if quick else (0, 3, 10, 30, 100):
            kept = pruned(x, share)
            cuts[str(share)] = (len(kept), bool(truth & kept), len(ran & good - kept))
            gone |= ran & good - kept
            if share in (10, 30):
                part = graph.slice(starts, known, barred=barred, only=kept | seen | tests | parts)
                inside = sorted([(c, m) for m, c in part.items() if m in kept] + [(c + 1, m) for m, c in graph.silent().items() if m in kept and m not in part])
                ranks[str(share)] = (next((i + 1 for i, (c, m) in enumerate(inside) if m in truth), 0), len(inside))
    track_order = sorted((c, m) for m, c in track.items())
    order = sorted((c, m) for m, c in cost.items() if m in good)
    place = lambda allowed: next((i + 1 for i, (c, m) in enumerate(x for x in order if x[1] in allowed) if m in truth), 0)
    r = {"name": name, "place": place(good), "size": len(order), "ran": len(ran & good), "ran_place": place(ran), "ran_size": sum(1 for _, m in order if m in ran),
         "in_place": next((i + 1 for i, (c, m) in enumerate(inner_order) if m in truth), 0), "in_size": len(inner), "track_place": next((i + 1 for i, (c, m) in enumerate(track_order) if m in truth), 0), "track_size": len(track), "cost": round(min([cost[t] for t in truth if t in cost], default=0), 1),
         "sizes": [sum(1 for c, _ in order if c <= q) for q in (3, 6, 9, 12)],
         "n": len(good), "cuts": cuts, "ranks": ranks, "gone": [label(m) + "<-" + ",".join(label(u) for u, v in real if v == m)[:200] for m in gone][:10],
         "silent": round(min([silent[t] for t in truth if t in silent], default=0), 1), "ran_truth": bool(truth & ran), "edges": len(real), "explained": len(absent) - len(lost), "lost": [label(u) + " -> " + label(v) for u, v in lost],
         "hard": x.hard, "built": round(x.built, 2), "path": path, "production": bool(starts) and starts[0][0] not in tests, "other_file": not {snap.path(m) for m in truth} & {snap.path(s[0]) for s in starts[:1]},
         "starts": len(starts), "seconds": round(time.time() - t0, 2)}
    if detail:
        print(json.dumps(r | {"lost": len(lost)}), file=out)
        print("starts", [f"{label(m)}:{line}" for m, line, *_ in starts[:8]], file=out)
        print("cause ", [f"{label(t)} {snap.path(t)}:{snap.m(t)[M_START]} cost {cost.get(t, FAR):.1f}{'' if t in ran or not ran else ' NOT EXECUTED'}" for t in truth], file=out)
        show = lambda x: x[0] + ":" + (str(x[1]) if x[0] in "HGKP" else snap.type_facts(x[1][0])[0] + "." + x[1][1] if x[0] == "F" else label(x[1]) + "".join("/" + str(y) for y in x[2:]))
        for t in truth:
            nodes = [x for x in graph.best if x[0] not in "FHGKP" and x[1] == t]
            if nodes:
                print("path  ", " < ".join(show(x) for x in graph.why(min(nodes, key=lambda x: graph.best[x]))), file=out)
            elif ran:
                print("called by", [label(u) + ("" if graph.can_call(u, v) else " LOST") + ("" if u in cost else " (not in the slice)") for u, v in real if v == t][:8], file=out)
        print("first ", [f"{label(m)} {c:.1f}" for c, m in order[:14]], file=out)
        print("lost calls", collections.Counter(r["lost"]).most_common(12), file=out)
    return r, out.getvalue()


def calls(store, name):
    """Stage one: which real calls are missing in the graph, and what the graph knows about the place. Returns [(caller -> callee, explanation)] and counts."""
    from javafacts import M_NAME, M_START
    x = opened(store, name)
    b, snap, graph, label, real = x.b, x.snap, x.graph, x.label, x.real
    sha = dict(b["files"])
    out = []
    for u, v in sorted(real):
        if graph.can_call(u, v) or through_test(x, u, v):
            continue
        want = snap.m(v)[M_NAME]
        text = store.source(sha[snap.path(u)]).decode("utf8", "replace").split("\n")
        places = []
        for m in [u] + graph.implicit.get(u, []):
            for i, c in graph.facts(m).calls.items():
                if c.name == want and (want != "<init>" or c.where[2:].split(".")[-1] in label(v) or c.where in ("", "^")):
                    places.append(f"{c.line}: {text[c.line - 1].strip()[:110]}   [on {c.where or 'this'} = {graph.typed(m, c.where)[0] if c.where else ''}; found {[label(t) for t in graph.targets(m, i)][:3]}]")
        out.append((label(u) + f" -> {label(v)}({', '.join(snap.m(v)[2])})", places[:2] or [f"no such call in the text of the caller, {snap.path(u)}:{snap.m(u)[M_START]}; the callee is {snap.path(v)}:{snap.m(v)[M_START]}"]))
    return name, len(real), out


def through_test(x, u, v):
    """Reasons why the record has a call that nobody wrote. The record skips the methods of the test, so u -> test code -> v is written as u -> v. A constructor
    that throws stays on top of the recorded stack, and the next calls of the test are written as its calls. Classes that the recorder left out are skipped as the test is, and so is
    a body that is not among the sources."""
    from javafacts import F_ABSTRACT, M_CALLS, M_FLAGS, M_NAME
    import prune
    graph, snap = x.graph, x.snap
    if "shown" not in vars(x):
        x.shown = {snap.m_type[m] for m in x.ran}
    if any(ts and all(snap.m(t)[M_FLAGS] & F_ABSTRACT for t in ts) for ts in snap.targets_of.get(u, ())):
        return True                                                  # the body is in a class whose source is not in the pack
    if snap.m(u)[M_NAME] == "<init>" and any(graph.can_call(t, v) for t in x.tests if snap.path(t) in x.homes):
        return True

    # the text of the caller has no call with this name, so there was a method in between that the recorder missed
    unwritten = snap.m(v)[M_NAME] not in {c[0] for m in [u] + graph.implicit.get(u, []) for c in snap.m(m)[M_CALLS]}

    def skipped(m):
        direct, groups = prune.callees(graph, m)
        return [y for y in direct | {y for g in groups for y in graph.groups[g]} if y in x.tests or snap.m_type[y] not in x.shown or y not in x.ran and unwritten]
    front, seen = [(y, 1) for y in skipped(u)], set()
    while front:
        m, step = front.pop()
        if m not in seen:
            seen.add(m)
            if graph.can_call(m, v):
                return True
            if step < 4 or m in x.tests:
                front += [(y, step + 1) for y in skipped(m)]
    return False


def stages(rs):
    """The five questions, one line each."""
    ran = [r for r in rs if r["cuts"]]
    n = len(rs)
    lines = [f"2. a path to the cause: {sum(r['place'] > 0 for r in rs)} of {n}, and {sum(r['place'] == 0 and r['silent'] > 0 for r in rs)} more as code that somebody forgot to write; "
             f"none: {' '.join(r['name'] for r in rs if not r['place'] and not r['silent']) or '-'}"]
    if ran:
        there = [r for r in ran if r["ran_truth"]]
        if any(r["track_size"] for r in there):
            broken = [r["name"] for r in there if not r["track_place"]]
            lines.append(f"   along the methods and calls that really happened: {len(there) - len(broken)} of {len(there)}; broken: {' '.join(broken[:30]) or '-'}")
        e, l = sum(r["edges"] for r in ran), sum(len(r["lost"]) for r in ran)
        lines.insert(0, f"1. real calls that the graph has: {e - l} of {e}, lost {l} in {sum(bool(r['lost']) for r in ran)} bugs; "
                        f"{sum(r['explained'] for r in ran)} more are written by the recorder without the method in between")
        mid = lambda xs: sorted(xs)[len(xs) // 2]
        for k in ("10", "30"):
            lines.append(f"3. log lines in {k} % of methods: the cause stays in {sum(r['cuts'][k][1] or not r['ran_truth'] for r in ran)} of {len(ran)}; executed methods removed by mistake {sum(r['cuts'][k][2] for r in ran)} of {sum(r['ran'] for r in ran)}")
            lines.append(f"4.    methods in the project {mid([r['n'] for r in ran])}, after pruning {mid([r['cuts'][k][0] for r in ran])}, on a data path after pruning {mid([r['ranks'][k][1] for r in ran])} (medians)")
            lines.append("5.    the cause among the first 1/3/5/10/30: " + "/".join(str(sum(0 < r["ranks"][k][0] <= q for r in ran)) for q in (1, 3, 5, 10, 30)) + f" of {len(ran)}")
    return lines


def summary(rs, before):
    n = len(rs)
    hits = lambda k: "/".join(str(sum(0 < r[k] <= q for r in rs)) for q in (1, 5, 10, 30, 100))
    med = lambda k: sorted(r[k] for r in rs)[n // 2]
    near = "/".join(f"{sum(0 < r['place'] and r['cost'] <= q for r in rs)} in {sorted(r['sizes'][i] for r in rs)[n // 2]}" for i, q in enumerate((3, 6, 9, 12)))
    lines = [f"distance up to 3/6/9/12 holds the cause of: {near} methods", f"{n} bugs; reached {sum(r['place'] > 0 for r in rs)}, as a forgotten update {sum(r['place'] == 0 and r['silent'] > 0 for r in rs)}; "
             f"cause in the first 1/5/10/30/100: {hits('place')}; median slice {med('size')}"]
    if any(r["ran"] for r in rs):
        e, l = sum(r["edges"] for r in rs), sum(len(r["lost"]) for r in rs)
        lines.append(f"executed only: reached {sum(r['ran_place'] > 0 for r in rs)}, first 1/5/10/30/100: {hits('ran_place')}, median {med('ran_size')} of {med('ran')} executed; "
                     f"walk inside the executed methods: reached {sum(r['in_place'] > 0 for r in rs)}, first 1/5/10/30/100: {hits('in_place')}, median {med('in_size')}; "
                     f"walk along the calls that happened: reached {sum(r['track_place'] > 0 for r in rs)}, first 1/5/10/30/100: {hits('track_place')}, median {med('track_size')}; "
                     f"executed holds the cause {sum(r['ran_truth'] for r in rs)}; real calls {e}, lost {l} ({l / max(e, 1):.1%})")
        total, rs = rs, [r for r in rs if r["cuts"]]
        n = len(rs)
        for k in rs[0]["cuts"]:
            lines.append(f"   log lines in {k:>4s} % of methods: median {sorted(r['cuts'][k][0] for r in rs)[n // 2]} of {med('n')} methods stay, cause stays in {sum(r['cuts'][k][1] for r in rs)}, "
                         f"executed methods removed by mistake {sum(r['cuts'][k][2] for r in rs)} of {sum(r['ran'] for r in rs)}")
        lines.append("   executed but unreachable: " + str(collections.Counter(x for r in rs for x in r["gone"]).most_common(12)))
        for k, v in collections.Counter(x for r in rs for x in set(r["lost"])).most_common(12):
            lines.append(f"   {v:4d} {k}")
        rs = total
    everyone = rs
    miss = [r["name"] for r in rs if not r["place"]]
    lines.append("not reached: " + " ".join(miss))
    if before:
        lines.append("found now: " + " ".join(r["name"] for r in rs if r["place"] and before.get(r["name"], 1) == 0))
        lines.append("LOST NOW: " + " ".join(r["name"] for r in rs if not r["place"] and before.get(r["name"], 0)))
        up = sum(r["place"] and (not before[r["name"]] or r["place"] < before[r["name"]]) for r in rs if r["name"] in before)
        down = sum(bool(before[r["name"]]) and (not r["place"] or r["place"] > before[r["name"]]) for r in rs if r["name"] in before)
        lines.append(f"cause placed higher in {up}, lower in {down}")
    return "\n".join(lines + ["", *stages(everyone)])


def split(items, jobs, work):
    """work(item) for all items in several forks."""
    pipes = []
    for j in range(jobs):
        r, w = os.pipe()
        if not os.fork():
            os.close(r)
            got = []
            for n in items[j::jobs]:
                try:
                    got.append(work(n))
                except Exception:
                    got.append(f"{n}: {traceback.format_exc().strip().splitlines()[-1]}")
                    traceback.print_exc()
            with os.fdopen(w, "wb") as h:
                pickle.dump(got, h)
            os._exit(0)
        os.close(w)
        pipes.append(r)
    out = []
    for r in pipes:
        with os.fdopen(r, "rb") as h:
            out += pickle.load(h)
    broken = [x for x in out if isinstance(x, str)]
    if broken:
        print(f"BROKEN: {len(broken)} of {len(out)} bugs were not studied", *broken[:5], sep="\n   ")
    return [x for x in out if not isinstance(x, str)]


def answer(store, words):
    """Runs in the fork: fresh code, parsed files inherited from the server."""
    for m in CODE:
        sys.modules.pop(m, None)
    store.fresh()
    gc.disable()
    command, args = words[0], words[1:]
    if command == "cases":
        import check_cases
        sys.argv = ["check_cases.py", *args]
        check_cases.main()
        return
    last = STATE / "last.json"
    before = json.loads(last.read_text()) if last.exists() else {}
    if command == "calls":
        names = [n for n, (_, size) in store.bugs.items() if n in args or n.split("-")[0] in args and size <= store.limit] if args else (HERE / "CALLS.txt").read_text().split()
        rs = split(names, min(4, len(names)), lambda n: calls(store, n))
        seen = {}
        for name, _, lost in rs:
            for k, places in lost:
                seen.setdefault(k, (name, places))
        for k, (name, places) in sorted(seen.items(), key=lambda x: x[0]):
            print(f"{k}   ({name})")
            for p in places:
                print("      " + p)
        print(f"{len(names)} bugs, real calls {sum(r[1] for r in rs)}, lost {sum(len(r[2]) for r in rs)}, different {len(seen)}")
        return
    if command == "bug":
        for n in args:
            print(study(store, n, True)[1])
        return
    chosen = set((HERE / "QUICK.txt").read_text().split()) if command == "quick" else ()
    names = [n for n, (_, size) in store.bugs.items() if n in chosen or command == "all" and size <= store.limit and (not args or n.split("-")[0] in args)
             or command == "misses" and before.get(n, 1) == 0]
    jobs = min(int(os.environ.get("BENCH_JOBS", "3")), len(names)) or 1
    rs = split(names, jobs, lambda n: study(store, n, quick=command == "quick")[0])
    print("\n".join(stages(rs)) if command == "quick" else summary(rs, before) if rs else "no bugs")
    if command == "quick":
        print("slowest", sorted(((r["seconds"], r["name"]) for r in rs), reverse=True)[:5])
    if command == "all":
        last.write_text(json.dumps(before | {r["name"]: r["place"] for r in rs}))


def serve(paths, limit):
    import numpy, scipy.sparse, tree_sitter, tree_sitter_java  # noqa: loaded once for every fork
    sys.setrecursionlimit(20000)
    STATE.mkdir(exist_ok=True)
    store = Store(paths, limit)
    print(len(store.bugs), "bugs", flush=True)
    if os.path.exists(SOCK):
        os.unlink(SOCK)
    s = socket.socket(socket.AF_UNIX)
    s.bind(SOCK)
    s.listen(8)
    print("ready", flush=True)
    while True:
        c, _ = s.accept()
        words = json.loads(c.recv(65536))
        if not os.fork():
            if not os.fork():
                t0 = time.time()
                os.setpgrp()
                threading.Thread(target=lambda: c.recv(1) or os.killpg(0, signal.SIGKILL), daemon=True).start()   # the client went away
                os.dup2(c.fileno(), 1)
                os.dup2(c.fileno(), 2)
                try:
                    import bench  # the present text of this file, not the one the server was started with
                    bench.answer(bench.Store.like(store), words)
                except SystemExit:
                    pass
                except BaseException:
                    traceback.print_exc()
                print(f"[{time.time() - t0:.2f} s]", flush=True)
            os._exit(0)
        os.wait()
        c.close()


def batch(out, paths):
    """All bugs of the archives with one process per core."""
    sys.setrecursionlimit(20000)
    store = Store(paths, 10 ** 6)
    store.fresh()
    part, parts = map(int, os.environ.get("BENCH_PART", "0/1").split("/"))
    names = sorted(store.bugs, key=lambda n: store.bugs[n][1])[part::parts]      # by size, so that every part has large bugs and small ones

    def work(n):
        r = study(store, n)[0]
        print(n, r["seconds"], "s", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss >> 10, "MB", flush=True)
        return r
    rs = split(names, int(os.environ.get("BENCH_JOBS") or os.cpu_count()), work)
    Path(out).write_text(json.dumps(rs))
    print(summary(rs, {}) if rs else "no bugs")


def main():
    if sys.argv[1] == "batch":
        return batch(sys.argv[2], sys.argv[3:])
    if sys.argv[1] == "serve":
        limit = int(sys.argv[sys.argv.index("--max-size") + 1]) if "--max-size" in sys.argv else 10 ** 6
        serve([p for a in sys.argv[2:] if a.endswith(".zip") for p in glob.glob(a)], limit)
    s = socket.socket(socket.AF_UNIX)
    s.connect(SOCK)
    s.sendall(json.dumps(sys.argv[1:]).encode())
    while data := s.recv(65536):
        sys.stdout.write(data.decode("utf8", "replace"))
    sys.stdout.flush()


if __name__ == "__main__":
    main()
