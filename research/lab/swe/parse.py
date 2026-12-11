"""AST summaries of Python files (never executes code) and identifier tokenisation."""
import ast
import re
import sys
import warnings
from collections import Counter

import numpy as np

sys.setrecursionlimit(6000)

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
CAMEL = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+")

EXCL_DIRS = {"tests", "test", "testing", "doc", "docs", "examples", "example", "benchmarks", "asv_bench", "build", "dist"}


def is_candidate(path):
    """Non-test, non-doc, non-example Python file."""
    if not path.endswith(".py"):
        return False
    parts = path.split("/")
    base = parts[-1]
    if any(p in EXCL_DIRS for p in parts[:-1]):
        return False
    if base.startswith("test_") or base.endswith("_test.py") or base in ("conftest.py", "tests.py", "test.py"):
        return False
    return True


def modname(path):
    parts = path[:-3].split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1]
    while parts and parts[0] in ("src", "lib"):
        parts = parts[1:]
    return ".".join(parts)


class Vocab:
    """Token vocabulary shared by one job. Identifiers are split on snake and camel case;
    the full lower-case identifier is kept as well when it has several parts."""

    def __init__(self):
        self.ids = {}
        self.split = {}

    def tid(self, tok):
        i = self.ids.get(tok)
        if i is None:
            i = len(self.ids)
            self.ids[tok] = i
        return i

    def ident_ids(self, ident):
        r = self.split.get(ident)
        if r is None:
            parts = [p.lower() for p in CAMEL.findall(ident)]
            toks = {p for p in parts if len(p) >= 2}
            if len(parts) > 1:
                full = ident.lower().strip("_")
                if len(full) >= 2:
                    toks.add(full)
            elif not toks:
                full = ident.lower().strip("_")
                if len(full) >= 2:
                    toks.add(full)
            r = tuple(self.tid(t) for t in sorted(toks))
            self.split[ident] = r
        return r

    def count(self, text, extra=""):
        c = Counter(IDENT.findall(text))
        if extra:
            c.update(IDENT.findall(extra))
        out = Counter()
        for ident, n in c.items():
            for i in self.ident_ids(ident):
                out[i] += n
        if not out:
            return np.zeros(0, np.int32), np.zeros(0, np.int32)
        cols = np.fromiter(out.keys(), np.int32, len(out))
        data = np.fromiter(out.values(), np.int32, len(out))
        return cols, data


def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        d = dotted(node.value)
        return d + "." + node.attr if d else None
    return None


def call_key(c):
    f = c.func
    if isinstance(f, ast.Name):
        return ("n", f.id)
    if isinstance(f, ast.Attribute):
        v = f.value
        if isinstance(v, ast.Name):
            if v.id in ("self", "cls"):
                return ("s", f.attr)
            return ("a", v.id, f.attr)
        if isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "super":
            return ("s", f.attr)
        d = dotted(v)
        if d:
            return ("d", d, f.attr)
        return ("x", f.attr)
    return None


class _Walker:
    def __init__(self):
        self.nodes = []
        self.imports = []
        self.modcalls = []

    def walk(self, node, parent, cls, calls):
        for ch in ast.iter_child_nodes(node):
            t = type(ch)
            if t is ast.FunctionDef or t is ast.AsyncFunctionDef:
                idx = len(self.nodes)
                start = min([ch.lineno] + [d.lineno for d in ch.decorator_list])
                qual = self.nodes[parent]["qual"] + "." + ch.name if parent >= 0 else ch.name
                self.nodes.append({"k": "f", "name": ch.name, "qual": qual, "parent": parent, "cls": cls,
                                   "start": start, "end": ch.end_lineno or ch.lineno, "calls": []})
                self.walk(ch, idx, -1, self.nodes[idx]["calls"])
            elif t is ast.ClassDef:
                idx = len(self.nodes)
                start = min([ch.lineno] + [d.lineno for d in ch.decorator_list])
                qual = self.nodes[parent]["qual"] + "." + ch.name if parent >= 0 else ch.name
                bases = [b for b in (dotted(x) for x in ch.bases) if b]
                self.nodes.append({"k": "c", "name": ch.name, "qual": qual, "parent": parent, "cls": cls,
                                   "start": start, "end": ch.end_lineno or ch.lineno, "calls": [], "bases": bases})
                self.walk(ch, idx, idx, self.nodes[idx]["calls"])
            else:
                if t is ast.Call:
                    k = call_key(ch)
                    if k:
                        calls.append(k)
                elif t is ast.Import:
                    for a in ch.names:
                        self.imports.append(("imp", a.name, a.asname))
                elif t is ast.ImportFrom:
                    self.imports.append(("from", ch.level or 0, ch.module or "", [(a.name, a.asname) for a in ch.names]))
                self.walk(ch, parent, cls, calls)


def summarize(src, vocab):
    """Return a path-independent summary of one file. Unparsable files get no nodes
    but still get file-level tokens."""
    fcols, fdata = vocab.count(src)
    out = {"nodes": [], "imports": [], "modcalls": [], "parsed": False,
           "file_tok": (fcols, fdata, int(fdata.sum())), "fn_tok": None, "n_lines": src.count("\n") + 1}
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(src)
        w = _Walker()
        w.walk(tree, -1, -1, w.modcalls)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return out
    lines = src.split("\n")
    rows, cols, data, lens = [], [], [], []
    k = 0
    for n in w.nodes:
        n["calls"] = sorted(set(n["calls"]))
        if n["k"] == "f":
            text = "\n".join(lines[n["start"] - 1:n["end"]])
            c, d = vocab.count(text, n["qual"].replace(".", " "))
            rows.append(np.full(len(c), k, np.int32))
            cols.append(c)
            data.append(d)
            lens.append(int(d.sum()))
            n["fi"] = k
            k += 1
    out.update(nodes=w.nodes, imports=w.imports, modcalls=sorted(set(w.modcalls)), parsed=True)
    if k:
        out["fn_tok"] = (np.concatenate(rows), np.concatenate(cols), np.concatenate(data), np.array(lens, np.int64), k)
    return out
