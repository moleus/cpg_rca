"""Collect one record per Defects4J bug: source methods, truth, stack traces, static and runtime call graphs."""

import argparse
import collections
import csv
import glob
import gzip
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import javafacts as jf

D4J = Path(os.environ.get("D4J_HOME", "defects4j"))
AGENT = Path(os.environ.get("AGENT_DIR", "agentbuild")).resolve()
ASM_FLAGS = ["--add-exports", "java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED",
             "--add-exports", "java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED"]
FRAME = re.compile(r"^\s*at ([\w.$]+)\.([\w$<>]+)\(([^():]*)(?::(\d+))?\)")


def sh(cmd, timeout, env=None, cwd=None):
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, cwd=cwd, start_new_session=True,
                         text=True, errors="replace")
    try:
        out = p.communicate(timeout=timeout)[0]
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGTERM)
        try:
            out = p.communicate(timeout=90)[0]
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            out = p.communicate()[0]
        return -9, out
    return p.returncode, out


def d4j(args, timeout=900, env=None):
    return sh([str(D4J / "framework/bin/defects4j")] + args, timeout, env)


def export(work, prop):
    fd, path = tempfile.mkstemp()
    os.close(fd)
    code, out = d4j(["export", "-p", prop, "-w", str(work), "-o", path])
    if code:
        raise RuntimeError(f"export {prop}: {out[-2000:]}")
    value = Path(path).read_text().strip()
    os.unlink(path)
    return value


def disambiguate_module(work):
    """Java 9 added java.lang.Module; an explicit import on the same line keeps old sources compiling and line numbers."""
    wildcard = b"import com.fasterxml.jackson.databind.*;"
    for path in work.rglob("*.java"):
        text = path.read_bytes()
        if wildcard in text and re.search(rb"\bModule\b", text) and b"import com.fasterxml.jackson.databind.Module;" not in text:
            path.write_bytes(text.replace(wildcard, wildcard + b" import com.fasterxml.jackson.databind.Module;", 1))


def keep_line_numbers(work):
    """Some build files compile without debug information, which drops the line tables that map bytecode to source."""
    for path in work.rglob("*.xml"):
        text = path.read_bytes()
        if b"<javac" not in text:
            continue
        fixed = re.sub(rb"<javac\b[^>]*?(?=/?>)", lambda m: re.sub(rb'\s(debug|debuglevel)\s*=\s*"[^"]*"', b"", m.group(0)).replace(
            b"<javac", b'<javac debug="true" debuglevel="lines,source"', 1), text)
        path.write_bytes(fixed)


class Sources:
    """Parsed Java files under one source root."""

    def __init__(self, root):
        self.files, self.text, self.classes = {}, {}, {}
        for path in sorted(Path(root).rglob("*.java")):
            rel = path.relative_to(root).as_posix()
            data = path.read_bytes()
            package, imports, types, methods = jf.parse(data)
            self.files[rel] = (package, imports, types, methods)
            self.text[rel] = data.decode("utf8", "replace").split("\n")
            for i, t in enumerate(types):
                self.classes[(package + "." if package else "") + t[0]] = (rel, i)

    def top_level(self):
        return sorted(n for n, (rel, i) in self.classes.items() if self.files[rel][2][i][6] < 0)

    def declaring(self, cls, method, seen=None):
        """Class that declares a test method, walking up the superclasses."""
        seen = seen or set()
        if cls not in self.classes or cls in seen:
            return None
        seen.add(cls)
        rel, i = self.classes[cls]
        package, imports, types, methods = self.files[rel]
        if any(m[jf.M_TYPE] == i and m[jf.M_NAME] == method for m in methods):
            return cls
        for s in types[i][2]:
            names = [n for n, static, wild in imports if not static and not wild and n.split(".")[-1] == s]
            names += [package + "." + s, s]
            names += [n + "." + s for n, static, wild in imports if wild and not static]
            for n in names:
                if n in self.classes:
                    found = self.declaring(n, method, seen)
                    if found:
                        return found
        return None


