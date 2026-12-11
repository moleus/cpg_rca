"""Static code graphs of one Python program, built from `ast` only (no Joern).

Used by the round-2 hidden-fault study (hidden.py). All graphs describe the
ORIGINAL program; mutants keep every line number, so the graphs stay valid.

- Call graph: resolved internal calls. Resolution rules: `self.m(...)` -> the
  method m of the same class; `x.m(...)` where `x = C(...)` in the same
  function -> C.m; `C(...)` -> C.__init__. Edges caller -> callee, with the
  statement line of each call site.
- Supergraph: a statement-level control-flow graph per function (if/else,
  loops with break/continue, try/except with an edge from every statement of
  the try body that can raise to the handlers, return, raise), joined by call
  edges (call site -> callee entry) and return edges (callee exit -> the
  call site's successors; callee exceptional exit -> the call site's handlers).
  Context-insensitive.
- Dependence graph: statement s -> statement t means "s may read a value that
  t wrote". Edge types:
    var     intraprocedural def-use of a local name (flow-insensitive);
    param   parameters of g (defined on the def line of g) -> call sites of g;
    ret     a statement that uses the value of a call of g -> return lines of g;
    field   read of attribute name a -> every write of attribute a (any class);
    key     read of dict key "k" (x["k"], x.get("k")) -> every write of key "k"
            (x["k"] = ..., {"k": ...});
    global  read of a module constant -> its definition;
    control a statement -> the innermost enclosing branch/loop/handler header;
            a top-level statement of g -> the call sites of g.
  Families: data = var, field, key, global; call = param, ret; control;
  shared = field, key (state shared between functions and requests);
  local = var, global, param, ret.
- Log-site catalog: every logger call, its statement line and literal.
- `rewired(seed)`: a copy with every edge type rewired by directed double edge
  swaps (a->b, c->d => a->d, c->b), which keeps the in- and out-degree of
  every node (negative control).
"""

from __future__ import annotations

import ast
import random
import re
from collections import defaultdict, deque

from research.lab.mutation.mutate import is_log_call

MUTATORS = frozenset({"append", "pop", "update", "remove", "add", "clear", "extend", "setdefault",
                      "insert", "discard", "popitem"})
DATA_TYPES = ("var", "field", "key", "global")
CALL_TYPES = ("param", "ret")
CONTROL_TYPES = ("control",)
EDGE_FAMILIES = {
    "data+call": DATA_TYPES + CALL_TYPES,
    "data": DATA_TYPES,
    "call": CALL_TYPES,
    "control": CONTROL_TYPES,
    "all": DATA_TYPES + CALL_TYPES + CONTROL_TYPES,
    "shared": ("field", "key"),
    "local": ("var", "global", "param", "ret"),
}
_MASK_DIGITS = re.compile(r"\d+")


