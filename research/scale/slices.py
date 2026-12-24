"""Statements that could have influenced one line of one method, found in its syntax tree."""

from tree_sitter import Parser

from javafacts import LANG

BRANCH = {"if_statement", "while_statement", "for_statement", "do_statement", "switch_expression", "switch_statement",
          "ternary_expression", "enhanced_for_statement"}
EXIT = {"return_statement", "throw_statement", "continue_statement", "break_statement"}
NESTED = {"class_body", "class_declaration"}


def text(n):
    return n.text.decode("utf8", "replace")


def nodes(root, stop=NESTED):
    stack = [root]
    while stack:
        n = stack.pop()
        yield n
        if n.type not in stop or n is root:
            stack.extend(reversed(n.named_children))


def find_method(root, start, end):
    """The declaration whose first and last lines are start and end."""
    stack = [root]
    while stack:
        n = stack.pop()
        a, b = n.start_point[0] + 1, n.end_point[0] + 1
        if a == start and b == end and n.type in ("method_declaration", "constructor_declaration", "static_initializer",
                                                  "block", "field_declaration", "compact_constructor_declaration", "constant_declaration"):
            return n
        if a <= start and b >= end:
            stack.extend(n.named_children)
    return None


def expression(root, wanted):
    """Names, calls and fields used inside an expression."""
    calls, names = [], set()
    for n in nodes(root):
        if n.type == "method_invocation":
            calls.append((text(n.child_by_field_name("name")), n.child_by_field_name("name").start_point[0] + 1))
        elif n.type == "object_creation_expression":
            calls.append(("<init>", n.start_point[0] + 1))
        elif n.type == "identifier":
            p = n.parent
            if p is not None and p.type == "method_invocation" and p.child_by_field_name("name") == n:
                continue
            if p is not None and p.type == "field_access" and p.child_by_field_name("field") == n:
                if p.child_by_field_name("object").type == "this":
                    names.add("." + text(n))
                else:
                    names.add("~" + text(n))
                continue
            names.add(text(n))
    return calls, names


class MethodSlice:
    """Backward dependencies inside one method.

    relations[name] is a list of (kind, payload, line, depth); kind is 'call' or 'field'.
    """

    def __init__(self, method):
        self.method = method
        self.params = []
        p = method.child_by_field_name("parameters")
        if p is not None:
            for x in p.named_children:
                n = x.child_by_field_name("name")
                if n is None:
                    d = [c for c in x.named_children if c.type == "variable_declarator"]
                    n = d[0].child_by_field_name("name") if d else None
                if n is not None:
                    self.params.append(text(n))
        self.defs = {}
        self.locals = set(self.params)
        for n in nodes(method):
            if n.type == "variable_declarator" and n.parent.type != "field_declaration":
                name = text(n.child_by_field_name("name"))
                self.locals.add(name)
                v = n.child_by_field_name("value")
                if v is not None:
                    self.defs.setdefault(name, []).append((n.start_point[0] + 1, v))
            elif n.type == "assignment_expression":
                left = n.child_by_field_name("left")
                if left.type == "identifier":
                    self.defs.setdefault(text(left), []).append((n.start_point[0] + 1, n.child_by_field_name("right")))
            elif n.type == "enhanced_for_statement":
                name = text(n.child_by_field_name("name"))
                self.locals.add(name)
                self.defs.setdefault(name, []).append((n.start_point[0] + 1, n.child_by_field_name("value")))
            elif n.type in ("catch_formal_parameter", "resource") and n.child_by_field_name("name") is not None:
                self.locals.add(text(n.child_by_field_name("name")))
                if n.child_by_field_name("value") is not None:
                    self.defs.setdefault(text(n.child_by_field_name("name")), []).append((n.start_point[0] + 1, n.child_by_field_name("value")))

    def statement(self, line):
        """Smallest statement or header expression that covers the line."""
        best = None
        for n in nodes(self.method):
            a, b = n.start_point[0] + 1, n.end_point[0] + 1
            if a <= line <= b and (n.type.endswith("statement") or n.type.endswith("declaration") or n.type.endswith("expression")
                                   or n.type in ("method_invocation", "return_statement", "explicit_constructor_invocation")):
                if n is self.method or n.type in ("block", "try_statement", "synchronized_statement", "labeled_statement"):
                    continue
                if best is None or a >= best.start_point[0] + 1 and b <= best.end_point[0] + 1 and not (
                        best.start_point[0] == best.end_point[0]):
                    best = n
        if best is not None and best.type in BRANCH and best.start_point[0] != best.end_point[0]:
            c = best.child_by_field_name("condition") or best.child_by_field_name("value")
            return c or best
        return best

    def follow(self, roots, line, relation, out, limit=4):
        """Values used in the expressions, then the assignments that can reach them."""
        params, seen = set(), set()
        queue = [(r, 0) for r in roots]
        while queue:
            root, depth = queue.pop(0)
            calls, names = expression(root, None)
            for name, at in calls:
                out[relation].append(("call", name, at, depth))
            for name in names:
                if name in self.locals:
                    if name in seen or depth >= limit:
                        continue
                    seen.add(name)
                    if name in self.params:
                        params.add(self.params.index(name))
                    for at, value in self.defs.get(name, ()):
                        if at <= line and value is not root:
                            queue.append((value, depth + 1))
                else:
                    out[relation].append(("field", name.lstrip(".~"), 0, depth))
        return params

    def conditions(self, line):
        """Conditions that decide whether the line runs: enclosing branches and earlier guards that leave the block."""
        found = []
        n = self.at(line)
        while n is not None and n != self.method:
            p = n.parent
            if p is None:
                break
            if p.type in BRANCH:
                c = p.child_by_field_name("condition") or p.child_by_field_name("value")
                if c is not None and c != n:
                    found.append(c)
            if p.type == "block":
                for s in p.named_children:
                    if s.start_byte >= n.start_byte:
                        break
                    if s.type == "if_statement" and any(x.type in EXIT for x in nodes(s.child_by_field_name("consequence"))):
                        found.append(s.child_by_field_name("condition"))
            n = p
        return found[:12]

    def at(self, line):
        best = self.method
        while True:
            for c in best.named_children:
                if c.start_point[0] + 1 <= line <= c.end_point[0] + 1:
                    best = c
                    break
            else:
                return best
            if best.start_point[0] == best.end_point[0]:
                return best

    def argument(self, line, name, index):
        """Expression passed as argument index in the call to name nearest to the line."""
        best, gap = None, 10 ** 9
        for n in nodes(self.method):
            if n.type == "method_invocation" and text(n.child_by_field_name("name")) == name or (
                    name == "<init>" and n.type in ("object_creation_expression", "explicit_constructor_invocation")):
                args = [a for a in n.child_by_field_name("arguments").named_children if not a.type.endswith("comment")]
                d = abs(n.start_point[0] + 1 - line)
                if index < len(args) and d < gap:
                    best, gap = args[index], d
        return best