def method_table(src):
    methods, by_file = [], collections.defaultdict(list)
    for rel, (package, imports, types, ms) in src.files.items():
        lines = src.text[rel]
        for m in ms:
            flags = m[jf.M_FLAGS]
            if flags & (jf.F_ABSTRACT | jf.F_CLINIT):
                continue
            body = "\n".join(lines[m[jf.M_START] - 1:m[jf.M_END]])
            bag = collections.Counter(w for w in jf.words(body) if len(w) > 1 and w not in jf.STOP)
            cls = types[m[jf.M_TYPE]][0]
            name = m[jf.M_NAME]
            rec = {"file": rel, "pkg": package, "cls": cls, "name": name, "nparams": len(m[jf.M_PARAMS]),
                   "start": m[jf.M_START], "end": m[jf.M_END], "flags": flags, "words": bag,
                   "ncalls": len(m[jf.M_CALLS]), "throws": sorted({t[0].split(".")[-1] for t in m[jf.M_THROWS]}),
                   "lits": sorted({s for s in re.findall(r'"((?:[^"\\\n]|\\.){8,})"', body)})[:20]}
            by_file[rel].append(len(methods))
            methods.append(rec)
    return methods, by_file


def locate(methods, ids, lines, name):
    """Source method for a runtime method or frame, by file and line numbers."""
    if not lines or name == "<clinit>":
        return None
    span = lambda i: methods[i]["end"] - methods[i]["start"]
    inside = lambda i, n: methods[i]["start"] <= n <= methods[i]["end"]
    if name == "<init>":
        c = [(sum(inside(i, n) for n in lines), -span(i), i) for i in ids if methods[i]["name"] == "<init>"]
        c = [x for x in c if x[0]]
        return max(c)[2] if c else None
    first = min(lines)
    if not name.startswith("lambda$"):
        same = [i for i in ids if methods[i]["name"] == name]
        c = [i for i in same if inside(i, first)] or [i for i in same if any(inside(i, n) for n in lines)]
        return min(c, key=span) if c else None
    c = [i for i in ids if inside(i, first)]
    return min(c, key=span) if c else None


def patch_truth(patch, methods, by_file, src):
    """Methods of the buggy version touched by the patch; the Defects4J patch goes from fixed to buggy."""
    truth, checked, mismatched, rel, new = set(), 0, 0, None, 0
    in_hunk = False
    lines = patch.split("\n")

    def shifted(index, start):
        """Hunk headers of a few patches are off; find where the new side of the hunk really is."""
        side = []
        for line in lines[index + 1:]:
            if line.startswith(("@@", "diff ")):
                break
            if line.startswith(("+", " ")):
                side.append(line[1:].rstrip())
        text = [t.rstrip() for t in src.text[rel]]
        for offset in sorted(range(-400, 401), key=abs):
            at = start + offset - 1
            if at >= 0 and text[at:at + len(side)] == side:
                return start + offset
        return start

    comment = lambda s: not s.strip() or s.strip().startswith(("//", "*", "/*"))
    for index, line in enumerate(lines):
        if line.startswith("diff "):
            in_hunk = False
        elif not in_hunk and line.startswith("+++ "):
            path = line[4:].split("\t")[0].strip()
            path = path[2:] if path.startswith("b/") else path
            found = [f for f in by_file if path == f or path.endswith("/" + f)]
            rel = max(found, key=len) if found else None
        elif line.startswith("@@"):
            new = int(re.search(r"\+(\d+)", line).group(1))
            if rel:
                new = shifted(index, new)
            in_hunk = True
        elif not in_hunk:
            continue
        elif line.startswith("+"):
            if rel:
                checked += 1
                text = src.text[rel]
                mismatched += not (new <= len(text) and text[new - 1].rstrip() == line[1:].rstrip())
                if not comment(line[1:]):
                    c = [i for i in by_file[rel] if methods[i]["start"] <= new <= methods[i]["end"]]
                    if c:
                        truth.add(min(c, key=lambda i: methods[i]["end"] - methods[i]["start"]))
            new += 1
        elif line.startswith("-"):
            if rel and not comment(line[1:]):
                c = [i for i in by_file[rel] if methods[i]["start"] < new <= methods[i]["end"]]
                if c:
                    truth.add(min(c, key=lambda i: methods[i]["end"] - methods[i]["start"]))
        elif line.startswith(" ") or line == "":
            new += 1
    return sorted(truth), checked, mismatched