def mask_template(text: str) -> str:
    """Same masking as localize.mask for numbers; '{}' placeholders become '<*>'."""
    text = text.replace("{}", "<*>")
    text = _MASK_DIGITS.sub("<*>", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def bfs(adjacency, sources) -> dict:
    """Hop distance from any source along adjacency (dict node -> iterable of nodes)."""
    dist = {s: 0 for s in sources}
    queue = deque(dist)
    while queue:
        node = queue.popleft()
        for nxt in adjacency.get(node, ()):
            if nxt not in dist:
                dist[nxt] = dist[node] + 1
                queue.append(nxt)
    return dist


def rewire_edges(edges: list[tuple], seed: int, swaps_per_edge: int = 10) -> list[tuple]:
    """Directed double edge swaps; keeps every node's in- and out-degree. No self loops or duplicates."""
    edges = list(edges)
    if len(edges) < 2:
        return edges
    rng = random.Random(seed)
    present = set(edges)
    for _ in range(swaps_per_edge * len(edges)):
        i, j = rng.randrange(len(edges)), rng.randrange(len(edges))
        (a, b), (c, d) = edges[i], edges[j]
        if i == j or a == d or c == b or (a, d) in present or (c, b) in present:
            continue
        present.discard((a, b))
        present.discard((c, d))
        present.add((a, d))
        present.add((c, b))
        edges[i], edges[j] = (a, d), (c, b)
    return edges


class CodeGraph:
    def __init__(self, program):
        self.program = program
        self.functions = dict(program.functions)
        self.classes = sorted({name.split(".")[0] for name in self.functions if "." in name})
        self.methods_of: dict[str, dict[str, str]] = defaultdict(dict)
        for name in self.functions:
            if "." in name:
                cls, short = name.split(".", 1)
                self.methods_of[cls][short] = name
        self.universe = list(program.universe)
        self.function_of = dict(program.function_of)
        self.lines_of: dict[str, list[int]] = defaultdict(list)
        for line in self.universe:
            self.lines_of[self.function_of[line]].append(line)
        self.def_line = {name: fn.lineno for name, fn in self.functions.items()}
        self.stmt_nodes: dict[int, ast.AST] = {}
        for name, fn in self.functions.items():
            for node in ast.walk(fn):
                if isinstance(node, (ast.stmt, ast.ExceptHandler)) and node is not fn \
                        and node.lineno in self.function_of and not program._is_docstring(node):
                    self.stmt_nodes.setdefault(node.lineno, node)
        self._calls()
        self._log_sites()
        self._guards()
        self._supergraph()
        self._dependences()

    # ── calls ───────────────────────────────────────────────────────────────

    def _local_types(self, fn) -> dict[str, str]:
        types = {}
        for node in ast.walk(fn):
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Call)
                    and isinstance(node.value.func, ast.Name) and node.value.func.id in self.methods_of):
                types[node.targets[0].id] = node.value.func.id
        return types

    def resolve(self, call: ast.Call, cls: str | None, types: dict) -> str | None:
        func = call.func
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            owner = cls if func.value.id == "self" else types.get(func.value.id)
            if owner is not None:
                return self.methods_of.get(owner, {}).get(func.attr)
        if isinstance(func, ast.Name):
            if func.id in self.methods_of:
                return self.methods_of[func.id].get("__init__")
            if func.id in self.functions:
                return func.id
        return None

    def _calls(self):
        self.call_sites: list[tuple[str, int, str, ast.Call]] = []  # (caller, stmt line, callee, node)
        for name, fn in self.functions.items():
            cls = name.split(".")[0] if "." in name else None
            types = self._local_types(fn)
            for node in ast.walk(fn):
                if isinstance(node, ast.Call):
                    callee = self.resolve(node, cls, types)
                    if callee is not None:
                        line = self.program.enclosing_stmt_line(node)
                        self.call_sites.append((name, line, callee, node))
        self._set_call_edges([(a, b, line) for a, line, b, _ in self.call_sites])
        und: dict[str, set] = defaultdict(set)
        for a, _, b, _ in self.call_sites:
            und[a].add(b)
            und[b].add(a)
        self.hops = {name: bfs(und, [name]) for name in self.function_names()}

    def _set_call_edges(self, edges):
        self.call_edges = list(edges)  # (caller, callee, call line)
        self.callees: dict[str, list[tuple[str, int]]] = defaultdict(list)
        self.callers: dict[str, list[tuple[str, int]]] = defaultdict(list)
        for a, b, line in self.call_edges:
            self.callees[a].append((b, line))
            self.callers[b].append((a, line))

    def function_names(self) -> list[str]:
        return sorted(set(self.function_of.values()))

    def hop(self, a: str, b: str) -> float:
        """Undirected call-graph distance between two functions ('<module>' handled by the caller)."""
        return self.hops.get(a, {}).get(b, float("inf"))

    def readers_of_constant(self, name: str) -> list[str]:
        readers = set()
        for fname, fn in self.functions.items():
            for node in ast.walk(fn):
                if isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, ast.Load):
                    readers.add(fname)
        return sorted(readers)

    # ── log sites ───────────────────────────────────────────────────────────

    def _log_sites(self):
        self.log_sites: dict[int, dict] = {}
        for name, fn in self.functions.items():
            for node in ast.walk(fn):
                if not is_log_call(node) or not node.args:
                    continue
                arg = node.args[0]
                literal = None
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    literal = arg.value
                elif (isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute)
                      and arg.func.attr == "format" and isinstance(arg.func.value, ast.Constant)
                      and isinstance(arg.func.value.value, str)):
                    literal = arg.func.value.value
                if literal is None:
                    continue
                line = self.program.enclosing_stmt_line(node)
                self.log_sites[line] = {"function": name, "literal": literal, "level": node.func.attr.upper(),
                                        "template": mask_template(literal)}
        self.active_sites = set(self.log_sites)
        self._site_cache: dict[str, tuple] = {}
        self.must_log = set()  # functions with a log statement at the top level of the body
        for line, site in self.log_sites.items():
            fn = self.functions[site["function"]]
            if any(stmt.lineno == line for stmt in fn.body):
                self.must_log.add(site["function"])

    def set_active_sites(self, lines=None):
        """Treat only these log statement lines as log sites (log-density sweep). None: all."""
        self.active_sites = set(self.log_sites) if lines is None else set(lines) & set(self.log_sites)
        self._site_cache = {}
        self.must_log = set()
        for line in self.active_sites:
            site = self.log_sites[line]
            if any(stmt.lineno == line for stmt in self.functions[site["function"]].body):
                self.must_log.add(site["function"])

    def sites(self, message: str) -> tuple[int, ...]:
        """Log statement lines that can print this message (exact template first, then substring)."""
        if message in self._site_cache:
            return self._site_cache[message]
        text = mask_template(message)
        exact = [line for line in sorted(self.active_sites) if self.log_sites[line]["template"] == text]
        if not exact:
            parts = [p.strip(" ,:;.") for p in text.split("<*>")]
            parts = [p for p in parts if p]
            if parts:
                needle = max(parts, key=len)
                exact = [line for line in sorted(self.active_sites) if needle in self.log_sites[line]["template"]]
        self._site_cache[message] = tuple(exact)
        return self._site_cache[message]

    # ── guards (enclosing branch headers) ───────────────────────────────────

    def _guards(self):
        self.guards: dict[int, list[int]] = {}  # stmt line -> enclosing headers, innermost first
        self.parent_header: dict[int, int | None] = {}

        def walk(stmts, chain):
            for stmt in stmts:
                if stmt.lineno not in self.function_of or self.program._is_docstring(stmt):
                    continue
                self.guards[stmt.lineno] = list(chain)
                self.parent_header[stmt.lineno] = chain[0] if chain else None
                inner = [stmt.lineno] + chain
                for field in ("body", "orelse", "finalbody"):
                    block = getattr(stmt, field, None)
                    if isinstance(block, list) and block and isinstance(block[0], ast.stmt):
                        walk(block, inner if not isinstance(stmt, ast.Try) else chain)
                for handler in getattr(stmt, "handlers", []) or []:
                    self.guards[handler.lineno] = list(chain)
                    self.parent_header[handler.lineno] = chain[0] if chain else None
                    walk(handler.body, [handler.lineno] + chain)

        for fn in self.functions.values():
            walk(fn.body, [])

    # ── supergraph ──────────────────────────────────────────────────────────

    @staticmethod
    def _may_raise(stmt) -> bool:
        if isinstance(stmt, ast.If):
            parts = [stmt.test]
        elif isinstance(stmt, ast.While):
            parts = [stmt.test]
        elif isinstance(stmt, ast.For):
            parts = [stmt.iter]
        elif isinstance(stmt, ast.With):
            parts = [item.context_expr for item in stmt.items]
        elif isinstance(stmt, (ast.Try, ast.ExceptHandler, ast.Pass, ast.Break, ast.Continue)):
            return False
        else:
            parts = [stmt]
        return any(isinstance(n, (ast.Call, ast.Subscript, ast.Raise, ast.BinOp, ast.Attribute))
                   for p in parts for n in ast.walk(p))

    def _supergraph(self):
        intra: dict = defaultdict(set)
        exc: dict = defaultdict(set)
        self.entry, self.exit, self.exc_exit = {}, {}, {}

        def seq(stmts, follow, ctx):
            nxt = follow
            for stmt in reversed(stmts):
                if stmt.lineno not in self.function_of or self.program._is_docstring(stmt):
                    continue
                nxt = one(stmt, nxt, ctx)
            return nxt

        def one(stmt, follow, ctx):
            n = stmt.lineno
            intra.setdefault(n, set())
            if self._may_raise(stmt) or isinstance(stmt, ast.Raise):
                exc[n].update(ctx["handlers"])
            if isinstance(stmt, ast.If):
                intra[n].add(seq(stmt.body, follow, ctx))
                intra[n].add(seq(stmt.orelse, follow, ctx) if stmt.orelse else follow)
            elif isinstance(stmt, (ast.For, ast.While)):
                after = seq(stmt.orelse, follow, ctx) if stmt.orelse else follow
                inner = dict(ctx, brk=follow, cont=n)
                intra[n].add(seq(stmt.body, n, inner))
                intra[n].add(after)
            elif isinstance(stmt, ast.Try):
                final = seq(stmt.finalbody, follow, ctx) if stmt.finalbody else follow
                handlers = []
                for handler in stmt.handlers:
                    intra[handler.lineno].add(seq(handler.body, final, ctx))
                    exc[handler.lineno].update(ctx["handlers"])  # type does not match: propagate
                    handlers.append(handler.lineno)
                after = seq(stmt.orelse, final, ctx) if stmt.orelse else final
                intra[n].add(seq(stmt.body, after, dict(ctx, handlers=handlers or ctx["handlers"])))
            elif isinstance(stmt, ast.With):
                intra[n].add(seq(stmt.body, follow, ctx))
            elif isinstance(stmt, ast.Return):
                intra[n].add(ctx["exit"])
            elif isinstance(stmt, ast.Raise):
                pass
            elif isinstance(stmt, ast.Break):
                intra[n].add(ctx["brk"])
            elif isinstance(stmt, ast.Continue):
                intra[n].add(ctx["cont"])
            else:
                intra[n].add(follow)
            return n

        for name, fn in self.functions.items():
            entry, exit_, exc_exit = (name, "entry"), (name, "exit"), (name, "exc")
            self.entry[name], self.exit[name], self.exc_exit[name] = entry, exit_, exc_exit
            ctx = {"handlers": [exc_exit], "exit": exit_, "brk": None, "cont": None}
            first = seq(fn.body, exit_, ctx)
            intra[entry].add(first)
            intra.setdefault(exit_, set())
            intra.setdefault(exc_exit, set())
        typed: dict[str, list] = {"intra": [], "call": [], "return": []}
        for a, targets in intra.items():
            typed["intra"] += [(a, b) for b in targets if b is not None]
        for a, targets in exc.items():
            typed["intra"] += [(a, b) for b in targets if b is not None]
        for caller, line, callee, _ in self.call_sites:
            typed["call"].append((line, self.entry[callee]))
            for nxt in intra.get(line, ()):
                typed["return"].append((self.exit[callee], nxt))
            for handler in exc.get(line, ()):
                typed["return"].append((self.exc_exit[callee], handler))
        self._set_supergraph({k: sorted(set(v), key=repr) for k, v in typed.items()})

    def _set_supergraph(self, typed):
        self.cfg_edges = typed
        self.succ: dict = defaultdict(set)
        self.pred: dict = defaultdict(set)
        for edges in typed.values():
            for a, b in edges:
                self.succ[a].add(b)
                self.pred[b].add(a)
        self._chop_cache: dict = {}

    def chop(self, last: tuple, targets: tuple) -> list[int]:
        """Statement lines on a supergraph path from a last site to a target site.

        Order: backward distance to the nearest target, then forward distance
        from the last site, then line. Without last sites: the backward cone of
        the targets; without targets: the forward cone of the last sites.
        """
        key = (last, targets)
        if key in self._chop_cache:
            return self._chop_cache[key]
        fwd = bfs(self.succ, [s for s in last if s in self.succ or s in self.pred]) if last else None
        back = bfs(self.pred, list(targets)) if targets else None
        keyed = []
        for node in set(fwd or {}) | set(back or {}):
            if not isinstance(node, int) or node in targets or node in last:
                continue
            if fwd is not None and node not in fwd:
                continue
            if back is not None and node not in back:
                continue
            keyed.append(((back[node] if back is not None else 0, fwd[node] if fwd is not None else 0, node), node))
        keyed.sort()
        result = [node for _, node in keyed]
        self._chop_cache[key] = result
        return result

    # ── dependence graph ────────────────────────────────────────────────────

    def _keys_load(self, expr, fn_name, uses: set, defs: set):
        """Collect read keys of an expression (and writes by mutating calls)."""
        if expr is None:
            return
        # x.m(...) reads x, not a field named m
        called = {id(node.func) for node in ast.walk(expr)
                  if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)}
        for node in ast.walk(expr):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id != "self":
                if node.id.isupper():
                    uses.add(("global", node.id))
                else:
                    uses.add(("var", fn_name, node.id))
            elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load) and id(node) not in called:
                uses.add(("field", node.attr))
            elif isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load):
                key = node.slice
                if isinstance(key, ast.Constant) and isinstance(key.value, str):
                    uses.add(("key", key.value))
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                method = node.func.attr
                if method in ("get", "pop", "setdefault") and node.args and isinstance(node.args[0], ast.Constant) \
                        and isinstance(node.args[0].value, str):
                    uses.add(("key", node.args[0].value))
                if method in MUTATORS:
                    defs.update(self._base_keys(node.func.value, fn_name))
            elif isinstance(node, ast.Dict):
                for key in node.keys:
                    if isinstance(key, ast.Constant) and isinstance(key.value, str):
                        defs.add(("key", key.value))

    def _base_keys(self, target, fn_name) -> set:
        """Keys written when `target` (or something inside it) is modified."""
        keys = set()
        node = target
        while isinstance(node, ast.Subscript):
            if isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
                keys.add(("key", node.slice.value))
            node = node.value
        if isinstance(node, ast.Attribute):
            keys.add(("field", node.attr))
        elif isinstance(node, ast.Name) and node.id != "self":
            keys.add(("var", fn_name, node.id))
        return keys

    def _store(self, target, fn_name, uses: set, defs: set):
        if isinstance(target, ast.Name):
            defs.add(("var", fn_name, target.id))
        elif isinstance(target, (ast.Tuple, ast.List)):
            for element in target.elts:
                self._store(element, fn_name, uses, defs)
        elif isinstance(target, ast.Attribute):
            defs.add(("field", target.attr))
            if not (isinstance(target.value, ast.Name) and target.value.id == "self"):
                self._keys_load(target.value, fn_name, uses, defs)
        elif isinstance(target, ast.Subscript):
            defs.update(self._base_keys(target, fn_name))
            self._keys_load(target.slice, fn_name, uses, defs)
            base = target.value
            while isinstance(base, ast.Subscript):
                self._keys_load(base.slice, fn_name, uses, defs)
                base = base.value
            if isinstance(base, ast.Name) and base.id != "self":
                uses.add(("var", fn_name, base.id))

    def stmt_keys(self, line: int) -> tuple[set, set]:
        node = self.stmt_nodes.get(line)
        fn_name = self.function_of.get(line)
        uses, defs = set(), set()
        if node is None:
            if fn_name == "<module>":
                for top in self.program.module_constants:
                    if top.lineno == line:
                        defs.add(("global", top.targets[0].id))
            elif fn_name in self.functions and self.def_line[fn_name] == line:
                fn = self.functions[fn_name]
                for arg in fn.args.args + fn.args.kwonlyargs:
                    if arg.arg != "self":
                        defs.add(("var", fn_name, arg.arg))
                for default in fn.args.defaults + [d for d in fn.args.kw_defaults if d is not None]:
                    self._keys_load(default, fn_name, uses, defs)
            return uses, defs
        load = lambda e: self._keys_load(e, fn_name, uses, defs)  # noqa: E731
        if isinstance(node, (ast.If, ast.While)):
            load(node.test)
        elif isinstance(node, ast.For):
            load(node.iter)
            self._store(node.target, fn_name, uses, defs)
        elif isinstance(node, ast.With):
            for item in node.items:
                load(item.context_expr)
                if item.optional_vars is not None:
                    self._store(item.optional_vars, fn_name, uses, defs)
        elif isinstance(node, ast.ExceptHandler):
            load(node.type)
            if node.name:
                defs.add(("var", fn_name, node.name))
        elif isinstance(node, ast.Try):
            pass
        elif isinstance(node, ast.Assign):
            load(node.value)
            for target in node.targets:
                self._store(target, fn_name, uses, defs)
        elif isinstance(node, ast.AugAssign):
            load(node.value)
            self._store(node.target, fn_name, uses, defs)
            target = node.target
            if isinstance(target, ast.Name):
                uses.add(("var", fn_name, target.id))
            elif isinstance(target, ast.Attribute):
                uses.add(("field", target.attr))
        elif isinstance(node, ast.AnnAssign):
            load(node.value)
            self._store(node.target, fn_name, uses, defs)
        elif isinstance(node, ast.Delete):
            for target in node.targets:
                self._store(target, fn_name, uses, defs)
        else:
            load(node)
        return uses, defs

    def _dependences(self):
        stmt_lines = [line for line in self.universe]
        self.uses: dict[int, set] = {}
        self.defs: dict[int, set] = {}
        writers: dict[tuple, list[int]] = defaultdict(list)
        for line in stmt_lines:
            uses, defs = self.stmt_keys(line)
            self.uses[line], self.defs[line] = uses, defs
            for key in defs:
                writers[key].append(line)
        edges: dict[str, set] = {t: set() for t in DATA_TYPES + CALL_TYPES + CONTROL_TYPES}
        for line in stmt_lines:
            for key in self.uses[line]:
                kind = key[0]
                for writer in writers.get(key, ()):
                    if writer != line:
                        edges[kind].add((line, writer))
        # interprocedural: parameters and return values
        returns: dict[str, list[int]] = defaultdict(list)
        for line, node in self.stmt_nodes.items():
            if isinstance(node, ast.Return) and node.value is not None:
                returns[self.function_of[line]].append(line)
        for caller, line, callee, call in self.call_sites:
            if callee in self.def_line:
                edges["param"].add((self.def_line[callee], line))
            node = self.stmt_nodes.get(line)
            value_used = not (isinstance(node, ast.Expr) and node.value is call)
            if value_used:
                for ret in returns.get(callee, ()):
                    edges["ret"].add((line, ret))
        # control: innermost enclosing header; top-level statements -> call sites of the function
        callers_lines: dict[str, list[int]] = defaultdict(list)
        for caller, line, callee, _ in self.call_sites:
            callers_lines[callee].append(line)
        for line in stmt_lines:
            header = self.parent_header.get(line)
            if header is not None:
                edges["control"].add((line, header))
            elif line in self.guards:  # top level of a function body
                for site in callers_lines.get(self.function_of[line], ()):
                    edges["control"].add((line, site))
        self._set_dependences({k: sorted(v) for k, v in edges.items()})

    def _set_dependences(self, typed):
        self.dep_edges = typed
        self.deps: dict[str, dict[int, set]] = {}
        for kind, edges in typed.items():
            adjacency: dict[int, set] = defaultdict(set)
            for a, b in edges:
                adjacency[a].add(b)
            self.deps[kind] = adjacency
        self._adj_cache: dict = {}

    def dep_adjacency(self, family: str) -> dict:
        if family not in self._adj_cache:
            merged: dict[int, set] = defaultdict(set)
            for kind in EDGE_FAMILIES[family]:
                for a, targets in self.deps.get(kind, {}).items():
                    merged[a] |= targets
            self._adj_cache[family] = merged
        return self._adj_cache[family]

    # ── negative control ────────────────────────────────────────────────────

    def rewired(self, seed: int, types: tuple | None = None) -> "CodeGraph":
        """Same nodes, log sites and statement facts; edges rewired (degree-preserving).

        types=None: every edge type of every graph. types=("field", "key"): only those
        dependence edge types (the call graph and the supergraph stay as they are), so
        every shared-state writer keeps its number of readers but the reader-writer
        pairing is destroyed.
        """
        clone = object.__new__(CodeGraph)
        clone.__dict__.update(self.__dict__)
        clone._site_cache = {}
        if types is None:
            calls = rewire_edges([(a, b) for a, b, _ in self.call_edges], seed)
            clone._set_call_edges([(a, b, line) for (a, b), (_, _, line) in zip(calls, self.call_edges)])
            clone._set_supergraph({kind: rewire_edges(edges, seed + 101 * i)
                                   for i, (kind, edges) in enumerate(sorted(self.cfg_edges.items()))})
        clone._set_dependences({kind: rewire_edges(edges, seed + 211 * i)
                                if types is None or kind in types else list(edges)
                                for i, (kind, edges) in enumerate(sorted(self.dep_edges.items()))})
        return clone

    def in_degree(self, family: str = "data+call") -> dict:
        """Number of statements that may read a value written by each line (no edges walked later)."""
        counts: dict = defaultdict(int)
        for targets in self.dep_adjacency(family).values():
            for t in targets:
                counts[t] += 1
        return counts

    def shared_writers(self) -> set:
        """Lines that write an attribute or a dict key (state shared between functions and requests)."""
        return {line for line, defs in self.defs.items() if any(k[0] in ("field", "key") for k in defs)}

    def describe(self) -> dict:
        return {
            "functions": len(self.functions),
            "statement_lines": len(self.universe),
            "log_sites": len(self.log_sites),
            "resolved_call_sites": len(self.call_sites),
            "call_edges_distinct": len({(a, b) for a, b, _ in self.call_edges}),
            "cfg_edges": {k: len(v) for k, v in self.cfg_edges.items()},
            "dep_edges": {k: len(v) for k, v in self.dep_edges.items()},
            "must_log_functions": len(self.must_log),
        }
