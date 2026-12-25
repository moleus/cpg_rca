"""What every value inside one Java method is made of. No knowledge of the rest of the project.

An atom is one source of a value:
  ('v', name)         local variable or parameter        ('f', receiver, name)  field, receiver as in javafacts.receiver
  ('c', i)            result of call i of the method      ('x', calls)           exception thrown by one of these calls
  ('s', receiver)     text of an object: its toString
"""

from collections import namedtuple

import javafacts
from javafacts import TYPES, receiver

Def = namedtuple("Def", "atoms ctrl line")
Write = namedtuple("Write", "recv name atoms ctrl line")
Call = namedtuple("Call", "name recv args ctrl root roots bare line")
Spot = namedtuple("Spot", "start end atoms ctrl")
Facts = namedtuple("Facts", "params types defs writes calls returns throws conds spots catches")
EMPTY = frozenset()
SIMPLE = {"expression_statement", "local_variable_declaration", "return_statement", "throw_statement", "assert_statement",
          "explicit_constructor_invocation", "yield_statement", "field_declaration"}
LOOPS = {"while_statement", "do_statement", "for_statement", "enhanced_for_statement"}
SKIP = {"class_body", "line_comment", "block_comment", "type_identifier", "generic_type", "modifiers", "annotation", "marker_annotation",
        "class_literal", "this", "super"} | set(TYPES)


def text(n):
    return n.text.decode("utf8", "replace")