class Bytecode:
    def __init__(self, dirs, scratch):
        self.classes, self.methods, self.calls = {}, {}, collections.defaultdict(list)
        for n, d in enumerate(dirs):
            out = scratch / f"static{n}.tsv"
            code, log = sh(["java"] + ASM_FLAGS + ["-cp", str(AGENT / "agent.jar"), "Agent", str(d), str(out)], 600)
            if code:
                raise RuntimeError("static extraction: " + log[-2000:])
            for line in out.read_text(errors="replace").split("\n"):
                p = line.split("\t")
                if p[0] == "C":
                    self.classes[p[1]] = (p[2], [i for i in p[3].split(",") if i], p[4], n)
                elif p[0] == "M":
                    self.methods[p[1]] = (int(p[2]), [int(x) for x in p[3].split(",") if x])
                    self.calls.pop(p[1], None)
                elif p[0] == "I":
                    self.calls[p[1]].append((int(p[2]), int(p[3]), p[4], p[5], p[6]))
        self.subs = collections.defaultdict(set)
        for name, (sup, itf, _, _) in self.classes.items():
            for s in [sup] + itf:
                self.subs[s].add(name)
        self.cache = {}

    def declared(self, owner, name, desc):
        queue, seen = [owner], set()
        while queue:
            c = queue.pop(0)
            if c in seen or c not in self.classes:
                continue
            seen.add(c)
            key = f"{c} {name} {desc}"
            if key in self.methods:
                return key
            sup, itf = self.classes[c][:2]
            queue += [sup] + itf
        return None

    def targets(self, op, owner, name, desc):
        k = (op, owner, name, desc)
        if k not in self.cache:
            out = set()
            if owner in self.classes:
                d = self.declared(owner, name, desc)
                if d:
                    out.add(d)
                if op in (182, 185) and name != "<init>":
                    queue, seen = list(self.subs[owner]), set()
                    while queue:
                        c = queue.pop()
                        if c in seen:
                            continue
                        seen.add(c)
                        queue += self.subs[c]
                        key = f"{c} {name} {desc}"
                        if key in self.methods:
                            out.add(key)
                        else:
                            d = self.declared(c, name, desc)
                            if d:
                                out.add(d)
            self.cache[k] = out
        return self.cache[k]

    def resolved(self, key, depth=0):
        """Call targets of a method, looking through synthetic accessors and bridges."""
        for line, op, owner, name, desc in self.calls.get(key, ()):
            for t in self.targets(op, owner, name, desc):
                access = self.methods[t][0]
                if access & 0x1040 and not t.split(" ")[1].startswith("lambda$") and depth < 3:
                    for _, t2 in self.resolved(t, depth + 1):
                        yield line, t2
                else:
                    yield line, t

    def source_id(self, key, methods, by_file):
        cls, name, _ = key.split(" ")
        info = self.classes.get(cls)
        if not info:
            return None
        rel = (cls.rsplit("/", 1)[0] + "/" if "/" in cls else "") + info[2]
        m = self.methods.get(key)
        return locate(methods, by_file.get(rel, ()), m[1] if m else [], name)


def read_dumps(d):
    nodes, edges = collections.defaultdict(lambda: [0, 0]), collections.Counter()
    exits, skipped, tests, files, truncated = collections.Counter(), collections.Counter(), 0, 0, 0
    dumps = [Path(path).read_text(errors="replace").split("\n") for path in glob.glob(f"{d}/*.tsv")]
    tested = [lines for lines in dumps if lines[0] != "T\t0"]
    for lines in tested or dumps:
        files += 1
        truncated += "END" not in lines
        keys = {}
        for line in lines:
            p = line.split("\t")
            if p[0] == "T":
                tests += int(p[1])
            elif p[0] == "N":
                keys[int(p[1])] = p[2]
                nodes[p[2]][0] += int(p[3])
                nodes[p[2]][1] += int(p[4])
            elif p[0] == "E" and len(p) == 4:
                a, b = keys.get(int(p[1])), keys.get(int(p[2]))
                if a and b:
                    edges[(a, b)] += int(p[3])
            elif p[0] == "X" and len(p) == 4 and int(p[1]) in keys:
                exits[(keys[int(p[1])], p[2].split(".")[-1])] += int(p[3])
            elif p[0] == "S" and len(p) == 3:
                skipped[p[1]] += int(p[2])
    return nodes, edges, exits, skipped, tests, files, truncated


def traces_of(text, triggers):
    out = []
    for block in re.split(r"(?m)^--- ", text)[1:]:
        lines = block.split("\n")
        test = lines[0].strip()
        chain, head, frames = [], [], []
        for line in lines[1:]:
            m = FRAME.match(line)
            if m:
                frames.append((m.group(1), m.group(2), m.group(3), int(m.group(4) or 0)))
            elif line.startswith("Caused by:"):
                chain.append(("\n".join(head)[:2000], frames))
                head, frames = [line[10:].strip()], []
            elif not frames and line.strip():
                head.append(line.strip())
        chain.append(("\n".join(head)[:2000], frames))
        out.append({"test": test, "chain": chain})
    return out


