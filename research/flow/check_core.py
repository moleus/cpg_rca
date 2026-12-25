"""Test of the proven part of SOUNDNESS.md: random programs of the core language.

The core: explicit types; int, boolean and project objects; fields; blocks, if, loops, switch, labels, break, continue, return, && || ?:; calls with one
target. No exceptions, overrides, library objects, lambdas or static initializers.

One program is at once the old and all changed ones, the field M chooses. M = 100 + k changes the result of the method Src.sk, which is called at exactly
one place of the program: so every constant in every expression, condition and argument is tested by itself. M = i replaces the whole body of the method
mi by another one. If the choice changes what is printed at a log line, the method must be in the slice of that line.

usage: check_core.py [PROGRAMS] [SEED]
"""

import random
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale")]

import flowfacts
import javafacts
from flowgraph import FlowGraph
from javafacts import M_NAME
from snapshot import Snapshot

PARTS = (".a", ".b", ".c", ".d", ".e", ".f")
METHODS, FIELDS = 12, 16          # many fields and few calls: a slice must not be the whole program
RUNNER = """
import java.util.*;

public class Runner {
    static StringBuilder[] lines = new StringBuilder[400];

    public static void at(int site, int value) {
        if (lines[site].length() < 4000) {
            lines[site].append(value).append(',');
        }
    }

    public static void main(String[] args) throws Exception {
        for (String p : args[1].split(",")) {
            int sources = Class.forName("p" + p + ".Src").getDeclaredMethods().length;
            for (int m = -1; m < 100 + sources; m = m + 1 == Integer.parseInt(args[0]) ? 100 : m + 1) {
                for (int i = 0; i < lines.length; i++) {
                    lines[i] = new StringBuilder();
                }
                Class.forName("p" + p + ".Main").getMethod("run", int.class).invoke(null, m);
                StringBuilder out = new StringBuilder(p + " " + m);
                for (StringBuilder x : lines) {
                    out.append(' ').append(x.length() == 0 ? "-" : Integer.toHexString(x.toString().hashCode()));
                }
                System.out.println(out);
            }
        }
    }
}
"""


