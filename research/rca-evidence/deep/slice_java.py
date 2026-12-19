"""Small conservative Java def-use analysis over Tree-sitter nodes.

Resolve local assignments and argument dependencies; keep alternate reaching
definitions at branches. This does not resolve heap aliases or dynamic dispatch.
"""

from collections import defaultdict
import tree_sitter as ts
from index_java import LANG, PARSER, field, val, name, args, captures

METHODS = ("method_declaration", "constructor_declaration")
CALLS = ("method_invocation", "object_creation_expression")
SCOPES = (
    "block",
    "for_statement",
    "enhanced_for_statement",
    "catch_clause",
    "lambda_expression",
    "switch_block",
)
BRANCHES = (
    "if_statement",
    "switch_block_statement_group",
    "switch_rule",
    "catch_clause",
    "try_statement",
    "try_with_resources_statement",
    "for_statement",
    "while_statement",
    "do_statement",
    "enhanced_for_statement",
    "ternary_expression",
    "lambda_expression",
)
Q = ts.Query(
    LANG,
    """[(variable_declarator) (assignment_expression) (enhanced_for_statement)] @definition
[(method_invocation) (object_creation_expression)] @call
(return_statement) @return""",
)


def contains(a, b):
    return (
        a is not None
        and b is not None
        and a.start_byte <= b.start_byte
        and b.end_byte <= a.end_byte
    )


def up(n, stop):
    while n and n != stop:
        yield n
        n = n.parent


def nearest(n, kinds, stop=None):
    return next((x for x in up(n, stop) if x.type in kinds), None)


def identifiers(n):
    if n is None:
        return
    if n.type in (
        "class_body",
        "string_literal",
        "lambda_expression",
        "method_reference",
    ):
        return
    if n.type == "identifier":
        p = n.parent
        # The method name in foo.bar(x) is not a value reference.
        if p and p.type == "method_invocation" and field(p, "name") == n:
            return
        if (
            p
            and p.type == "field_access"
            and field(p, "field") == n
            and val(field(p, "object")) != "this"
        ):
            return
        yield val(n), n
    else:
        for c in n.named_children:
            yield from identifiers(c)


def at(tree, offset, types):
    n = tree.descendant_for_byte_range(offset, offset + 1)
    return next(
        (p for p in up(n, None) if p.type in types and p.start_byte == offset), None
    )


def fork(node, ref, method):
    """0 impossible, 1 possible, 2 definite w.r.t. lexical control regions."""
    score = 2
    for p in up(node.parent, method):
        if p.type not in BRANCHES:
            continue
        if not contains(p, ref):
            score = 1
        elif p.type in ("if_statement", "ternary_expression"):
            a, b = field(p, "consequence"), field(p, "alternative")
            if (contains(a, node) and contains(b, ref)) or (
                contains(b, node) and contains(a, ref)
            ):
                return 0
    return score


def abrupt(n):
    if n is None:
        return False
    if n.type == "block":
        children = [c for c in n.named_children if "comment" not in c.type]
        return bool(children) and abrupt(children[-1])
    return n.type in (
        "throw_statement",
        "return_statement",
        "break_statement",
        "continue_statement",
    )


class Local:
    def __init__(self, node):
        self.m = node
        found = captures(Q, node)
        own = lambda n: nearest(n, METHODS) == node
        self.calls = sorted(
            (c for c in found.get("call", []) if own(c)), key=lambda c: c.start_byte
        )
        self.returns = [
            n
            for n in found.get("return", [])
            if own(n) and not nearest(n, ("lambda_expression",), self.m)
        ]
        ps = field(node, "parameters")
        self.params = (
            {
                name(n): i
                for i, n in enumerate(
                    [
                        a
                        for a in ps.named_children
                        if a.type in ("formal_parameter", "spread_parameter")
                    ]
                )
            }
            if ps
            else {}
        )
        self.defs = defaultdict(list)
        for n in sorted(
            found.get("definition", []), key=lambda n: n.start_byte, reverse=True
        ):
            if not own(n):
                continue
            if n.type == "assignment_expression":
                lhs = val(field(n, "left"))
                if lhs.startswith("this."):
                    continue
                if not lhs.isidentifier():
                    continue
                rhs = field(n, "right")
                kill = val(field(n, "operator")) == "="
                scope = self.m
            else:
                lhs = name(n)
                rhs = field(n, "value")
                kill = True
                scope = nearest(n, SCOPES, self.m) or self.m
            self.defs[lhs].append((n, rhs, kill, scope))

    def trace(self, expressions, limit=8):
        result = {
            "calls": {},
            "parameters": {},
            "defs": set(),
            "leaves": set(),
            "state": set(),
            "variables": set(),
        }
        seen = {}
        queue = [(e, 0) for e in expressions if e]
        while queue:
            exp, depth = queue.pop(0)
            if depth > limit or seen.get(exp.id, 99) <= depth:
                continue
            seen[exp.id] = depth
            for c in self.calls:
                if contains(exp, c):
                    result["calls"].setdefault(c.start_byte, depth)
            for key, ref in identifiers(exp):
                result["variables"].add(key)
                definite = False
                for n, rhs, kill, scope in self.defs.get(key, ()):
                    if not contains(scope, ref):
                        continue
                    endpoint = (
                        rhs.end_byte
                        if n.type == "enhanced_for_statement" and rhs
                        else n.end_byte
                    )
                    if endpoint > ref.start_byte:
                        continue
                    kind = fork(n, ref, self.m)
                    if kind == 0:
                        continue
                    result["defs"].add(n.start_byte)
                    if rhs:
                        queue.append((rhs, depth + 1))
                    if kind == 2 and kill:
                        definite = True
                        break
                if not definite:
                    if key in self.params:
                        result["parameters"].setdefault(self.params[key], depth)
                    else:
                        result["leaves"].add(key)
                # Possible state transition on this receiver; separate from return-value flow.
                for c in self.calls:
                    if c.end_byte > ref.start_byte:
                        break
                    if val(field(c, "object")) == key and fork(c, ref, self.m):
                        result["state"].add(c.start_byte)
        return result

    def evidence(self, site):
        assert contains(self.m, site)
        values = self.trace(args(site))
        guards = []
        early = []
        exceptional = []
        for p in up(site.parent, self.m):
            if p.type in (
                "if_statement",
                "while_statement",
                "do_statement",
                "for_statement",
                "ternary_expression",
                "switch_expression",
            ):
                cond = field(p, "condition")
                if cond and not contains(cond, site):
                    guards.append(cond)
            elif p.type == "catch_clause":
                body = field(p.parent, "body")
                exceptional.extend(c for c in self.calls if contains(body, c))
            elif p.type == "block":
                for prev in p.named_children:
                    if prev.start_byte >= site.start_byte:
                        break
                    if (
                        prev.type == "if_statement"
                        and not contains(prev, site)
                        and (
                            abrupt(field(prev, "consequence"))
                            or abrupt(field(prev, "alternative"))
                        )
                    ):
                        early.append(field(prev, "condition"))
        ctrl = self.trace(guards)
        gate = self.trace(early)
        prev = [c for c in self.calls if c.end_byte <= site.start_byte]
        return {
            "value": values,
            "guard": ctrl,
            "exit": gate,
            "catch": [n.start_byte for n in exceptional],
            "before": [n.start_byte for n in prev],
            "all": [n.start_byte for n in self.calls if not contains(site, n)],
            "predicates": len(guards),
        }
