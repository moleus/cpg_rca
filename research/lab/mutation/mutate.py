"""Deterministic single-change mutants of a Python program, with line-level labels.

Every mutant changes exactly one place of the program. The change is a text
edit of the exact source span of one AST node, so all other lines keep their
numbers and the code graph of the original program still describes them.

Ground truth of a mutant: (function, statement line). The statement line is
the first line of the innermost statement that contains the changed node
(for a changed `except` body it is the `except` line; for a default argument it
is the `def` line). The same statement-line mapping is used for all rankings.

Cohorts: a mutant whose changed span contains a logger call (or that removes
one) goes to cohort "log"; all others go to cohort "main". A changed log
message would tell a text search where the fault is, so the main cohort never
touches log statements.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import re
from dataclasses import asdict, dataclass, field

LOG_METHODS = frozenset({"debug", "info", "warning", "warn", "error", "exception", "critical"})
LIMIT_NAME = re.compile(r"attempt|retr|max|limit", re.IGNORECASE)
CMP_SWAP = {
    ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
    ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In,
    ast.Is: ast.IsNot, ast.IsNot: ast.Is,
}
ARITH_SWAP = {
    ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Add,
    ast.FloorDiv: ast.Mult, ast.Div: ast.Mult, ast.Mod: ast.FloorDiv,
}
OPERATORS = (
    "NEG_COND", "CMP_OP", "CONST_OFF1", "RETRY_LIMIT", "ARITH", "BOOL_OP",
    "REMOVE_RAISE", "SWALLOW_EXC", "REMOVE_CALL", "EARLY_RETURN", "VAR_REPLACE",
    "LOG_REMOVE",
)


@dataclass(frozen=True)
class Mutant:
    mid: str
    operator: str
    cohort: str
    function: str
    line: int
    node_line: int
    col: int
    description: str
    import_time: bool  # module constant or default argument: evaluated at import, not per request
    source: str = field(repr=False)

    def label(self) -> dict:
        row = asdict(self)
        row.pop("source")
        return row


def is_log_call(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in LOG_METHODS
    )


def _contains_log_call(node: ast.AST) -> bool:
    return any(is_log_call(child) for child in ast.walk(node))


class Program:
    """Source text, target functions, and the statement-line universe."""

    def __init__(self, source: str, targets: list[str], module_constants: bool = True):
        self.source = source
        self.lines = source.splitlines(keepends=True)
        self.tree = ast.parse(source)
        self.parents: dict[ast.AST, ast.AST] = {}
        for parent in ast.walk(self.tree):
            for child in ast.iter_child_nodes(parent):
                self.parents[child] = parent
        self.functions: dict[str, ast.AST] = {}
        for top in self.tree.body:
            if isinstance(top, (ast.FunctionDef, ast.AsyncFunctionDef)) and top.name in targets:
                self.functions[top.name] = top
            if isinstance(top, ast.ClassDef) and top.name in targets:
                for item in top.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        self.functions[f"{top.name}.{item.name}"] = item
        self.module_constants: list[ast.Assign] = []
        if module_constants:
            for top in self.tree.body:
                if (isinstance(top, ast.Assign) and len(top.targets) == 1
                        and isinstance(top.targets[0], ast.Name)
                        and top.targets[0].id.isupper()
                        and isinstance(top.value, ast.Constant)
                        and type(top.value.value) is int):
                    self.module_constants.append(top)
        # line -> statement line, statement line -> function
        self.stmt_line: dict[int, int] = {}
        self.function_of: dict[int, str] = {}
        for name, fn in self.functions.items():
            header_end = fn.body[0].lineno - 1
            for line in range(fn.lineno, max(fn.lineno, header_end) + 1):
                self.stmt_line[line] = fn.lineno
            self.function_of[fn.lineno] = name
            for node in ast.walk(fn):
                if node is fn or not isinstance(node, (ast.stmt, ast.ExceptHandler)):
                    continue
                if self._is_docstring(node):
                    continue
                for line in self._header_lines(node):
                    self.stmt_line[line] = node.lineno
                self.function_of[node.lineno] = name
        for node in self.module_constants:
            for line in range(node.lineno, node.end_lineno + 1):
                self.stmt_line[line] = node.lineno
            self.function_of[node.lineno] = "<module>"
        self.universe = sorted(set(self.stmt_line.values()))
        self.function_names = sorted(set(self.function_of.values()))

    def _is_docstring(self, node: ast.AST) -> bool:
        parent = self.parents.get(node)
        return (
            isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
            and isinstance(parent, (ast.FunctionDef, ast.AsyncFunctionDef))
            and parent.body and parent.body[0] is node
        )

    @staticmethod
    def _header_lines(node: ast.AST) -> range:
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.AST):
            return range(node.lineno, max(node.lineno, body[0].lineno - 1) + 1)
        return range(node.lineno, node.end_lineno + 1)

    def enclosing_stmt_line(self, node: ast.AST) -> int:
        current = node
        while current is not None:
            if isinstance(current, (ast.stmt, ast.ExceptHandler)) and current.lineno in self.function_of:
                return current.lineno
            current = self.parents.get(current)
        return self.stmt_line.get(node.lineno, node.lineno)

    def inside_log_call(self, node: ast.AST) -> bool:
        current = node
        while current is not None:
            if is_log_call(current):
                return True
            current = self.parents.get(current)
        return False

    # ── text edits that keep every line number ──────────────────────────────

    def replace_span(self, start: tuple[int, int], end: tuple[int, int], text: str) -> str:
        """Replace [start, end) given as (line, utf-8 byte column) with `text`."""
        (l1, c1), (l2, c2) = start, end
        first = self.lines[l1 - 1].encode("utf-8")
        last = self.lines[l2 - 1].encode("utf-8")
        span_lines = l2 - l1
        new_lines = text.count("\n")
        if new_lines > span_lines:
            raise ValueError("replacement has more lines than the span")
        text = text + "\n" * (span_lines - new_lines)
        merged = first[:c1].decode("utf-8") + text + last[c2:].decode("utf-8")
        return "".join(self.lines[: l1 - 1]) + merged + "".join(self.lines[l2:])

    def replace_node(self, node: ast.AST, text: str, wrap: bool = True) -> str:
        if wrap and node.end_lineno > node.lineno:
            text = "(" + text + "\n" * (node.end_lineno - node.lineno) + ")"
        return self.replace_span((node.lineno, node.col_offset),
                                 (node.end_lineno, node.end_col_offset), text)

    def replace_stmts(self, first: ast.AST, last: ast.AST, text: str = "pass") -> str:
        return self.replace_span((first.lineno, first.col_offset),
                                 (last.end_lineno, last.end_col_offset), text)


def _function_nodes(program: Program):
    for name, fn in program.functions.items():
        for node in ast.walk(fn):
            yield name, fn, node


def _locals_of(fn: ast.AST) -> list[str]:
    names = {arg.arg for arg in fn.args.args + fn.args.kwonlyargs if arg.arg != "self"}
    for node in ast.walk(fn):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.add(node.id)
        if isinstance(node, ast.ExceptHandler) and node.name:
            names.add(node.name)
    return sorted(names)


def candidate_edits(program: Program):
    """Yield (operator, function, node, new_source, description, cohort_hint)."""
    for name, fn, node in _function_nodes(program):
        in_log = program.inside_log_call(node)
        if isinstance(node, (ast.If, ast.While)) and not in_log:
            negated = ast.UnaryOp(op=ast.Not(), operand=copy.deepcopy(node.test))
            yield ("NEG_COND", name, node.test, program.replace_node(node.test, ast.unparse(negated)),
                   f"negate condition `{ast.unparse(node.test)}`", None)
        if isinstance(node, ast.Compare) and not in_log:
            for index, op in enumerate(node.ops):
                swap = CMP_SWAP.get(type(op))
                if swap is None:
                    continue
                changed = copy.deepcopy(node)
                changed.ops[index] = swap()
                yield ("CMP_OP", name, node, program.replace_node(node, ast.unparse(changed)),
                       f"`{ast.unparse(node)}` -> `{ast.unparse(changed)}`", None)
        if isinstance(node, ast.BinOp) and not in_log:
            swap = ARITH_SWAP.get(type(node.op))
            strings = any(isinstance(side, ast.Constant) and isinstance(side.value, str)
                          for side in (node.left, node.right))
            if swap is not None and not strings:
                changed = copy.deepcopy(node)
                changed.op = swap()
                yield ("ARITH", name, node, program.replace_node(node, ast.unparse(changed)),
                       f"`{ast.unparse(node)}` -> `{ast.unparse(changed)}`", None)
        if isinstance(node, ast.BoolOp) and not in_log:
            changed = copy.deepcopy(node)
            changed.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
            yield ("BOOL_OP", name, node, program.replace_node(node, ast.unparse(changed)),
                   f"`{ast.unparse(node)}` -> `{ast.unparse(changed)}`", None)
        if isinstance(node, ast.Constant) and type(node.value) is int and not in_log:
            stmt = program.parents.get(node)
            while stmt is not None and not isinstance(stmt, (ast.stmt, ast.arguments)):
                stmt = program.parents.get(stmt)
            context = [n.id for n in ast.walk(stmt) if isinstance(n, ast.Name)] if stmt else []
            if isinstance(stmt, ast.arguments):
                context = [a.arg for a in stmt.args + stmt.kwonlyargs]
            operator = "RETRY_LIMIT" if any(LIMIT_NAME.search(c) for c in context) else "CONST_OFF1"
            for delta in (1, -1):
                value = node.value + delta
                yield (operator, name, node, program.replace_node(node, repr(value)),
                       f"constant {node.value} -> {value}", None)
        if isinstance(node, ast.Raise):
            yield ("REMOVE_RAISE", name, node, program.replace_stmts(node, node),
                   f"remove `{ast.unparse(node)}`", None)
        if isinstance(node, ast.ExceptHandler):
            if not (len(node.body) == 1 and isinstance(node.body[0], ast.Pass)):
                yield ("SWALLOW_EXC", name, node,
                       program.replace_stmts(node.body[0], node.body[-1]),
                       f"empty handler `except {ast.unparse(node.type) if node.type else ''}`",
                       "log" if any(_contains_log_call(s) for s in node.body) else None)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and not program._is_docstring(node):
            if is_log_call(node.value):
                yield ("LOG_REMOVE", name, node, program.replace_stmts(node, node),
                       f"remove log `{ast.unparse(node)}`", "log")
            else:
                yield ("REMOVE_CALL", name, node, program.replace_stmts(node, node),
                       f"remove call `{ast.unparse(node)}`", None)
        if (isinstance(node, (ast.Assign, ast.AugAssign, ast.Expr))
                and node.lineno == node.end_lineno and not program._is_docstring(node)):
            text = "return None; " + ast.get_source_segment(program.source, node)
            yield ("EARLY_RETURN", name, node, program.replace_stmts(node, node, text),
                   f"return before `{ast.unparse(node)}`",
                   "log" if _contains_log_call(node) else None)
        if (isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and not in_log
                and node.id != "self"):
            parent = program.parents.get(node)
            if isinstance(parent, ast.Call) and parent.func is node:
                continue
            local = _locals_of(fn)
            if node.id not in local or len(local) < 2:
                continue
            index = local.index(node.id)
            other = local[(index + 1) % len(local)]
            yield ("VAR_REPLACE", name, node, program.replace_node(node, other, wrap=False),
                   f"variable `{node.id}` -> `{other}`", None)
    for node in program.module_constants:
        name = node.targets[0].id
        operator = "RETRY_LIMIT" if LIMIT_NAME.search(name) else "CONST_OFF1"
        for delta in (1, -1):
            value = node.value.value + delta
            yield (operator, "<module>", node.value, program.replace_node(node.value, repr(value)),
                   f"{name} = {node.value.value} -> {value}", None)


def generate(program: Program, subject: str, *, max_per_operator: int | None = None,
             operators: tuple[str, ...] = OPERATORS) -> list[Mutant]:
    """All valid, distinct single-change mutants in a deterministic order."""
    seen = {program.source}
    by_operator: dict[str, list[Mutant]] = {}
    original_lines = program.source.count("\n")
    for operator, function, node, source, description, cohort_hint in candidate_edits(program):
        if operator not in operators or source in seen:
            continue
        if source.count("\n") != original_lines:
            continue
        try:
            compile(source, "<mutant>", "exec")
        except SyntaxError:
            continue
        seen.add(source)
        line = program.enclosing_stmt_line(node)
        if isinstance(node, ast.ExceptHandler):
            line = node.lineno
        cohort = cohort_hint or ("log" if program.inside_log_call(node) else "main")
        import_time = function == "<module>" or any(
            line == fn.lineno for fn in program.functions.values())
        by_operator.setdefault(operator, []).append(Mutant(
            mid="", operator=operator, cohort=cohort, function=function, line=line,
            node_line=node.lineno, col=node.col_offset, description=description,
            import_time=import_time, source=source,
        ))
    mutants: list[Mutant] = []
    for operator in operators:
        group = by_operator.get(operator, [])
        if max_per_operator is not None and len(group) > max_per_operator:
            group = sorted(group, key=lambda m: hashlib.sha256(
                f"{m.operator}|{m.node_line}|{m.col}|{m.description}".encode()).hexdigest())
            group = sorted(group[:max_per_operator], key=lambda m: (m.node_line, m.col))
        mutants.extend(group)
    return [
        Mutant(**{**m.label(), "mid": f"{subject}-{index:04d}", "source": m.source})
        for index, m in enumerate(mutants)
    ]
