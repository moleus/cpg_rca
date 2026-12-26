#!/usr/bin/env python3
"""Check the graph with random programs whose right answer comes from a run. The rules are in RULES.md.

fuzz.py run FROM TO [off=B1,B2] [out=FILE] [seconds=N]   check the programs with these seeds, one line of JSON for each
fuzz.py replay KEPT [out=FILE]                           check another graph (FUZZ_FLOW=folder) with the answers that run kept with keep=FILE
fuzz.py summary FOLDER [even|odd]                        rates with 95 % bounds and the precision; even or odd: only these machines
fuzz.py show SEED [off=...] [probed]                     print one program
"""

import base64
import gzip
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
import traceback
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLOW = Path(os.environ.get("FUZZ_FLOW", HERE.parent))                 # another copy of the graph code, for the check of the fuzzer itself
sys.path[:0] = [str(HERE), str(FLOW), str(FLOW.parent / "scale")]

import flowfacts
import gen
import more                                                             # noqa: F401  more constructs for gen
import javafacts
import prune
import shrink
from flowgraph import FlowGraph
from javafacts import M_END, M_NAME, M_START
from snapshot import Snapshot

MARK = re.compile(r"zz\.P\.(?:[ijzscdo]|on)\((\d+)")
ENTER = re.compile(r"zz\.P\.(?:enter|init)\((\d+)")
CLAIMED = ("value", "throw")
HOOKS = {"readObject", "writeObject", "readResolve", "writeReplace", "readExternal", "writeExternal"}
CONTRACT = {"compareTo", "compare", "equals", "hashCode", "toString", "hasNext", "next", "iterator", "run", "close", "apply", "accept", "get", "test"}


def b64(s):
    return base64.b64encode(s.encode()).decode() or "="