def collect(project, bug, outdir):
    started = time.time()
    rec = {"project": project, "bug": bug, "status": "error"}
    scratch = Path(tempfile.mkdtemp(prefix=f"{project}{bug}-"))
    work = scratch / "work"
    try:
        code, out = d4j(["checkout", "-p", project, "-v", f"{bug}b", "-w", str(work)])
        if code:
            raise RuntimeError("checkout: " + out[-2000:])
        src_dir, test_dir = work / export(work, "dir.src.classes"), work / export(work, "dir.src.tests")
        triggers = [t for t in export(work, "tests.trigger").split("\n") if t]
        src, tests = Sources(src_dir), Sources(test_dir)
        methods, by_file = method_table(src)
        meta = D4J / "framework/projects" / project
        patch = (meta / "patches" / f"{bug}.src.patch").read_bytes().decode("utf8", "replace")
        truth, checked, mismatched = patch_truth(patch, methods, by_file, src)
        rec.update(methods=methods, truth=truth, patch_lines=checked, patch_mismatch=mismatched, triggers=triggers)
        trigger_text = (meta / "trigger_tests" / str(bug)).read_bytes().decode("utf8", "replace")
        if project == "JacksonDatabind":
            disambiguate_module(work)
        if project == "Closure":
            keep_line_numbers(work)
        code, out = d4j(["compile", "-w", str(work)])
        if code:
            raise RuntimeError("compile: " + "\n".join(l for l in out.split("\n") if "error" in l)[:1500] + out[-500:])
        bin_dir, bin_tests = work / export(work, "dir.bin.classes"), work / export(work, "dir.bin.tests")
        # The test output directory may contain the production classes too, so production is read last.
        code_index = Bytecode([bin_tests, bin_dir], scratch)

        sid = {}
        for key in code_index.methods:
            if code_index.classes.get(key.split(" ")[0], (0, 0, 0, 0))[3] == 1:
                sid[key] = code_index.source_id(key, methods, by_file)
        mapped = {v for v in sid.values() if v is not None}
        rec["mapped_methods"] = len(mapped)
        static = collections.defaultdict(set)
        sites = collections.defaultdict(set)
        for key, u in sid.items():
            if u is None:
                continue
            for line, op, owner, name, desc in code_index.calls.get(key, ()):
                sites[u].add((line, name))
            for line, target in code_index.resolved(key):
                v = sid.get(target)
                if v is not None and v != u:
                    static[(u, v)].add(line)
        rec["static"] = [[u, v] for u, v in sorted(static)]
        rec["sites"] = {u: sorted(s) for u, s in sites.items()}

        entry, skip = set(), set()
        for t in triggers:
            cls, name = t.split("::")
            declaring = tests.declaring(cls, name) or cls
            skip.add(f"{declaring}.{name}")
            start = code_index.declared(declaring.replace(".", "/"), name, "()V")
            frontier, seen = [start] if start else [], set()
            for depth in range(4):
                following = []
                for key in frontier:
                    for _, target in code_index.resolved(key):
                        if target in seen:
                            continue
                        seen.add(target)
                        if sid.get(target) is not None:
                            entry.add(sid[target])
                        elif code_index.classes.get(target.split(" ")[0], (0, 0, 0, 1))[3] == 0:
                            following.append(target)
                frontier = following
        rec["entry"] = sorted(entry)

        frames, messages, total_frames, mapped_frames = [], [], 0, 0
        prod = set(src.top_level())
        for trace in traces_of(trigger_text, triggers):
            position = 0
            for head, fs in reversed(trace["chain"]):
                messages.append(head)
                for cls, name, file, line in fs:
                    if cls.split("$")[0] not in prod:
                        continue
                    total_frames += 1
                    rel = "/".join(cls.split("$")[0].split(".")[:-1] + [file])
                    m = locate(methods, by_file.get(rel, ()), [line] if line else [], name)
                    if m is not None:
                        mapped_frames += 1
                        frames.append([m, position, line])
                    position += 1
        rec.update(frames=frames, messages=messages, total_frames=total_frames, mapped_frames=mapped_frames)

        conf, prof, fail = scratch / "conf", scratch / "prof", scratch / "fail"
        for d in (conf, prof, fail):
            d.mkdir()
        (conf / "prod").write_text("\n".join(sorted(prod)))
        (conf / "test").write_text("\n".join(tests.top_level()))
        env = dict(os.environ, JAVA_TOOL_OPTIONS=f"-javaagent:{AGENT / 'agent.jar'}={conf}")

        (conf / "skip").write_text("\n".join(sorted(skip)))
        (conf / "out").write_text(str(prof))
        t0 = time.time()
        code, out = d4j(["test", "-w", str(work)], timeout=2700, env=env)
        nodes, edges, exits, skipped, ntests, files, truncated = read_dumps(prof)
        failing = re.findall(r"(?m)^\s+- (\S+)", out)
        rec.update(profile_code=code, profile_seconds=round(time.time() - t0), tests_run=ntests, jvms=files,
                   truncated=truncated, skip_hits=dict(skipped), profile_failing=failing[:50],
                   n_profile_failing=len(failing), rtfail=out.count("RTFAIL"), profile_tail=out[-1500:])
        counts, rexits = {}, collections.defaultdict(collections.Counter)
        for key, (c, t) in nodes.items():
            v = sid.get(key)
            if v is not None:
                old = counts.get(v, [0, 0])
                counts[v] = [old[0] + c, max(old[1], t)]
        for (key, exc), n in exits.items():
            if sid.get(key) is not None:
                rexits[sid[key]][exc] += n
        runtime = collections.Counter()
        for (a, b), n in edges.items():
            u, v = sid.get(a), sid.get(b)
            if u is not None and v is not None and u != v:
                runtime[(u, v)] += n
        rec.update(counts=counts, exits=rexits, runtime=[[u, v, n] for (u, v), n in sorted(runtime.items())],
                   unmapped_runtime=sum(1 for k in nodes if sid.get(k) is None), runtime_methods=len(nodes))

        (conf / "skip").write_text("")
        covered = collections.Counter()
        for i, t in enumerate(triggers[:10]):
            d = fail / str(i)
            d.mkdir()
            (conf / "out").write_text(str(d))
            d4j(["test", "-w", str(work), "-t", t], timeout=600, env=env)
            for v in {sid.get(k) for k in read_dumps(d)[0]} - {None}:
                covered[v] += 1
        rec.update(failing_covered=covered, failing_runs=min(len(triggers), 10))
        rec["leak"] = not all(skipped.get(s) for s in skip)
        rec["status"] = "ok" if counts and ntests else "no_profile"
    except Exception:
        rec["error"] = traceback.format_exc()[-4000:]
    rec["seconds"] = round(time.time() - started)
    with gzip.open(Path(outdir) / f"{project}-{bug}.json.gz", "wt") as fh:
        json.dump(rec, fh)
    shutil.rmtree(scratch, ignore_errors=True)
    print(project, bug, rec["status"], "truth", len(rec.get("truth", [])), "frames", len(rec.get("frames", [])),
          "methods", len(rec.get("methods", [])), "mapped", rec.get("mapped_methods"), "tests", rec.get("tests_run"),
          "leak", rec.get("leak"), "mismatch", rec.get("patch_mismatch"), "failing", rec.get("n_profile_failing"),
          "sec", rec["seconds"], rec.get("error", "")[-600:], flush=True)


def active_bugs():
    out = []
    for f in sorted(glob.glob(str(D4J / "framework/projects/*/active-bugs.csv"))):
        project = Path(f).parent.name
        with open(f) as fh:
            out += [(project, int(row["bug.id"])) for row in csv.DictReader(fh)]
    return sorted(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--shards", type=int, default=20)
    ap.add_argument("--bugs", default="")
    ap.add_argument("--out", default="records")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--budget-minutes", type=int, default=240)
    a = ap.parse_args()
    Path(a.out).mkdir(exist_ok=True)
    listed = [(b.split("-")[0], int(b.split("-")[1])) for b in a.bugs.split(",") if b]
    todo = (listed or active_bugs())[a.shard::a.shards]
    deadline = time.time() + a.budget_minutes * 60

    def one(item):
        if time.time() < deadline:
            collect(*item, a.out)
        else:
            print("skipped, out of time", item, flush=True)

    with ThreadPoolExecutor(a.jobs) as pool:
        list(pool.map(one, todo))