ARMS = {"consequence", "alternative", "body"}


def execution_order(method, line):
    """Split the calls of a method by what is known when control stands at the line.

    'sure'  ran before the line on every path, 'maybe' ran before it on some path (another branch, an earlier loop round, a try body
    left through its catch), 'never' sits in the opposite arm of an if, 'later' starts after the line.
    Returns {kind: [(name, line)]}.
    """
    out = {"sure": [], "maybe": [], "never": [], "later": []}
    target = MethodSlice.at(_Holder(method), line)
    chain, n = {}, target
    while n is not None:
        chain[n.id] = n
        if n == method:
            break
        n = n.parent
    for c in nodes(method):
        if c.type == "method_invocation":
            name, at = text(c.child_by_field_name("name")), c.child_by_field_name("name").start_point[0] + 1
        elif c.type == "object_creation_expression":
            name, at = "<init>", c.start_point[0] + 1
        else:
            continue
        conditional = opposite = loop = left_try = False
        child, p = c, c.parent
        while p is not None and child.id not in chain:
            if p.type in BRANCH and p.id not in chain and not _is_condition(p, child):
                conditional = True
            if p.type in ("lambda_expression", "catch_clause", "switch_block_statement_group", "switch_rule") and p.id not in chain:
                conditional = True
            if p.id in chain and p.type == "if_statement" and not _is_condition(p, child):
                opposite = True
            if p.id in chain and p.type in ("try_statement", "try_with_resources_statement") and child.type == "block" and at < line:
                left_try = True
            child, p = p, p.parent
        q = child if child.id in chain else p
        while q is not None and q != method:
            if q.type in ("while_statement", "for_statement", "do_statement", "enhanced_for_statement") and q.id in chain:
                loop = True
            q = q.parent
        if opposite and not loop:
            out["never"].append((name, at))
        elif at > line:
            out["maybe" if loop else "later"].append((name, at))
        elif conditional or opposite or left_try:
            out["maybe"].append((name, at))
        else:
            out["sure"].append((name, at))
    return out


class _Holder:
    def __init__(self, method):
        self.method = method


def _is_condition(branch, child):
    for f in ("condition", "init", "update", "value"):
        x = branch.child_by_field_name(f)
        if x is not None and x == child:
            return True
    return False


def align(calls, line, callee, owner):
    """The line of the call to callee closest to the reported line. Repairs small version drift."""
    lines = [c[2] for c in calls if c[0] == callee and (callee != "<init>" or c[3][2:].split(".")[-1] == owner or c[3] in ("", "^"))]
    if not lines:
        return 0
    return min(lines, key=lambda x: abs(x - line)) if line else lines[0]


def tree(data):
    return Parser(LANG).parse(data).root_node


def slice_at(method, line, arguments=None):
    """Return (relations, parameter indexes that reach the line).

    arguments: None for the whole statement, or (callee, set of argument indexes) when only these arguments matter.
    """
    s = MethodSlice(method)
    out = {"line": [], "data": [], "cond": []}
    st = s.statement(line)
    roots = []
    if arguments is not None:
        roots = [a for a in (s.argument(line, arguments[0], i) for i in arguments[1]) if a is not None]
    elif st is not None:
        roots = [st]
    params = s.follow(roots, line, "data", out)
    if st is not None and arguments is None:
        calls, _ = expression(st, None)
        out["line"] = [("call", n, at, 0) for n, at in calls]
    params |= s.follow(s.conditions(line), line, "cond", out, limit=2)
    return out, params