class Program:
    def __init__(self, r):
        self.r, self.site, self.fresh, self.sources = r, 0, 0, 0
        self.inside = [r.random() < 0.4 for _ in range(METHODS)]        # is it a method of an object
        self.value = [r.random() < 0.7 for _ in range(METHODS)]

    def name(self):
        self.fresh += 1
        return f"v{self.fresh}"

    def constant(self):
        self.sources += 1
        return f"Src.s{self.sources - 1}()"

    def call(self, i, ints, nodes, value):
        fit = [j for j in range(i + 1, METHODS) if self.value[j] == value]
        if not fit or self.calls <= 0:
            return None
        self.calls -= 1
        j = self.r.choice(fit)
        owner = self.r.choice(nodes) + "." if self.inside[j] else "Main." if self.inside[i] else ""
        return f"{owner}m{j}({self.expr(i, ints, nodes, 1)}, {self.r.choice(nodes)})"

    def expr(self, i, ints, nodes, depth=0):
        r = self.r
        k = r.random()
        if depth > 1 or k < 0.45:
            return self.constant() if r.random() < 0.5 else r.choice(ints)
        if k < 0.6:
            field = f"f{r.randrange(FIELDS)}"
            return r.choice([f"Main.{field}", r.choice(nodes) + r.choice(PARTS)])
        if k < 0.72:
            return self.call(i, ints, nodes, True) or r.choice(ints)
        if k < 0.82:
            return f"({self.test(i, ints, nodes, depth + 1)} ? {self.expr(i, ints, nodes, depth + 1)} : {self.expr(i, ints, nodes, depth + 1)})"
        return f"({self.expr(i, ints, nodes, depth + 1)} {r.choice('+-*')} {self.expr(i, ints, nodes, depth + 1)}) % 97"

    def test(self, i, ints, nodes, depth=0):
        one = f"{self.expr(i, ints, nodes, depth + 1)} {self.r.choice(['<', '>', '==', '!='])} {self.expr(i, ints, nodes, depth + 1)}"
        return one if depth or self.r.random() < 0.7 else f"{one} {self.r.choice(['&&', '||'])} {self.test(i, ints, nodes, 1)}"

    def block(self, i, ints, nodes, depth, loop, pad):
        """Lines of a block. The lists of visible variables are copied: a variable ends with its block."""
        r, ints, nodes, out = self.r, list(ints), list(nodes), []
        for _ in range(r.randrange(1, 3 if depth else 4)):
            k = r.random()
            if k < 0.17:
                x = self.name()
                out.append(f"int {x} = {self.expr(i, ints, nodes)};")
                ints.append(x)
            elif k < 0.23:
                x = self.name()
                out.append(f"Node {x} = {r.choice([f'new Node({self.expr(i, ints, nodes)})', r.choice(nodes)])};")
                nodes.append(x)
            elif k < 0.42:
                left = r.choice([x for x in ints if x[0] == "v" or x == "x"] + [f"Main.f{r.randrange(FIELDS)}", r.choice(nodes) + r.choice(PARTS)])
                out.append(r.choice([f"{left} = {self.expr(i, ints, nodes)};", f"{left} = {self.expr(i, ints, nodes)};", f"{left} += {self.expr(i, ints, nodes)};", f"{left}++;"]))
            elif k < 0.47:
                out.append(f"{r.choice([x for x in nodes if x[0] == 'v'] or ['n'])} = {r.choice(nodes + ['new Node(3)'])};" if r.random() < 0.7 else f"n = new Node({self.expr(i, ints, nodes)});")
            elif k < 0.55:
                c = self.call(i, ints, nodes, r.random() < 0.3)
                out += [c + ";"] if c else []
            elif k < 0.61:
                out.append(f"Runner.at({self.site}, {self.expr(i, ints, nodes)});")
                self.site += 1
            elif depth < 3 and k < 0.75:
                out += [f"if ({self.test(i, ints, nodes)}) {{", *self.block(i, ints, nodes, depth + 1, loop, "    "), "}"]
                if r.random() < 0.4:
                    out[-1:] = ["} else {", *self.block(i, ints, nodes, depth + 1, loop, "    "), "}"]
            elif depth < 2 and k < 0.86:
                out += self.loop(i, ints, nodes, depth, loop)
            elif depth < 3 and k < 0.92:
                out.append(f"switch ({self.expr(i, ints, nodes)}) {{")
                arrow = r.random() < 0.5
                for label in ("case 0", "case 1, 2", "default"):
                    body = self.block(i, ints, nodes, depth + 1, [x for x in loop if x[:1] == "L"], "    ")
                    if arrow:
                        out += [f"    {label} -> {{", *["    " + x for x in body], "    }"]
                    else:
                        stop = [] if body[-1].strip().startswith(("break", "continue", "return")) or r.random() < 0.3 else ["        break;"]
                        out += [f"    {label}: {{", *["    " + x for x in body], *(["    }"] if not stop else ["    }", *stop])]
                out.append("}")
            elif loop and k < 0.96:
                out.append(f"if ({self.test(i, ints, nodes)}) {{")
                out += [f"    {r.choice(['break', 'continue'])}{r.choice([' ' + x for x in loop if x[:1] == 'L'] + ([''] if '' in loop else []) or [''])};" if any(loop) or '' in loop else "    Main.f0++;", "}"]
            elif k > 0.97:
                out += [f"if ({self.test(i, ints, nodes)}) {{", f"    return{' ' + self.expr(i, ints, nodes) if self.value[i] else ''};", "}"]
        return [pad + x for x in out or ["Main.f1++;"]]

    def loop(self, i, ints, nodes, depth, loop):
        r, x = self.r, self.name()
        label = f"L{x}" if r.random() < 0.4 else None
        inner = [y for y in loop if y[:1] == "L"] + [""] + ([label] if label else [])
        body = self.block(i, ints + [f"({x} + 0)"], nodes, depth + 1, inner, "    ")
        kind = r.randrange(3)
        if kind == 0:
            out = [f"for (int {x} = 0; {x} < 3 && {self.test(i, ints, nodes, 1)}; {x}++) {{", *body, "}"]
        elif kind == 1:
            out = [f"int {x} = {r.randrange(1, 4)};", f"while ({x}-- > 0) {{", *body, "}"]
        else:
            out = [f"int {x} = {r.randrange(1, 3)};", "do {", *body, f"}} while (--{x} > 0 && {self.test(i, ints, nodes, 1)});"]
        at = next(k for k, y in enumerate(out) if y.startswith(("for", "while", "do")))
        if label:
            out[at] = f"{label}: {out[at]}"
        return out

    def method(self, i):
        out = [f"{'' if self.inside[i] else 'static '}{'int' if self.value[i] else 'void'} m{i}(int x, Node n) {{"]
        ints, nodes = ["x"], ["n"]
        if self.inside[i]:
            ints, nodes = ints + ["this.a", "b"], nodes + ["this"]
        for head in (f"if (Main.M == {i}) {{", "} else {"):
            self.calls = self.r.randrange(2)
            out += ["    " + head, *self.block(i, ints, nodes, 0, [], "        ")]
            if self.value[i]:
                out.append(f"        return {self.expr(i, ints, nodes)};")
        return [*out, "    }", "}"]

    def text(self, package):
        bodies = [self.method(i) for i in range(METHODS)]
        fields = [f"static int f{k};" for k in range(FIELDS)]
        reset = [f"    f{k} = 0;" for k in range(FIELDS)]
        self.calls = 0
        run = ["public static void run(int m) {", "    M = m;", *reset, "    Node n = new Node(1);",
               *[f"    {'n.' if self.inside[i] else ''}m{i}({i}, n);" for i in range(METHODS)], *[f"    Runner.at({380 + k}, f{k});" for k in range(FIELDS)], "}"]
        place = lambda parts: ["    " + x for part in parts for x in [*part, ""]]
        sources = [[f"static int s{k}() {{", f"    return Main.M == {100 + k} ? {self.r.randrange(4, 9)} : {self.r.randrange(4)};", "}"] for k in range(self.sources)]
        return "\n".join([f"package {package};", "", "public class Main {", "    static int M;", *["    " + x for x in fields], "",
                          *place([run] + [b for i, b in enumerate(bodies) if not self.inside[i]]), "}", "", "class Node {", "    int a;", "    int b = 2;", "    int c, d, e = 1, f;", "",
                          "    Node(int a) {", "        this.a = a;", "    }", "", *place([b for i, b in enumerate(bodies) if self.inside[i]]), "}",
                          "", "class Src {", *place(sources), "}", ""])


