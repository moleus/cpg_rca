#!/usr/bin/env python3
"""Prove the markers of every case by compiling and running mutated copies.

usage: prove_cases.py [case-name-substring ...]
"""
import base64
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "cases"
BATCH = 20

HARNESS = r"""
import java.io.*;
import java.lang.reflect.*;
import java.net.*;
import java.nio.file.*;
import java.util.*;
import javax.tools.*;

public class Harness {
    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        StandardJavaFileManager files = compiler.getStandardFileManager(null, null, null);
        PrintStream real = System.out;
        for (String line : Files.readAllLines(Path.of(args[0]))) {
            Path dir = Path.of(line);
            List<File> sources = new ArrayList<>();
            try (var walk = Files.walk(dir)) {
                walk.filter(p -> p.toString().endsWith(".java")).sorted().forEach(p -> sources.add(p.toFile()));
            }
            Path out = dir.resolve("out");
            StringWriter errors = new StringWriter();
            boolean ok = compiler.getTask(errors, files, null,
                    List.of("--release", "21", "--enable-preview", "-d", out.toString(), "-proc:none"), null,
                    files.getJavaFileObjectsFromFiles(sources)).call();
            if (!ok) {
                emit(real, line, "COMPILE", errors.toString());
                continue;
            }
            String mainName = Files.readString(dir.resolve("mainclass"));
            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            Throwable[] thrown = new Throwable[1];
            try (URLClassLoader loader = new URLClassLoader(new URL[] {out.toUri().toURL()},
                    ClassLoader.getPlatformClassLoader())) {
                System.setOut(new PrintStream(buffer, true, "UTF-8"));
                Method main = loader.loadClass(mainName).getDeclaredMethod("main", String[].class);
                main.setAccessible(true);
                Thread thread = new Thread(() -> {
                    try {
                        main.invoke(null, (Object) new String[0]);
                    } catch (InvocationTargetException e) {
                        thrown[0] = e.getCause();
                    } catch (Throwable e) {
                        thrown[0] = e;
                    }
                });
                thread.setDaemon(true);
                thread.setContextClassLoader(loader);
                thread.start();
                thread.join(5000);
                System.setOut(real);
                if (thread.isAlive()) {
                    emit(real, line, "TIMEOUT", buffer.toString("UTF-8"));
                } else if (thrown[0] != null) {
                    emit(real, line, "UNCAUGHT", thrown[0].toString());
                } else {
                    emit(real, line, "OK", buffer.toString("UTF-8"));
                }
            }
        }
        System.exit(0);
    }

    static void emit(PrintStream real, String dir, String status, String text) throws Exception {
        real.println("@@\t" + dir + "\t" + status + "\t" + Base64.getEncoder().encodeToString(text.getBytes("UTF-8")));
    }
}
"""

MARK = re.compile(r"//\s*(CAUSE|EDIT):\s*(.*?)\s*$")


class CaseError(Exception):
    pass


def blank_noncode(text):
    """Same length as text, with comments and literals replaced by spaces."""
    pattern = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])+\'', re.S)
    return pattern.sub(lambda m: re.sub(r"[^\n]", " ", m.group()), text)


def body_span(text, line_no):
    code = blank_noncode(text)
    start = sum(len(x) + 1 for x in text.split("\n")[:line_no])
    opening = code.find("{", start)
    depth = 0
    for i in range(opening, len(code)):
        depth += {"{": 1, "}": -1}.get(code[i], 0)
        if depth == 0:
            return opening, i
    raise CaseError("unbalanced braces")


def apply_edit(lines, index, spec, where):
    if spec.count(" -> ") != 1:
        raise CaseError(f"{where}: marker needs exactly one ' -> '")
    old, new = spec.split(" -> ")
    line = lines[index]
    cut = MARK.search(line).start()
    code, tail = line[:cut], line[cut:]
    if code.count(old) != 1 or old == new:
        raise CaseError(f"{where}: '{old}' must occur once in the code and differ from '{new}'")
    changed = list(lines)
    changed[index] = code.replace(old, new) + tail
    return "\n".join(changed)


