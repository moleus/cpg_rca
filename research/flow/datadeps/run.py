"""Record real runs of Defects4J bugs: who wrote what was read, and which mutants of the executed methods make the test fail.

python run.py --part 0/6 --out out [--projects Csv,Cli] [--bugs Csv-1,...] [--per-project 12]     needs D4J_HOME and TOOLS (java/build.sh)
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

import record
from fixtures import Pack

D4J = Path(os.environ.get("D4J_HOME", "defects4j")).resolve()
TOOLS = Path(os.environ.get("TOOLS", "tools")).resolve()
JUNIT = D4J / "framework/projects/lib/junit-4.12-hamcrest-1.3.jar"
ASM = [x for p in ("", ".tree", ".commons") for x in ("--add-exports", f"java.base/jdk.internal.org.objectweb.asm{p}=ALL-UNNAMED")]
# the class path of JxPath has an old Xerces that hides the parser of the JDK
XML = [f"-Djavax.xml.parsers.{k}Factory=com.sun.org.apache.xerces.internal.jaxp.{k}FactoryImpl" for k in ("DocumentBuilder", "SAXParser")]
MUTANT = re.compile(r"^(\d+):([A-Z]+):(.*?):(.*?):([\w.$]+(?:@[\w<>$]+\([^)]*\))?):(\d+):(\d+):(.*)$")     # number, operator, from, to, class@method(types), line, position, change


def sh(cmd, timeout=900, cwd=None, env=None):
    p = subprocess.Popen([str(x) for x in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=cwd, env=env, start_new_session=True, text=True, errors="replace")
    try:
        return p.communicate(timeout=timeout)[0], p.returncode
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        return p.communicate()[0], -9


def must(name, got):
    out, code = got
    if code:
        raise RuntimeError(f"{name}: {out[-1500:]}")
    return out


def export(work, prop):
    file = work.parent / "export"
    must("export " + prop, sh([D4J / "framework/bin/defects4j", "export", "-p", prop, "-w", work, "-o", file]))
    return file.read_text().strip()


def prepare(project, work):
    """Changes of the build that keep the lines: debug information for all classes, one old name that a newer JDK took."""
    if project == "JacksonDatabind":
        wildcard, one = b"import com.fasterxml.jackson.databind.*;", b"import com.fasterxml.jackson.databind.Module;"
        for p in work.rglob("*.java"):
            text = p.read_bytes()
            if wildcard in text and re.search(rb"\bModule\b", text) and one not in text:
                p.write_bytes(text.replace(wildcard, wildcard + b" " + one, 1))
    if project == "Closure":
        for p in work.rglob("*.xml"):
            text = p.read_bytes()
            if b"<javac" in text:
                p.write_bytes(re.sub(rb"<javac\b[^>]*?(?=/?>)", lambda m: re.sub(rb'\s(debug|debuglevel)\s*=\s*"[^"]*"', b"", m.group(0)).replace(
                    b"<javac", b'<javac debug="true" debuglevel="lines,source"', 1), text))


def start(work, cp, test, out, seconds, mutant=-1):
    """One JVM with one test method."""
    out.unlink(missing_ok=True)
    log, code = sh(["java", *XML, "-Xmx2g", "-Xss2m", "-XX:TieredStopAtLevel=1", f"-Xbootclasspath/a:{TOOLS / 'boot.jar'}", f"-Dmutant={mutant}", "-cp", cp, "Driver", *test, out, seconds],
                   timeout=seconds + 60, cwd=work)
    r = record.output(out)
    out.unlink(missing_ok=True)
    return r, log[-600:]


def study(name, limit, jobs):
    project, bug = name.rsplit("-", 1)
    t0, r = time.time(), {"name": name, "status": "error", "seconds": {}}
    scratch = Path(tempfile.mkdtemp(prefix=name))
    work, files = scratch / "w", []
    lap = lambda what: r["seconds"].__setitem__(what, round(time.time() - t0))
    try:
        must("checkout", sh([D4J / "framework/bin/defects4j", "checkout", "-p", project, "-v", bug + "f", "-w", work]))
        prepare(project, work)
        must("compile", sh([D4J / "framework/bin/defects4j", "compile", "-w", work]))
        lap("compile")
        classes, tests = (work / export(work, "dir.bin." + x) for x in ("classes", "tests"))
        for prefix, prop in (("", "dir.src.classes"), ("T/", "dir.src.tests")):
            root = work / export(work, prop).split("\n")[-1]
            files += [(prefix + p.relative_to(root).as_posix(), p.read_bytes()) for p in sorted(root.rglob("*.java"))]
        cp = export(work, "cp.test")
        r["trigger"] = test = export(work, "tests.trigger").split("\n")[0].split("::")
        file = test[0].replace(".", "/") + ".class"
        if not (tests / file).exists():
            sh([D4J / "framework/bin/defects4j", "test", "-w", work, "-t", "::".join(test)])
            found = [p for p in work.rglob(Path(file).name) if p.as_posix().endswith(file)]
            if not found:
                raise RuntimeError(f"no class of the test; {tests} has {len(list(tests.rglob('*.class')))} classes")
            tests = Path(found[0].as_posix()[:-len(file) - 1])
        tail = f"{TOOLS / 'driver'}:{cp}:{classes}:{tests}:{JUNIT}"
        plain, log = start(work, tail, test, scratch / "out", 300)
        if plain is None or plain["outcome"] != "PASS":
            r["status"], r["error"] = "does not pass", log + str(plain and (plain["outcome"], plain["error"], plain["message"]))
            return r, files
        lap("plain")
        r["instrument"] = must("instrument", sh(["java", *ASM, "-cp", TOOLS / "tool", "Instrument", "data", scratch / "data", scratch / "table", f"P:{classes}", f"T:{tests}"])).strip().split("\n")[-3:]
        run, log = start(work, f"{scratch / 'data'}:{tail}", test, scratch / "out", 600)
        if run is None or run["outcome"] != "PASS":
            r["status"], r["error"] = "does not pass with the instrumentation", log + str(run and (run["outcome"], run["error"], run["message"], run["stack"][:1]))
            return r, files
        rows, r["source"], r["weak"] = record.table(scratch / "table")
        r["rows"] = record.used(rows, run)
        r.update({k: run[k] for k in ("calls", "data", "via")})
        lap("data")
        tests = Path(shutil.copytree(tests, scratch / "tests"))                      # the build with mutants of Mockito deletes them
        tail = tail.replace(f":{classes}:", f":{classes}:{tests}:")
        r["mutants"], r["mrows"], r["mcalls"] = [], {}, []
        r["status"] = "ok"
        try:
            mutants(r, rows, run, project, work, scratch, classes, tests, tail, test, limit, jobs, lap)
        except Exception as e:
            r["mutation"] = str(e)[-1500:]
    except Exception:
        r["error"] = traceback.format_exc()[-1500:]
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
        lap("all")
    return r, files


def mutants(r, rows, run, project, work, scratch, classes, tests, tail, test, limit, jobs, lap):
    executed = {rows[x][1] for pair in run["calls"] for x in pair if x and r["source"].get(rows[x][1], "PT")[1] == "P"}
    listed = scratch / "classes"
    named = {c.replace("/", ".") for c in executed} | {c.split("$")[0].replace("/", ".") for c in executed}
    listed.write_text("\n".join(sorted(c for c in named if re.fullmatch(r"\w+(\.\w+)*(\$\w+)*", c))) + "\n")       # the language of Major has no names like $Gson$Types
    out, code = sh(["perl", HERE / "mutate.pl", project, work, listed], timeout=1200, env=dict(os.environ, D4J_HOME=str(D4J)))
    changed = work / ".classes_mutated"
    if code and (work / ".mml/default.mml.bin").exists():                                     # the build of the project does not take the compiler of Major
        root, args = work / export(work, "dir.src.classes").split("\n")[-1], scratch / "args"
        args.write_text("\n".join(str(p) for p in sorted(root.rglob("*.java")) if p.name not in ("module-info.java", "package-info.java")))
        shutil.rmtree(changed, ignore_errors=True)
        changed.mkdir()
        old = sorted(D4J.glob("framework/projects/Mockito/lib/**/hamcrest*1.1*.jar"))[:1] if project == "Mockito" else []    # its Matcher has fewer methods than the one of JUnit
        more, code = sh([D4J / "major/bin/major", "-nowarn", "-g", "-source", "8", "-target", "8", "-encoding", "UTF-8", "-cp", ":".join(map(str, old + [export(work, "cp.compile"), tail])), "-d", changed, f"@{args}"], timeout=600, cwd=work,
                        env=dict(os.environ, MML=f"mml:{work / '.mml/default.mml.bin'}"))
        out += "\nMAJOR " + more[:1000]
    if code or not changed.exists():
        raise RuntimeError("mutate: " + out[-1200:])
    lap("mutate")
    r["mutate"] = out.strip()[-200:]
    text = {}
    for line in (work / "mutants.log").read_text(errors="replace").split("\n"):
        m = MUTANT.match(line)
        if m:
            text[int(m[1])] = m.groups()
    r["generated"] = len(text)
    must("instrument", sh(["java", *ASM, "-cp", TOOLS / "tool", "Instrument", "calls", scratch / "calls", scratch / "mtable", f"P:{changed}", f"T:{tests}"]))
    mrows, _, _ = record.table(scratch / "mtable")
    cp = f"{scratch / 'calls'}:{tail}"
    t = time.time()
    base, log = start(work, cp, test, scratch / "out", 300, 0)
    if base is None or base["outcome"] != "PASS":
        raise RuntimeError("the mutated program does not pass: " + log + str(base and (base["outcome"], base["error"], base["message"], [x[:3] for x in base["stack"][:1]])))
    seconds = max(10, int(6 * (time.time() - t)))
    r["mcalls"], r["covered"] = base["calls"], len(base["covered"])
    same = {tuple(x) for x in base["calls"]}
    order = lambda x: hashlib.sha1(f"{r['name']} {x}".encode()).hexdigest()
    by_method = defaultdict(list)
    for i in base["covered"]:
        if i in text:
            by_method[text[i][4]].append(i)
    ids, deadline = set(), time.time() + limit

    def one(key):
        got = []
        for i in sorted(by_method[key], key=order)[:8]:
            if time.time() > deadline or sum(x["outcome"] in ("FAIL", "TIME") for x in got) == 3:
                break
            m, log = start(work, cp, test, scratch / f"out-{i}", seconds, i)
            if m is None:
                got.append({"id": i, "outcome": "BROKEN", "error": log})
                continue
            got.append({"id": i, "outcome": m["outcome"], "error": m["error"], "message": m["message"], "stack": m["stack"][:6], "calls": [x for x in m["calls"] if tuple(x) not in same]})
        return key, got
    with ThreadPoolExecutor(jobs) as pool:
        for key, got in pool.map(one, sorted(by_method, key=order)):
            for x in got:
                _, op, _, _, where, line, _, change = text[x["id"]]
                r["mutants"].append(x | {"op": op, "class": where.split("@")[0], "method": where.partition("@")[2], "line": int(line), "change": change[:300]})
                ids |= {y for pair in x.get("calls", ()) for y in pair}
    ids |= {y for pair in base["calls"] for y in pair}
    names = {tuple(mrows[i][1:4]) for i in ids if i in mrows}
    r["mrows"] = {i: x for i, x in mrows.items() if i in ids or x[0] == "M" and tuple(x[1:4]) in names}
    r["methods"], r["tried"] = len(by_method), len({(x["class"], x["method"]) for x in r["mutants"]})
    again, _ = start(work, cp, test, scratch / "out", 300, 0)
    r["passes_again"] = again is not None and again["outcome"] == "PASS"
    lap("mutants")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--part", default="0/1")
    p.add_argument("--projects", default="")
    p.add_argument("--bugs", default="")
    p.add_argument("--per-project", type=int, default=12)
    p.add_argument("--limit", type=int, default=120, help="seconds for the mutants of one bug")
    p.add_argument("--minutes", type=int, default=300)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    projects = defaultdict(list)
    for k in json.loads((HERE.parent / "D4J.json").read_text()):
        projects[k.rsplit("-", 1)[0]].append(k)
    names = []
    for project, bugs in sorted(projects.items()):
        if not a.projects or project in a.projects.split(","):
            bugs.sort(key=lambda k: int(k.rsplit("-", 1)[1]))
            names += [bugs[int(i * len(bugs) / a.per_project)] for i in range(a.per_project)] if len(bugs) > a.per_project else bugs
    names = [x for x in a.bugs.replace(",", " ").split()] or names
    part, parts = map(int, a.part.split("/"))
    pack = Pack(a.out / f"datadeps-{part}.zip")
    end = time.time() + a.minutes * 60
    for name in names[part::parts]:
        if time.time() > end:
            print("no time for", name, flush=True)
            continue
        r, files = study(name, a.limit, os.cpu_count())
        pack.bug(name, r | {"files": [(p, pack.blob(d)) for p, d in files]})
        print(name, r["status"], r["seconds"], r.get("instrument"), "weak", len(r.get("weak", ())), "pairs", len(r.get("data", ())), "generated", r.get("generated"), "covered", r.get("covered"),
              "methods", r.get("methods"), "tried", r.get("tried"), "failed", sum(x["outcome"] in ("FAIL", "TIME") for x in r.get("mutants", ())), r.get("mutation", "")[-700:], r.get("error", "")[-700:], flush=True)
    pack.zip.close()


if __name__ == "__main__":
    main()