class Server:
    """The Java process that compiles and runs programs."""

    def __init__(self):
        self.folder = os.environ.get("FUZZ_CLASSES") or tempfile.mkdtemp()
        if not (Path(self.folder) / "Runner.class").exists():
            subprocess.run(["javac", "-d", self.folder, str(HERE / "Runner.java"), str(HERE / "zz/P.java")], check=True)
        self.p = None

    def ask(self, main, plain, probed, plan, bases=8):
        if self.p is None or self.p.poll() is not None:
            self.p = subprocess.Popen(["java", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-Xmx700m", "-Xshare:auto", "-cp", self.folder, "Runner"],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="ascii")
        blob = lambda files: b64("\1".join(p + "\0" + s for p, s in files.items()))
        self.p.stdin.write(" ".join((b64(main), blob(plain), blob(probed), b64(";".join(",".join(map(str, g)) for g in plan)), str(bases))) + "\n")
        self.p.stdin.flush()
        line = self.p.stdout.readline().split()
        if not line:
            self.p.kill()
            self.p = None
            return "DEAD", []
        return line[0], [base64.b64decode(x).decode() if x != "=" else "" for x in line[1:]]


class Program:
    """A program in its two forms, with the graph of the plain one."""

    def __init__(self, probed):
        self.probed = probed
        self.plain = {p: gen.plain(s) for p, s in probed.items()}
        read = [javafacts.parse(s.encode()) for s in self.plain.values()]
        self.snap = Snapshot(list(zip(self.plain, read)))
        self.snap.build(False)
        # safe() is what the measured pipeline calls: it gives no facts for a file without methods (program 671)
        self.graph = FlowGraph(self.snap, [flowfacts.safe(s.encode(), len(a[3])) if hasattr(flowfacts, "safe") else flowfacts.parse(s.encode()) for s, a in zip(self.plain.values(), read)])
        self.main = next(p for p, s in self.plain.items() if "void main(String[] args)" in s)[:-5].replace("/", ".")
        self.owner, self.log = {}, None
        for m in sorted(range(self.snap.n), key=lambda m: (self.snap.m(m)[M_START], -self.snap.m(m)[M_END])):
            for line in range(self.snap.m(m)[M_START], self.snap.m(m)[M_END] + 1):
                self.owner[self.snap.path(m), line] = m
        self.marks, self.enters, self.at = defaultdict(list), {}, {}
        bodies = set()                                  # methods with a probe of their own, the others are field initializers
        for p, s in probed.items():
            for i, line in enumerate(s.split("\n"), 1):
                m = self.owner.get((p, i))
                for k in MARK.findall(line):
                    self.at[int(k)] = p, i
                    self.marks[m if m is not None else (p, i)].append(int(k))
                for k in ENTER.findall(line):
                    if m is not None:
                        self.enters[int(k)] = m
                if "zz.P.enter(" in line and m is not None:
                    bodies.add(m)
                if "// LOG" in line:
                    self.log = m, i
        self.observable = bodies              # only a method with a probe of its own can be known not to have run, as with a log line

    def name(self, m):
        return self.snap.type_facts(self.snap.m_type[m])[0] + "." + self.snap.m(m)[M_NAME] if not isinstance(m, tuple) else "%s:%d" % m

    def group(self, m):
        """What kind of method pruning keeps or removes: for the precision."""
        name, first = self.snap.m(m)[M_NAME], self.plain[self.snap.path(m)].split("\n")[self.snap.m(m)[M_START] - 1:][:2]
        head = first[1] if first[0].strip() == "@Override" and len(first) > 1 else first[0]
        return ("serialization" if name in HOOKS else "initializer" if name == "<clinit>" else "constructor" if name == "<init>" else "contract" if name in CONTRACT
                else "private" if re.search(r"\bprivate\b", head) else "public" if re.search(r"\bpublic\b", head) else "package")

    def field_held(self, place):
        """A mark in the initializer of a field that has no method in the graph."""
        line = self.plain[place[0]].split("\n")[place[1] - 1]
        return any(re.search(r"\b%s\b" % re.escape(x), line) and self.snap.files[self.snap.types[t][0]][0] == place[0] for t, x in self.graph.fields)

    def slice(self, **more):
        cost = self.graph.slice([(self.log[0], self.log[1], True, 0.0)], **more)
        return {g for g in self.marks if (self.field_held(g) if isinstance(g, tuple) else g in cost)} | set(cost)


def check(q, server, seed=0):
    """What the run says about the program, and where the graph disagrees."""
    groups = list(q.marks.values())
    status, answer = server.ask(q.main, q.plain, q.probed, groups)
    if status != "OK":
        return {"status": status, "methods": q.snap.n, "files": len(q.plain), "why": answer[0][:600] if answer else ""}
    q.answer = groups, answer
    return judge(q, groups, answer, seed)


def judge(q, plan, answer, seed):
    """plan: the marks of every group; answer: what the runner said about them."""
    r = random.Random(seed)
    base, found, ran = answer
    out = {"status": "OK", "methods": q.snap.n, "files": len(q.plain)}
    owner = {k: g for g, ks in q.marks.items() for k in ks}
    groups = [owner[ks[0]] for ks in plan]
    got = q.slice()
    out["text"], kinds, lost, extra = base, Counter(), [], Counter()
    decoys = [m for m in range(q.snap.n) if q.name(m).startswith("Decoy")]       # called for nothing: a slice with one of them is too large
    out["decoys"], out["extra_decoys"] = len(decoys), sorted(q.name(m) for m in decoys if m in got)
    sets = [(who, {q.enters[int(k)] for k in ks.split(",") if k and int(k) in q.enters}) for who, ks in (x.split("=") for x in ran.split(";") if x)]
    alive = set().union(*[x for _, x in sets])
    for g, x in zip(groups, found.split(";")):
        if x == "-":
            where = "ran" if g in alive or isinstance(g, tuple) else "other"
            extra[where] += 1
            extra[where + " in slice"] += g in got
            continue
        mark, way, kind, from_, from_way, text = x.split(":")
        kinds[kind] += 1
        if g not in got:
            lost.append({"mark": int(mark), "way": int(way), "from": [int(from_), int(from_way)], "kind": kind, "at": "%s:%d" % q.at[int(mark)], "method": q.name(g),
                         "text": base64.b64decode(text).decode(errors="replace")[:200]})
    if any(x["kind"] in CLAIMED for x in lost):
        far = q.slice(limit=1e9, budget=10 ** 9)
        for x in lost:
            p, i = x["at"].rsplit(":", 1)
            x["far"] = q.owner.get((p, int(i)), (p, int(i))) in far
    main = next(m for m in range(q.snap.n) if q.snap.m(m)[M_NAME] == "main" and q.snap.path(m)[:-5].replace("/", ".") == q.main)
    q.dead, checks, kept = [], 0, []
    groups_kept, groups_idle, groups_never = Counter(), Counter(), Counter()
    for who, live in sets:
        rest = [m for m in range(q.snap.n) if m not in live and m in q.observable]
        logged = set(r.sample(range(q.snap.n), max(1, q.snap.n // 10)))
        for how, absent in (("none", ()), ("tenth", [m for m in rest if m in logged]), ("all", rest)):
            left = prune.possible(q.graph, [main], absent)
            checks += len(live)
            q.dead += [{"run": who, "absent": how, "method": q.name(m), "at": "%s:%d" % (q.snap.path(m), q.snap.m(m)[M_START]),
                        "id": next(k for k, x in q.enters.items() if x == m)} for m in live - set(left)]
            if who == "-1:0":
                kept.append(len(left))
                if how == "none":
                    for m in left:
                        groups_kept[q.group(m)] += 1
                        groups_idle[q.group(m)] += m not in live
                        groups_never[q.group(m)] += m not in alive
    out.update(kinds=dict(kinds), lost=lost, extra=dict(extra), dead=q.dead[:40], dead_count=len(q.dead), prune_checks=checks, prune_runs=len(sets), kept_groups=dict(groups_kept), idle_groups=dict(groups_idle), never_groups=dict(groups_never), ran=len(sets[0][1]), ran_somewhere=len(alive), kept=kept,
               slice=len({g for g in got if not isinstance(g, tuple)}))
    return out


def errors_of(q, row):
    """The errors of a program as shrink.py takes them, one for every method."""
    out = [{"what": "lost", "mark": x["mark"], "from": x["from"], "method": x["method"]} for x in row.get("lost", ()) if x["kind"] in CLAIMED and not x.get("far")]
    for x in row.get("dead", ()):
        out.append({"what": "dead", "id": x["id"], "from": list(map(int, x["run"].split(":"))), "method": x["method"],
                    "absent": "none" if x["absent"] == "none" else "all"})         # what a tenth removes, all absent lines remove too
    out += [{"what": "extra", "method": x, "from": [-1, 0]} for x in row.get("extra_decoys", ())[:1]]
    best = {}
    for x in out:                                                   # an error that needs no absent line says more
        k = x["what"], x["method"]
        if k not in best or x.get("absent") == "none":
            best[k] = x
    return list(best.values())


def shrink_all(rows, server, seconds, out, each=120):
    """Reduce the errors of the smallest programs first."""
    until = time.time() + seconds
    for row in sorted(rows, key=lambda r: r["methods"]):
        for e in row["errors"][:3]:
            if time.time() > until:
                return
            started = time.time()
            s = shrink.Shrinker(gen.program(row["seed"], row["off"])[0], e, server, Program, min(until, started + each))
            small = s.run()
            out.write(json.dumps({"seed": row["seed"], "off": row["off"], "error": e, "small": small, "shape": shrink.shape(small) if small else None,
                                  "asked": s.asked, "seconds": round(time.time() - started, 1)}) + "\n")
            out.flush()


def options(args):
    return dict(x.split("=", 1) for x in args if "=" in x), [x for x in args if "=" not in x]


def run(first, last, opts):
    off = tuple(x for x in opts.get("off", "").split(",") if x)
    server, total, failed, until = Server(), Counter(), [], time.time() + float(opts.get("seconds", 1e9))
    out = open(opts["out"], "a") if "out" in opts else sys.stdout
    kept = gzip.open(opts["keep"], "wt") if "keep" in opts else None
    for seed in range(first, last):
        if time.time() > until:
            break
        row = {"seed": seed, "off": off}
        try:
            files, used = gen.program(seed, off)
        except Exception as e:                             # a defect of the generator, not of the graph
            total["generator " + type(e).__name__] += 1
            continue
        try:
            q = Program(files)
            row.update(check(q, server, seed), used=sorted(used))
            if kept and row["status"] == "OK" and total["OK"] < int(opts.get("keepmost", 1500)):
                kept.write(json.dumps({"seed": seed, "off": off, "files": files, "plan": q.answer[0], "answer": q.answer[1]}) + "\n")
            row["errors"] = errors_of(q, row)
            if row["errors"]:
                failed.append(row)
        except Exception:
            row.update(status="CRASH", why=traceback.format_exc()[-1500:])
        total[row["status"]] += 1
        for k, v in row.get("kinds", {}).items():
            total["dependences " + k] += v
        for x in row.get("lost", ()):
            total["lost " + x["kind"]] += 1
        total["programs with errors"] += any(x["kind"] in CLAIMED for x in row.get("lost", ()))
        total["pruned by mistake"] += bool(row.get("dead"))
        total["prune checks"] += row.get("prune_checks", 0)
        total["decoys"] += row.get("decoys", 0)
        total["decoys in slice"] += len(row.get("extra_decoys", ()))
        for k, v in row.get("extra", {}).items():
            total["no influence, " + k] += v
        for word in ("kept", "idle", "never"):
            for k, v in row.get(word + "_groups", {}).items():
                total["%s: %s" % (word, k)] += v
        out.write(json.dumps(row) + "\n")
        out.flush()
    if kept:
        kept.close()
    print(json.dumps(total, indent=1), file=sys.stderr, flush=True)
    if "shrink" in opts:
        shrink_all(failed, server, float(opts["shrink"]), out)


def replay(path, opts):
    """Check another version of the graph against answers that are already known, without Java. One line for a program: the methods in the slice, the methods that
    pruning keeps, the errors."""
    out = open(opts["out"], "w") if "out" in opts else sys.stdout
    until = time.time() + float(opts.get("seconds", 1e9))
    for count, line in enumerate(gzip.open(path, "rt")):
        if time.time() > until or count >= int(opts.get("most", 10 ** 9)):
            break
        x = json.loads(line)
        try:
            q = Program(x["files"])
            row = judge(q, x["plan"], x["answer"], x["seed"])
            if "full" in opts:                             # the row that summary reads, for the rates of another graph on the same programs
                out.write(json.dumps({**row, "seed": x["seed"]}) + "\n")
                continue
            main_ = next(m for m in range(q.snap.n) if q.snap.m(m)[M_NAME] == "main")
            row = {"seed": x["seed"], "lost": sorted({y["method"] + "@" + y["at"] for y in row["lost"] if y["kind"] in CLAIMED}), "dead": sorted({y["method"] + "@" + y["at"] for y in row["dead"]}),
                   "slice": sorted(map(q.name, q.slice())), "possible": sorted(map(q.name, prune.possible(q.graph, [main_], ()))), "kinds": row["kinds"]}
        except Exception:
            row = {"seed": x["seed"], "crash": traceback.format_exc()[-600:], "status": "CRASH", "why": traceback.format_exc()[-600:]}
        out.write(json.dumps(row) + "\n")


def summary(folder, which=""):
    from scipy.stats import chi2
    bound = lambda k, n: "%d of %d = %.4f %%, 95 %% bound %.4f %%" % (k, n, 100 * k / max(n, 1), 100 * chi2.ppf(0.95, 2 * k + 2) / 2 / max(n, 1))
    status, kinds, lost, extra, why = Counter(), Counter(), Counter(), Counter(), Counter()
    groups, sizes, bad, dead, checks = {w: Counter() for w in ("kept", "idle", "never")}, Counter(), 0, 0, 0
    dead_checks, kept = 0, [0, 0, 0]
    decoys, decoys_in, decoy_programs = 0, 0, 0
    for f in sorted(Path(folder).rglob("*.jsonl")):
        m = re.fullmatch(r"(\d+)-\d+\.jsonl", f.name)
        if not m or which and int(m.group(1)) % 2 != (which == "odd"):
            continue
        for row in map(json.loads, open(f)):
            if "shape" in row:
                continue
            status[row["status"]] += 1
            if row["status"] != "OK":
                why[row["status"] + " " + re.sub(r"\d+", "", row.get("why", "").strip().split("\n")[-1 if row["status"] == "CRASH" else 0].split(": ", 1)[-1])[:80]] += 1
                continue
            kinds.update(row["kinds"])
            decoys += row.get("decoys", 0)
            decoys_in += len(row.get("extra_decoys", ()))
            decoy_programs += bool(row.get("extra_decoys"))
            lost.update(x["kind"] for x in row["lost"])
            bad += any(x["kind"] in CLAIMED for x in row["lost"])
            dead += bool(row["dead"])
            dead_checks += row.get("dead_count", len(row["dead"]))
            checks += row["prune_checks"]
            extra.update(row["extra"])
            sizes.update(methods=row["methods"], ran=row["ran"])
            for w in groups:
                groups[w].update(row[w + "_groups"])
            kept = [a + b for a, b in zip(kept, row["kept"])]
    print("programs", dict(status), "methods", sizes["methods"], "ran", sizes["ran"])
    for k in ("value", "throw", "caught", "implicit", "hang"):
        print("dependences %-9s lost %s" % (k, bound(lost[k], kinds[k])))
    print("programs with a lost value or throw:", bound(bad, status["OK"]))
    print("programs where pruning removed a method that ran:", bound(dead, status["OK"]))
    print("checks of a method that ran, removed:", bound(dead_checks, checks))
    print("methods that have no way to the line, in the slice:", bound(decoys_in, decoys), "; programs:", bound(decoy_programs, status["OK"]))
    print("methods without influence in the slice: ran %.1f %% of %d, did not run %.1f %% of %d" % (
        100 * extra["ran in slice"] / max(extra["ran"], 1), extra["ran"], 100 * extra["other in slice"] / max(extra["other"], 1), extra["other"]))
    print("kept methods that did not run: no absent lines %.1f %%, a tenth of the methods has a line %.1f %%, every method %.1f %%" % tuple(100 * (1 - sizes["ran"] / max(k, 1)) for k in kept))
    for k, n in groups["kept"].most_common():
        print("  %-14s kept %7d, did not run %5.1f %%, not in a changed run either %5.1f %%" % (k, n, 100 * groups["idle"][k] / n, 100 * groups["never"][k] / n))
    print(why.most_common(12))


def main():
    opts, args = options(sys.argv[2:])
    sys.setrecursionlimit(5000)
    if sys.argv[1] == "run":
        run(int(args[0]), int(args[1]), opts)
    elif sys.argv[1] == "replay":
        replay(args[0], opts)
    elif sys.argv[1] == "summary":
        summary(*args)
    elif sys.argv[1] == "show":
        files, used = gen.program(int(args[0]), tuple(x for x in opts.get("off", "").split(",") if x))
        for p, s in files.items():
            print("// ====", p)
            print("\n".join("%4d  %s" % (i, x) for i, x in enumerate((s if "probed" in args else gen.plain(s)).split("\n"), 1)))
        print("//", sorted(used))


if __name__ == "__main__":
    main()
