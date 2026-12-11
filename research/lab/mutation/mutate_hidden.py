"""Round-2 mutation operators: value faults that propagate (hidden-fault study).

Same contract as mutate.py: one text edit of the exact span of one AST node,
all line numbers kept, label = (function, statement line). The round-1
operators and their mutant ids are unchanged: `generate_all` first calls
`mutate.generate` (round-1 set, ids 0..n-1), then appends the new operators
with the following ids and drops any edit that gives a program already made by
round 1. No edit touches a logger call (cohort "main").

Operators (applied everywhere the syntactic rule matches):
- VALUE_OFF1     a computed value is one too high: an arithmetic expression
                 (+, -, *, //, /, %) or a call of len/min/max/sum/abs/round
                 that is the whole value of an assignment, a return, a dict
                 entry or a call argument -> `(expr) + 1`.
- RET_NONE       `return <expr>` (not None) -> `return None`.
- DICT_KEY       a string dict key (x["k"], x.get("k"), x.pop("k"), {"k": v})
                 -> the next key in sorted order among the keys used in the
                 same class (all keys if the class uses only one).
- STALE_WRITE    `T[k] = v` -> `T[k] = (T[k] if k in T else v)`: an existing
                 entry is never refreshed (stale cache, stale shared state).
- DROP_UPDATE    an assignment, augmented assignment or `del` whose target is
                 an attribute or a subscript (shared state) -> `pass`.
- ARG_SWAP       two adjacent positional arguments of a resolved internal call
                 are swapped (when their texts differ).
- WRONG_DEFAULT  a constant default: the second argument of `.get`/`.pop`, or
                 a default parameter value. int n -> 0 (n != 0) or 1 (n == 0);
                 None -> 0; bool -> not bool; str -> "" or "x".
"""

from __future__ import annotations

import ast

from research.lab.mutation.mutate import OPERATORS, Mutant, Program, generate

HIDDEN_OPERATORS = ("VALUE_OFF1", "RET_NONE", "DICT_KEY", "STALE_WRITE", "DROP_UPDATE", "ARG_SWAP",
                    "WRONG_DEFAULT")
ARITH_OPS = (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Div, ast.Mod)
ARITH_CALLS = frozenset({"len", "min", "max", "sum", "abs", "round"})


def _is_value_expr(node) -> bool:
    if isinstance(node, ast.BinOp) and isinstance(node.op, ARITH_OPS):
        return not any(isinstance(side, ast.Constant) and isinstance(side.value, str)
                       for side in (node.left, node.right))
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ARITH_CALLS


def _value_slots(stmt):
    """Expressions that are a whole value: assignment/return values, dict values, call arguments."""
    if isinstance(stmt, (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Return)) and stmt.value is not None:
        yield stmt.value
    for node in ast.walk(stmt):
        if isinstance(node, ast.Dict):
            yield from (v for v in node.values if v is not None)
        if isinstance(node, ast.Call):
            yield from node.args
            yield from (k.value for k in node.keywords)


def _string_key(node):
    """(key node) if node holds a constant string used as a dict key."""
    if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
        return node.slice
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr in ("get", "pop", "setdefault") and node.args
            and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
        return node.args[0]
    return None


def _changed_default(value):
    if isinstance(value, bool):
        return not value
    if isinstance(value, int):
        return 0 if value != 0 else 1
    if value is None:
        return 0
    if isinstance(value, str):
        return "" if value else "x"
    return None