def main():
    count, seed = int(sys.argv[1]) if len(sys.argv) > 1 else 40, int(sys.argv[2]) if len(sys.argv) > 2 else 1
    texts = [Program(random.Random(seed * 100003 + p)).text(f"p{p}") for p in range(count)]
    with tempfile.TemporaryDirectory() as tmp:
        for p, text in enumerate(texts):
            (Path(tmp) / f"p{p}").mkdir()
            (Path(tmp) / f"p{p}" / "Main.java").write_text(text.replace("Runner.at(", "sink.Runner.at("))
        (Path(tmp) / "sink").mkdir()
        (Path(tmp) / "sink" / "Runner.java").write_text("package sink;\n" + RUNNER)
        files = [str(x) for x in Path(tmp).rglob("*.java")]
        built = subprocess.run(["javac", "-nowarn", "-d", tmp, *files], capture_output=True, text=True, timeout=110)
        wrong = {line.split("/p")[-1].split("/")[0] for line in built.stderr.splitlines() if ": error:" in line}
        if wrong:                                         # the generator can write code that the compiler rejects, for example unreachable statements
            files = [f for f in files if f.split("/p")[-1].split("/")[0] not in wrong]
            subprocess.run(["javac", "-nowarn", "-d", tmp, *files], capture_output=True, text=True, timeout=110, check=True)
        right = [p for p in range(count) if str(p) not in wrong]
        done = subprocess.run(["java", "-XX:TieredStopAtLevel=1", "-XX:+UseSerialGC", "-Xmx256m", "-cp", tmp, "sink.Runner", str(METHODS), ",".join(map(str, right))],
                              capture_output=True, text=True, timeout=110)
        if done.returncode:
            raise SystemExit(done.stderr[-1500:])
        traces = {(int(a), int(m)): hashes for a, m, *hashes in map(str.split, done.stdout.splitlines())}
    changed = missed = pairs = taken = 0
    for p, text in enumerate(texts):
        if (p, -1) not in traces:
            continue
        data = text.replace("Runner.at(", "sink.Runner.at(").encode()
        snap = Snapshot([("Main.java", javafacts.parse(data))])
        snap.build(False)
        graph = FlowGraph(snap, [flowfacts.parse(data)])
        ids = {snap.m(m)[M_NAME]: m for m in range(snap.n)}
        for line, code in enumerate(text.split("\n"), 1):
            if "Runner.at(" not in code:
                continue
            site = int(code.split("Runner.at(")[1].split(",")[0])
            owner = max((m for m in range(snap.n) if snap.m(m)[4] <= line <= snap.m(m)[5]), key=lambda m: snap.m(m)[4])
            cost = graph.slice([(owner, line, True, 0.0)], limit=1e9, budget=10 ** 9)
            for name, i in [(f"m{i}", i) for i in range(METHODS)] + [(x, 100 + int(x[1:])) for x in ids if x[0] == "s"]:
                pairs += 1
                taken += ids[name] in cost
                if traces[p, i][site] != traces[p, -1][site]:
                    changed += 1
                    if ids[name] not in cost:
                        missed += 1
                        if missed <= 5:
                            print(f"MISSED: program {p}, seed {seed}: line {line} {code.strip()} depends on {name}")
                            Path(f"/tmp/core_{seed}_{p}.java").write_text(text)
    print(f"programs {count}, rejected by the compiler {len(wrong)}; pairs of a log line and a method {pairs}, a new body changes the line in {changed}, "
          f"the slice has the method in {taken}; missed {missed}")
    return bool(missed)


if __name__ == "__main__":
    sys.exit(main())
