#!/usr/bin/env python3
"""Which lines and branches of the graph code the programs use, and which node kinds of the grammar they contain.

coverage.py KEPT PROGRAMS OUT.json     KEPT: programs with answers (fuzz.py run ... keep=KEPT); compared with the programs of ../cases"""

import dis
import gzip
import json
import sys
import types
from collections import Counter
from pathlib import Path

import fuzz
import flowfacts
import flowgraph
import javafacts
import prune
import snapshot
from tree_sitter import Parser

M = sys.monitoring
TOOL = 3
MODULES = (javafacts, snapshot, flowfacts, flowgraph, prune)


class Watch:
    def __init__(self):
        self.lines, self.branches = set(), set()
        M.use_tool_id(TOOL, "graph")
        M.register_callback(TOOL, M.events.LINE, self.line)
        M.register_callback(TOOL, M.events.BRANCH, self.branch)
        self.files = {m.__file__: m.__name__ for m in MODULES}
        M.set_events(TOOL, M.events.LINE | M.events.BRANCH)

    def line(self, code, n):
        if code.co_filename in self.files:
            self.lines.add((self.files[code.co_filename], n))
        return M.DISABLE

    def branch(self, code, at, to):
        if code.co_filename not in self.files:
            return M.DISABLE
        self.branches.add((self.files[code.co_filename], code.co_qualname, code.co_firstlineno, at, to > at + 4))

    def fresh(self):
        got = self.lines, self.branches
        self.lines, self.branches = set(), set()
        M.restart_events()
        return got


def everything():
    """All lines and all branch directions of the functions."""
    lines, branches = set(), set()
    for m in MODULES:
        stack = [c for c in compile(Path(m.__file__).read_text(), m.__file__, "exec").co_consts if isinstance(c, types.CodeType)]
        while stack:
            c = stack.pop()
            stack += [x for x in c.co_consts if isinstance(x, types.CodeType)]
            if not c.co_flags & 1:                         # the body of a class runs at import
                continue
            lines |= {(m.__name__, n) for _, _, n in c.co_lines() if n and n != c.co_firstlineno}
            for i in dis.get_instructions(c):
                if i.opname.startswith(("POP_JUMP", "FOR_ITER")):
                    branches |= {(m.__name__, c.co_qualname, c.co_firstlineno, i.offset, way) for way in (False, True)}
    return lines, branches


def kinds(sources, out):
    for s in sources:
        stack = [Parser(javafacts.LANG).parse(s.encode()).root_node]
        while stack:
            n = stack.pop()
            if n.is_named:
                out[n.type] += 1
            stack.extend(n.children)


def main():
    kept, most, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    import check_cases
    watch = Watch()
    seen, node = {}, {"cases": Counter(), "random": Counter()}
    for folder in sorted(p for p in (fuzz.FLOW / "cases").iterdir() if p.is_dir()):
        check_cases.check(folder)
        kinds([p.read_text() for p in folder.rglob("*.java")], node["cases"])
    seen["cases"] = watch.fresh()
    steps, count = [], 0
    for line in gzip.open(kept, "rt"):
        x = json.loads(line)
        try:
            q = fuzz.Program(x["files"])
            fuzz.judge(q, x["plan"], x["answer"], x["seed"])
        except Exception as e:
            print(x["seed"], repr(e))
        kinds(q.plain.values(), node["random"])
        count += 1
        if count in (10, 30, 100, 300, 1000, 3000):
            steps.append((count, len(watch.lines), len(watch.branches)))
        if count == most:
            break
    seen["random"] = watch.fresh()
    lines, branches = everything()
    report = {"programs": count, "growth": steps, "files": {}}
    for m in MODULES:
        n = m.__name__
        mine = lambda xs: {x for x in xs if x[0] == n}
        report["files"][n] = {"lines": len(mine(lines)), "branches": len(mine(branches)), **{
            who: [len(mine(a & lines)), len(mine(b & branches))] for who, (a, b) in seen.items()},
            "lines only in cases": sorted(x[1] for x in mine((seen["cases"][0] - seen["random"][0]) & lines)),
            "lines never": sorted(x[1] for x in mine(lines - seen["cases"][0] - seen["random"][0]))}
    named = {javafacts.LANG.node_kind_for_id(i) for i in range(javafacts.LANG.node_kind_count) if javafacts.LANG.node_kind_is_named(i) and javafacts.LANG.node_kind_is_visible(i)}
    report["kinds"] = {"all": len(named), "random": len(named & set(node["random"])), "cases": len(named & set(node["cases"])), "missing": sorted(named - set(node["random"]))}
    Path(out).write_text(json.dumps(report, indent=1))
    print(json.dumps({k: v for k, v in report.items()}, indent=None)[:6000])


if __name__ == "__main__":
    sys.setrecursionlimit(5000)
    main()