def hidden_edits(program: Program, graph):
    """Yield (operator, function, node, new_source, description)."""
    keys_by_class: dict[str, set] = {}
    for name, fn in program.functions.items():
        cls = name.split(".")[0]
        for node in ast.walk(fn):
            key = _string_key(node)
            if key is not None:
                keys_by_class.setdefault(cls, set()).add(key.value)
            if isinstance(node, ast.Dict):
                for k in node.keys:
                    if isinstance(k, ast.Constant) and isinstance(k.value, str):
                        keys_by_class.setdefault(cls, set()).add(k.value)
    all_keys = sorted(set().union(*keys_by_class.values())) if keys_by_class else []
    resolved = {id(call): callee for _, _, callee, call in graph.call_sites}

    for name, fn in program.functions.items():
        cls = name.split(".")[0]
        class_keys = sorted(keys_by_class.get(cls, ()))
        pool = class_keys if len(class_keys) > 1 else all_keys
        for node in ast.walk(fn):
            if program.inside_log_call(node):
                continue
            if isinstance(node, ast.stmt) and not isinstance(
                    node, (ast.If, ast.While, ast.For, ast.Try, ast.With, ast.FunctionDef, ast.ClassDef)):
                for value in _value_slots(node):
                    if (_is_value_expr(value) and value.lineno == value.end_lineno
                            and not program.inside_log_call(value)):
                        text = ast.get_source_segment(program.source, value)
                        yield ("VALUE_OFF1", name, value,
                               program.replace_node(value, f"({text}) + 1", wrap=False),
                               f"`{ast.unparse(value)}` -> `({ast.unparse(value)}) + 1`")
            if isinstance(node, ast.Return) and node.value is not None and not (
                    isinstance(node.value, ast.Constant) and node.value.value is None):
                yield ("RET_NONE", name, node, program.replace_stmts(node, node, "return None"),
                       f"`{ast.unparse(node)}` -> `return None`")
            key = _string_key(node)
            key_nodes = [key] if key is not None else []
            if isinstance(node, ast.Dict):
                key_nodes += [k for k in node.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
            for key in key_nodes:
                if key.value in pool and len(pool) > 1:
                    other = pool[(pool.index(key.value) + 1) % len(pool)]
                    yield ("DICT_KEY", name, key, program.replace_node(key, repr(other), wrap=False),
                           f"key {key.value!r} -> {other!r}")
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Subscript) and node.lineno == node.end_lineno):
                target = node.targets[0]
                base = ast.get_source_segment(program.source, target.value)
                index = ast.get_source_segment(program.source, target.slice)
                value = ast.get_source_segment(program.source, node.value)
                if base and index and value:
                    text = f"{base}[{index}] = ({base}[{index}] if {index} in {base} else {value})"
                    yield ("STALE_WRITE", name, node, program.replace_stmts(node, node, text),
                           f"`{ast.unparse(node)}` keeps an existing entry")
            if isinstance(node, (ast.Assign, ast.AugAssign, ast.Delete)):
                targets = node.targets if isinstance(node, (ast.Assign, ast.Delete)) else [node.target]
                if all(isinstance(t, (ast.Attribute, ast.Subscript)) for t in targets):
                    yield ("DROP_UPDATE", name, node, program.replace_stmts(node, node, "pass"),
                           f"drop `{ast.unparse(node)}`")
            if isinstance(node, ast.Call) and id(node) in resolved and len(node.args) >= 2:
                for i in range(len(node.args) - 1):
                    a, b = node.args[i], node.args[i + 1]
                    if isinstance(a, ast.Starred) or isinstance(b, ast.Starred):
                        continue
                    ta, tb = ast.get_source_segment(program.source, a), ast.get_source_segment(program.source, b)
                    if not ta or not tb or ta == tb or a.lineno != b.end_lineno:
                        continue
                    text = program.lines[a.lineno - 1].encode("utf-8")
                    swapped = (text[:a.col_offset] + tb.encode() + text[a.end_col_offset:b.col_offset]
                               + ta.encode() + text[b.end_col_offset:]).decode("utf-8")
                    source = "".join(program.lines[:a.lineno - 1]) + swapped + "".join(program.lines[a.lineno:])
                    yield ("ARG_SWAP", name, node, source,
                           f"swap arguments {i + 1},{i + 2} of `{ast.unparse(node.func)}` ({resolved[id(node)]})")
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("get", "pop") and len(node.args) == 2
                    and isinstance(node.args[1], ast.Constant)):
                new = _changed_default(node.args[1].value)
                if new is not None:
                    yield ("WRONG_DEFAULT", name, node.args[1],
                           program.replace_node(node.args[1], repr(new), wrap=False),
                           f"default {node.args[1].value!r} -> {new!r}")
        for default in fn.args.defaults + [d for d in fn.args.kw_defaults if d is not None]:
            if isinstance(default, ast.Constant):
                new = _changed_default(default.value)
                if new is not None:
                    yield ("WRONG_DEFAULT", name, default, program.replace_node(default, repr(new), wrap=False),
                           f"parameter default {default.value!r} -> {new!r}")


def generate_all(program: Program, subject: str, graph, *, round1: bool = True) -> list[Mutant]:
    """Round-1 mutants (same ids as mutate.generate) followed by the round-2 operators."""
    first = generate(program, subject) if round1 else []
    seen = {program.source} | {m.source for m in first}
    original_lines = program.source.count("\n")
    by_operator: dict[str, list[Mutant]] = {}
    for operator, function, node, source, description in hidden_edits(program, graph):
        if source in seen or source.count("\n") != original_lines:
            continue
        try:
            compile(source, "<mutant>", "exec")
        except SyntaxError:
            continue
        seen.add(source)
        line = program.enclosing_stmt_line(node)
        import_time = any(line == fn.lineno for fn in program.functions.values())
        by_operator.setdefault(operator, []).append(Mutant(
            mid="", operator=operator, cohort="main", function=function, line=line, node_line=node.lineno,
            col=getattr(node, "col_offset", 0), description=description, import_time=import_time, source=source))
    mutants = list(first)
    for operator in HIDDEN_OPERATORS:
        for m in by_operator.get(operator, []):
            mutants.append(Mutant(**{**m.label(), "mid": f"{subject}-{len(mutants):04d}", "source": m.source}))
    return mutants


ROUND1_OPERATORS = frozenset(OPERATORS)