class Method:
    def __init__(self, node, bodies, body, f):
        self.body, self.f, self.locals = body, f, body.locals
        self.defs, self.writes, self.calls, self.returns, self.throws = {}, [], {}, [], []
        self.conds, self.spots, self.catches = [], [], []
        self.lambdas = 0
        if node.type in ("field_declaration", "constant_declaration"):
            for d in node.children_by_field_name("declarator"):
                v = d.child_by_field_name("value")
                if v is not None:
                    self.writes.append(Write("", text(d.child_by_field_name("name")), self.uses(v), (), d.start_point[0] + 1))
                    self.spot(node, self.writes[-1].atoms, ())
                    self.visit(v, ())
        else:
            ctrl = ()
            for b in bodies:
                _, more = self.visit(b, ctrl)
                ctrl = merge(ctrl, more)
        params = tuple(n for n, _ in javafacts.parameters(node)) if node.type in ("method_declaration", "constructor_declaration") else ()
        self.facts = Facts(params, dict(body.locals), self.defs, self.writes, self.calls, self.returns, self.throws, self.conds, self.spots, self.catches)

    def spot(self, n, atoms, ctrl):
        self.spots.append(Spot(n.start_point[0] + 1, n.end_point[0] + 1, atoms, ctrl))

    def cond(self, atoms):
        self.conds.append(atoms)
        return len(self.conds) - 1

    # ---------- what an expression is made of ----------
    def uses(self, n):
        t = n.type
        if t in SKIP:
            return EMPTY
        if t == "identifier":
            x = text(n)
            return frozenset([("v", x)]) if x in self.locals else frozenset([("f", "", x)])
        if t == "field_access":
            o = n.child_by_field_name("object")
            out = {("f", receiver(o, self.body, self.f), text(n.child_by_field_name("field")))}
            return frozenset(out | self.uses(o))
        if t in ("method_invocation", "object_creation_expression", "explicit_constructor_invocation", "method_reference"):
            i = self.f.anon.get(n.id)
            if i is not None:
                return frozenset([("c", i)])
            a = n.child_by_field_name("arguments")
            return self.shown(a) if a is not None else EMPTY
        if t == "assignment_expression":
            out = self.uses(n.child_by_field_name("right"))
            return out if text(n.child_by_field_name("operator")) == "=" else out | self.uses(n.child_by_field_name("left"))
        if t == "cast_expression":
            return self.uses(n.child_by_field_name("value"))
        if t == "instanceof_expression":
            return self.uses(n.child_by_field_name("left"))
        if t == "binary_expression" and text(n.child_by_field_name("operator")) == "+":
            return self.shown(n)
        out = EMPTY
        for c in n.named_children:
            out |= self.uses(c)
        return out

    def shown(self, n):
        """Operands that may be turned into text."""
        out = EMPTY
        for c in n.named_children:
            out |= self.uses(c)
            if c.type in ("identifier", "field_access", "method_invocation"):
                r = receiver(c, self.body, self.f)
                if r[:1] in ("T", "?", "#"):
                    out |= {("s", r)}
        return out

    def root(self, n):
        """The variable or field that holds the object, if the expression names one."""
        while n is not None and n.type in ("parenthesized_expression", "cast_expression", "array_access"):
            n = n.child_by_field_name("value") or n.child_by_field_name("array") or n.named_children[0]
        if n is None or n.type in ("this", "super"):
            return None
        if n.type == "identifier":
            x = text(n)
            return ("v", x) if x in self.locals else ("f", "", x)
        if n.type == "field_access":
            return ("f", receiver(n.child_by_field_name("object"), self.body, self.f), text(n.child_by_field_name("field")))
        if n.type == "method_invocation" and self.f.anon.get(n.id) is not None:
            return ("c", self.f.anon[n.id])
        return None

    def assign(self, left, atoms, ctrl, line):
        while left.type in ("array_access", "parenthesized_expression"):
            if left.type == "array_access":
                atoms = atoms | self.uses(left.child_by_field_name("index"))
                left = left.child_by_field_name("array")
            else:
                left = left.named_children[0]
        r = self.root(left)
        if r is None:
            return
        if r[0] == "v":
            self.defs.setdefault(r[1], []).append(Def(atoms, ctrl, line))
        elif r[0] == "f":
            self.writes.append(Write(r[1], r[2], atoms, ctrl, line))

    # ---------- statements ----------
    def visit(self, n, ctrl):
        """Record definitions, writes, calls. Returns (leaves early, conditions that decide whether the code after it runs)."""
        t = n.type
        if t in SKIP:
            return False, ()
        line = n.start_point[0] + 1
        if t in SIMPLE:
            self.spot(n, self.uses(n) if t != "local_variable_declaration" else self.children(n), ctrl)
        if t == "block" or t in ("switch_block_statement_group", "constructor_body", "switch_block", "program"):
            return self.sequence(n.named_children, ctrl)
        if t == "local_variable_declaration":
            for d in n.children_by_field_name("declarator"):
                v = d.child_by_field_name("value")
                if v is not None:
                    self.defs.setdefault(text(d.child_by_field_name("name")), []).append(Def(self.uses(v), ctrl, line))
                    self.visit(v, ctrl)
            return False, ()
        if t == "assignment_expression":
            left, right = n.child_by_field_name("left"), n.child_by_field_name("right")
            atoms = self.uses(right)
            if text(n.child_by_field_name("operator")) != "=":
                atoms = atoms | self.uses(left)
            self.assign(left, atoms, ctrl, line)
            self.visit(right, ctrl)
            self.visit(left, ctrl)
            return False, ()
        if t == "update_expression":
            self.assign(n.named_children[0], self.uses(n.named_children[0]), ctrl, line)
            self.visit(n.named_children[0], ctrl)
            return False, ()
        if t == "if_statement":
            c = n.child_by_field_name("condition")
            self.visit(c, ctrl)
            k = self.cond(self.uses(c))
            self.spot(c, self.conds[k], ctrl)
            leaves, more = False, ()
            for part in ("consequence", "alternative"):
                x = n.child_by_field_name(part)
                if x is not None:
                    a, b = self.visit(x, merge(ctrl, (k,)))
                    leaves |= a
                    more = merge(more, b)
            return leaves, merge((k,), more) if leaves else ()
        if t in LOOPS or t in ("switch_expression", "switch_statement"):
            return self.loop(n, ctrl)
        if t in ("try_statement", "try_with_resources_statement"):
            return self.attempt(n, ctrl)
        if t == "return_statement" and not self.lambdas:
            self.returns.append(Def(self.uses(n), ctrl, line))
        if t == "throw_statement" and not self.lambdas:
            self.throws.append(Def(self.uses(n), ctrl, line))
        if t in ("return_statement", "throw_statement", "break_statement", "continue_statement", "yield_statement"):
            for c in n.named_children:
                self.visit(c, ctrl)
            return not self.lambdas, ()
        if t == "lambda_expression":
            self.lambdas += 1
            b = n.child_by_field_name("body")
            if b is not None:
                self.visit(b, ctrl)
            self.lambdas -= 1
            return False, ()
        if t in ("method_invocation", "object_creation_expression", "explicit_constructor_invocation", "method_reference"):
            self.call(n, ctrl)
            return False, ()
        leaves, more = False, ()
        for c in n.named_children:
            a, b = self.visit(c, ctrl)
            leaves |= a
            more = merge(more, b)
        return leaves, more

    def children(self, n):
        out = EMPTY
        for d in n.children_by_field_name("declarator"):
            v = d.child_by_field_name("value")
            if v is not None:
                out |= self.uses(v)
        return out

    def sequence(self, nodes, ctrl):
        leaves, all_more = False, ()
        for c in nodes:
            a, b = self.visit(c, ctrl)
            leaves |= a
            all_more = merge(all_more, b)
            ctrl = merge(ctrl, b)
        return leaves, all_more

    def loop(self, n, ctrl):
        head = n.child_by_field_name("condition") or n.child_by_field_name("value")
        inner = ctrl
        for part in ("init", "update"):
            for x in n.children_by_field_name(part):
                self.visit(x, ctrl)
        if head is not None:
            self.visit(head, ctrl)
            k = self.cond(self.uses(head))
            self.spot(head, self.conds[k], ctrl)
            inner = merge(ctrl, (k,))
            if n.type == "enhanced_for_statement":
                self.defs.setdefault(text(n.child_by_field_name("name")), []).append(Def(self.conds[k], ctrl, n.start_point[0] + 1))
        b = n.child_by_field_name("body")
        if b is None:
            return False, ()
        leaves, more = self.visit(b, inner)
        return leaves, merge(inner[len(ctrl):], more) if leaves else ()

    def attempt(self, n, ctrl):
        before = set(self.calls)
        thrown = len(self.throws)
        r = n.child_by_field_name("resources")
        for x in r.named_children if r is not None else ():
            v = x.child_by_field_name("value")
            if v is not None:
                self.defs.setdefault(text(x.child_by_field_name("name")), []).append(Def(self.uses(v), ctrl, x.start_point[0] + 1))
                self.spot(x, self.uses(v), ctrl)
            self.visit(x, ctrl)
        leaves, more = self.visit(n.child_by_field_name("body"), ctrl)
        source = frozenset([("x", tuple(sorted(set(self.calls) - before)))]).union(*[d.atoms for d in self.throws[thrown:]])
        guards = ()
        for d in self.throws[thrown:]:
            guards = merge(guards, d.ctrl)
        for c in n.named_children:
            if c.type == "catch_clause":
                p = [x for x in c.named_children if x.type == "catch_formal_parameter"]
                name = p[0].child_by_field_name("name") if p else None
                if name is not None:
                    self.defs.setdefault(text(name), []).append(Def(source, merge(ctrl, guards), c.start_point[0] + 1))
                k = self.cond(source)
                a, b = self.visit(c.child_by_field_name("body"), merge(ctrl, (k,)))
                leaves |= a
                more = merge(more, merge((k,), b) if a else b)
            elif c.type == "finally_clause":
                a, b = self.visit(c.named_children[-1], ctrl)
                leaves |= a
                more = merge(more, b)
        return leaves, more

    def call(self, n, ctrl):
        o = n.child_by_field_name("object")
        if n.type == "method_reference" and n.named_children:
            o = n.named_children[0]
        a = n.child_by_field_name("arguments")
        args = [x for x in a.named_children if not x.type.endswith("comment")] if a is not None else []
        if o is not None:
            self.visit(o, ctrl)
        values = [self.uses(x) for x in args]
        base = self.uses(o) if o is not None else EMPTY
        for j, x in enumerate(args):
            if x.type == "lambda_expression":
                source = base.union(*[v for i, v in enumerate(values) if i != j])
                p = x.child_by_field_name("parameters")
                names = [p] if p is not None and p.type == "identifier" else p.named_children if p is not None else []
                for y in names:
                    y = y.child_by_field_name("name") or y
                    self.defs.setdefault(text(y), []).append(Def(source, ctrl, n.start_point[0] + 1))
            self.visit(x, ctrl)
        i = self.f.anon.get(n.id)
        if i is None:
            self.spot(n, self.uses(n), ctrl)
            return
        name = n.child_by_field_name("name")
        bare = n.parent is not None and (n.parent.type == "expression_statement"
                                         or n.parent.type == "lambda_expression" and n.parent.child_by_field_name("body") == n)
        self.calls[i] = Call(text(name) if name is not None and n.type == "method_invocation" else "<init>" if n.type != "method_reference" else "<ref>",
                             base, tuple(values), ctrl, self.root(o) if o is not None else None, tuple(self.root(x) for x in args), bare,
                             (name or n).start_point[0] + 1)


def merge(a, b):
    return a + tuple(x for x in b if x not in a) if b else a


def parse(data):
    """(facts of every method in the order of javafacts.parse, {class index: enclosing method index})."""
    f = javafacts.parse_file(data)
    return [Method(node, bodies, body, f).facts for node, bodies, body in f.nodes], dict(f.enclosing)