def parse(case):
    sources = {p.relative_to(case).as_posix(): p.read_text() for p in sorted(case.rglob("*.java"))}
    meta = json.loads((case / "case.json").read_text())
    if not meta.get("feature") or not meta.get("comment"):
        raise CaseError("case.json needs feature and comment")
    logs, mains, causes, nots = [], [], [], []
    for name, text in sources.items():
        lines = text.split("\n")
        code = blank_noncode(text).split("\n")
        package = re.search(r"^package\s+([\w.]+);", text, re.M)
        if any("static void main(" in c for c in code):
            mains.append((package.group(1) + "." if package else "") + Path(name).stem)
        spans = []
        for i, line in enumerate(lines):
            where = f"{name}:{i + 1}"
            if re.search(r"//\s*LOG\b", line):
                logs.append(where)
            elif "System.out" in code[i] and Path(name).stem != "Logger":
                raise CaseError(f"{where}: stdout outside the LOG line")
            found = MARK.search(line)
            if found and found.group(1) == "CAUSE":
                causes.append((where, name, apply_edit(lines, i, found.group(2), where)))
            if re.search(r"//\s*NOT\b", line):
                spans.append((i, body_span(text, i)))
        owned = set()
        for i, (opening, closing) in spans:
            where = f"{name}:{i + 1}"
            first, last = text.count("\n", 0, opening), text.count("\n", 0, closing)
            edits = [j for j in range(first, last + 1)
                     if (m := MARK.search(lines[j])) and m.group(1) == "EDIT"]
            if not edits:
                raise CaseError(f"{where}: NOT method without an EDIT line")
            if any((m := MARK.search(lines[j])) and m.group(1) == "CAUSE" for j in range(first, last + 1)):
                raise CaseError(f"{where}: CAUSE inside a NOT method")
            for j in edits:
                owned.add(j)
                nots.append((where, name, apply_edit(lines, j, MARK.search(lines[j]).group(2), where)))
            # A void NOT method must also be removable as a whole.
            if re.search(r"\bvoid\s+\w+\s*\(", code[i]):
                nots.append((where + " (empty body)", name, text[:opening + 1] + text[closing:]))
        for j, line in enumerate(lines):
            if (m := MARK.search(line)) and m.group(1) == "EDIT" and j not in owned:
                raise CaseError(f"{name}:{j + 1}: EDIT outside a NOT method")
    if len(logs) != 1 or len(mains) != 1 or not causes or not nots:
        raise CaseError(f"need one LOG, one main, >=1 CAUSE, >=1 NOT; got {len(logs)}, {len(mains)}, "
                        f"{len(causes)}, {len(nots)}")
    return sources, mains[0], causes, nots


def write_variant(target, sources, main, replaced=None):
    for name, text in sources.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(replaced[1] if replaced and replaced[0] == name else text)
    (target / "mainclass").write_text(main)
    return str(target)


def run_batch(cases, work):
    plans, manifest = [], []
    for case in cases:
        try:
            sources, main, causes, nots = parse(case)
        except (CaseError, OSError, ValueError) as error:
            plans.append((case.name, str(error), [], []))
            continue
        base = work / case.name
        originals = [write_variant(base / f"original{i}", sources, main) for i in (0, 1)]
        cause_runs = [(w, write_variant(base / f"cause{i}", sources, main, (n, t)))
                      for i, (w, n, t) in enumerate(causes)]
        not_runs = [(w, write_variant(base / f"not{i}", sources, main, (n, t)))
                    for i, (w, n, t) in enumerate(nots)]
        manifest += originals + [d for _, d in cause_runs + not_runs]
        plans.append((case.name, None, originals, (cause_runs, not_runs)))
    (work / "manifest").write_text("\n".join(manifest) + "\n")
    done = subprocess.run(["java", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-Xmx256m", "--enable-preview", "--source", "21",
                           str(work / "Harness.java"), str(work / "manifest")],
                          capture_output=True, text=True, timeout=110)
    results = {}
    for line in done.stdout.splitlines():
        if line.startswith("@@\t"):
            _, directory, status, data = line.split("\t")
            results[directory] = (status, base64.b64decode(data).decode())
    if done.returncode or len(results) != len(manifest):
        print(done.stderr[-3000:], file=sys.stderr)
    return plans, results


def judge(plan, results):
    name, error, originals, runs = plan
    if error:
        return name, 0, 0, [error]
    cause_runs, not_runs = runs
    missing = ("NORESULT", "")
    first, second = (results.get(d, missing) for d in originals)
    if first[0] != "OK" or not first[1] or first != second:
        return name, 0, 0, [f"original must run, print and be deterministic: {first[0]} {first[1][:300]!r}"]
    problems, causes_ok, nots_ok = [], 0, 0
    for where, directory in cause_runs:
        status, out = results.get(directory, missing)
        if status == "OK" and out != first[1]:
            causes_ok += 1
        else:
            problems.append(f"CAUSE {where}: {status}, {'same output' if out == first[1] else out[:300]}")
    for where, directory in not_runs:
        status, out = results.get(directory, missing)
        if status == "OK" and out == first[1]:
            nots_ok += 1
        else:
            problems.append(f"NOT {where}: {status}, output {first[1]!r} became {out[:300]!r}")
    return name, causes_ok, nots_ok, problems


def main():
    cases = sorted(p for p in ROOT.iterdir() if p.is_dir() and (p / "case.json").exists()
                   and (not sys.argv[1:] or any(a in p.name for a in sys.argv[1:])))
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for start in range(0, len(cases), BATCH):
            work = Path(tmp) / str(start)
            work.mkdir()
            (work / "Harness.java").write_text(HARNESS)
            plans, results = run_batch(cases[start:start + BATCH], work)
            rows += [judge(plan, results) for plan in plans]
    print(f"{'case':44} {'cause ok':>8} {'not ok':>6}  result")
    for name, causes, nots, problems in rows:
        print(f"{name:44} {causes:8} {nots:6}  {'FAIL' if problems else 'PASS'}")
        for problem in problems:
            print(f"    {problem}")
    failed = sum(1 for r in rows if r[3])
    print(f"cases {len(rows)}, passed {len(rows) - failed}, failed {failed}, "
          f"CAUSE checks {sum(r[1] for r in rows)}, NOT checks {sum(r[2] for r in rows)}")
    return 1 if failed or not rows else 0


if __name__ == "__main__":
    sys.exit(main())
