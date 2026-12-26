"""What every value inside one Java method is made of. No knowledge of the rest of the project.

An atom is one source of a value:
  ('v', name)         local variable or parameter        ('f', receiver, name)  field, receiver as in javafacts.receiver
  ('c', i)            result of call i of the method      ('x', calls)           exception thrown by one of these calls
  ('s', receiver)     text of an object: its toString  ('t',)                the object itself
  ('i', receiver)     elements of an object: its iterator
  ('l', i, k)         the code is a lambda passed as argument k to call i
  ('n', f)             the value is lambda f, Facts.functions    ('d', f)  the code is in lambda f and runs when somebody calls it
Two variables with one name in different blocks are two variables: the second is called name~2.

A shape says what is known about the type of an expression, on top of the forms of javafacts.receiver:
  '=x' local variable     '.x|shape' field of an object     '[shape' element of an array     '@k' object of the class k of the file
  'pN|shape' type of the component N of a record
  '^' the superclass    '^X' the parent named in X.super: the interface X, or the superclass of the outer class X
  '|i' one of the expressions Facts.choices[i]
  '$k' type written with its arguments, Facts.written[k]     'N:X|shape' class X of the class of an object     '0' null
  '%n:ab' arithmetic on a and b, n is the length of a     '\\shape' code whose value has this shape     '!' unknown
"""

import re
from collections import namedtuple

import javafacts
from javafacts import TYPES, base_type, inner

Def = namedtuple("Def", "atoms ctrl line")
Write = namedtuple("Write", "recv name atoms ctrl line")
Call = namedtuple("Call", "name where recv args ctrl root roots shapes bare line witness", defaults=((),))   # witness: m() written as <T>m()
Spot = namedtuple("Spot", "start end atoms ctrl")
Facts = namedtuple("Facts", "params types args defs writes calls returns throws conds spots stores written scopes loads aliases choices functions hints loops swallowed risky kept returned switches")
EMPTY_FACTS = Facts((), {}, {}, {}, [], {}, [], [], [], [], [], [], {}, [], {}, [], [], {}, [], (set(), set()), [], [], set(), [])
EMPTY = frozenset()
CLASS_NAME = re.compile(r"([a-z]\w*\.)+[A-Z][\w$]*")
MEMBER_NAME = re.compile(r"[a-z_$][\w$]*")
LOOKUP = {"getMethod", "getDeclaredMethod", "getMethods", "getDeclaredMethods", "findStatic", "findVirtual", "findSpecial", "bind"}   # find a method by its name
SIMPLE = {"expression_statement", "local_variable_declaration", "return_statement", "throw_statement", "assert_statement",
          "explicit_constructor_invocation", "yield_statement", "field_declaration"}
LOOPS = {"while_statement", "do_statement", "for_statement", "enhanced_for_statement"}
LITERAL = {"string_literal": "T:String", "true": "T:boolean", "false": "T:boolean", "character_literal": "T:char", "null_literal": "0",
           "text_block": "T:String", "instanceof_expression": "T:boolean"}
EFFECTS = {"method_invocation", "object_creation_expression", "assignment_expression", "update_expression"}
SHIFTS = {"<<", ">>", ">>>"}
STATEMENTS = {"block", "switch_block_statement_group", "constructor_body", "labeled_statement", "if_statement", "for_statement",
              "enhanced_for_statement", "while_statement", "do_statement"}
LOGIC = {"==", "!=", "<", ">", "<=", ">=", "&&", "||"}
SKIP = {"class_body", "line_comment", "block_comment", "type_identifier", "generic_type", "modifiers", "annotation", "marker_annotation",
        "class_literal", "this", "super"} | set(TYPES)


def text(n):
    return n.text.decode("utf8", "replace")


def type_args(node):
    """Names of the type arguments of a declared type: Map<String, List<Foo>> gives ('String', 'List')."""
    while node is not None and node.type in ("array_type", "annotated_type"):
        node = node.child_by_field_name("element") or node.named_children[-1]
    if node is None or node.type != "generic_type":
        return ()
    out = []
    for a in node.named_children[-1].named_children:
        if a.type == "wildcard":
            a = a.named_children[-1] if a.named_children else None
        inner = type_args(a)
        name = base_type(a) if a is not None else ""
        out.append((name, inner) if inner else (name, ()))
    return tuple(out)


def acts(n):
    """Can the evaluation of the expression change something?"""
    return n.type in EFFECTS or any(map(acts, n.named_children))


def can_throw(n):
    """Operands that decide whether an operator ends with an exception: a divisor, an array and its index, the value of a cast."""
    if n.type == "binary_expression" and n.child_by_field_name("operator").type in ("/", "%"):
        divisor = n.child_by_field_name("right")
        return [] if divisor.type.endswith("literal") else [divisor]
    if n.type == "array_access":
        return [n.child_by_field_name("array"), n.child_by_field_name("index")]
    if n.type == "cast_expression" and not n.child_by_field_name("type").type.endswith(("integral_type", "floating_point_type", "boolean_type")):
        return [n.child_by_field_name("value")]
    return []


def swallows(clause):
    """A catch clause that takes every exception of the program and throws nothing itself."""
    if clause.type != "catch_clause":
        return False
    kinds = [c for p in clause.named_children if p.type == "catch_formal_parameter" for c in p.named_children if c.type == "catch_type"]
    stack = [clause.child_by_field_name("body")]
    while stack:
        x = stack.pop()
        if x.type == "throw_statement":
            return False
        stack.extend(x.named_children)
    return any(base_type(k).split(".")[-1] in ("Throwable", "Exception", "RuntimeException") for c in kinds for k in c.named_children)


def label_of(n):
    """The label of a labeled statement, of a break or of a continue."""
    if n.type not in ("labeled_statement", "break_statement", "continue_statement"):
        return None
    return next((text(c) for c in n.named_children if c.type == "identifier"), None)


def qualified_super(n, o):
    """X of X.super.m() and of X.super::m, None for other calls."""
    if o is None:
        return None
    if n.type == "method_invocation" and any(c.type == "super" and c.id != o.id for c in n.children):
        return text(o)
    if n.type == "method_reference" and o.type == "scoped_type_identifier" and text(o.named_children[-1]) == "super":
        return text(o.named_children[0])
    return None


def explicit_type_arguments(n):
    a = n.child_by_field_name("type_arguments") if n.type == "method_invocation" else None
    return tuple((base_type(x), type_args(x)) for x in a.named_children if not x.type.endswith("comment")) if a is not None else ()


def lambda_names(n):
    p = n.child_by_field_name("parameters")
    if p is None:
        return []
    return [(p, None)] if p.type == "identifier" else [(y.child_by_field_name("name") or y, y.child_by_field_name("type")) for y in p.named_children]


class Method:
    def __init__(self, node, bodies, body, f):
        self.body, self.f = body, f
        self.defs, self.writes, self.calls, self.returns, self.throws = {}, [], {}, [], []
        self.conds, self.spots, self.stores = [], [], []
        self.loads = []                                   # (shape, ctrl) of every X in X.field: the class X may be loaded here
        self.choices = []                                 # shapes of a value that is one of several expressions, see the shape '|i'
        self.functions, self.function_of = [], {}         # parameters of every lambda; node -> its number
        self.hints = {}                                   # variable without a written type -> shape of its value
        self.matched = EMPTY, set()                       # value that the patterns read now test: atoms, objects
        self.values, self.yielded = {}, []                # switch -> atoms of its value; (atoms, ctrl, shape) of the values of arms
        self.swallowed = set(), set()                     # calls and throws (their numbers) whose exceptions a catch of everything takes
        self.kept = []                                    # (receiver, field, roots of the objects that are written into it)
        self.returned = set()                             # variables, fields and calls whose object a return statement gives back
        self.switches = []                                # shapes of the values that a switch selects by
        self.risky = []                                   # Def of the operands of every operator that can throw
        self.loops = []                                   # (first line, last line) of every loop
        self.aliases = {}                                 # variable -> roots of the objects it can be
        self.exits = []                                   # (statement, label, ctrl) of the jumps that have not reached their target yet
        self.labels = []                                  # atoms of the labels and guards of the switches that are read now
        self.results, self.gathered = {}, []
        self.lambdas, self.types, self.args, self.written = 0, {}, {}, []
        self.sums = set()                                 # sums that are known to be strings
        self.home, self.block = {}, None                   # variable -> block of its declaration; the block that is read now
        self.scope, self.scopes, self.yields = {}, {}, {}   # name in this place -> its variable; the same at the place of an inner class; lambda -> shape
        params = ()
        if node.type == "formal_parameters":              # the canonical constructor of a record, without a text
            params = tuple(self.declare(x, ty) for x, ty in javafacts.parameters(node.parent))
            self.assign_components(params, node)
        if node.parent is not None and node.parent.type == "formal_parameters" and node.parent.parent.type == "record_declaration":
            components = [x for x in node.parent.named_children if x.type in ("formal_parameter", "spread_parameter")]
            name = javafacts.parameters(node.parent.parent)[[x.id for x in components].index(node.id)][0]        # the accessor
            self.returns.append(Def(frozenset([("f", "", name)]), (), node.start_point[0] + 1))
        if node.type in ("method_declaration", "constructor_declaration", "compact_constructor_declaration"):
            holder = node if node.type != "compact_constructor_declaration" else node.parent.parent
            p = holder.child_by_field_name("parameters")
            for (n, ty), x in zip(javafacts.parameters(holder), [x for x in p.named_children if x.type in ("formal_parameter", "spread_parameter")] if p is not None else ()):
                t = x.child_by_field_name("type") or next((c for c in x.named_children if c.type == "generic_type"), None)
                params += (self.declare(n, ty, type_args(t)),)
        if node.type in ("field_declaration", "constant_declaration"):
            for d in node.children_by_field_name("declarator"):
                v = d.child_by_field_name("value")
                if v is not None:
                    self.visit(v, ())
                    self.writes.append(Write("", text(d.child_by_field_name("name")), self.uses(v), (), d.start_point[0] + 1))
                    self.kept.append(("", text(d.child_by_field_name("name")), tuple(self.objects(v))))
                    self.spot(node, self.writes[-1].atoms, ())
        elif node.type in ("formal_parameters", "formal_parameter", "spread_parameter"):
            pass
        elif node.type == "enum_constant":
            self.call(node, ())
            self.writes.append(Write("", text(node.child_by_field_name("name")), frozenset([("c", f.anon[node.id])]), (), node.start_point[0] + 1))
        else:
            ctrl = ()
            for b in bodies:
                _, more = self.visit(b, ctrl)
                ctrl = merge(ctrl, more)
        if node.type == "compact_constructor_declaration":
            self.assign_components(params, node)          # after its body the parameters become the fields
        self.fill_values()
        self.facts = Facts(params, self.types, self.args, self.defs, self.writes, self.calls, self.returns, self.throws, self.conds, self.spots, self.stores,
                           self.written, self.scopes, self.loads, self.aliases, self.choices, self.functions, self.hints, self.loops, self.swallowed, self.risky, self.kept, self.returned, self.switches)

    def fill_values(self):
        """Replace every mark ('w', switch) by the value of that switch."""
        if not self.values:
            return

        def full(atoms):
            marks = [a for a in atoms if a[0] == "w"]
            return atoms.difference(marks).union(*[full(self.values.get(a[1], EMPTY)) for a in marks]) if marks else atoms
        self.defs.update({x: [d._replace(atoms=full(d.atoms)) for d in ds] for x, ds in self.defs.items()})
        self.writes[:] = [w._replace(atoms=full(w.atoms)) for w in self.writes]
        self.calls.update({i: c._replace(recv=full(c.recv), args=tuple(map(full, c.args))) for i, c in self.calls.items()})
        self.returns[:] = [d._replace(atoms=full(d.atoms)) for d in self.returns]
        self.throws[:] = [d._replace(atoms=full(d.atoms)) for d in self.throws]
        self.spots[:] = [s._replace(atoms=full(s.atoms)) for s in self.spots]
        self.risky[:] = [d._replace(atoms=full(d.atoms)) for d in self.risky]
        self.stores[:] = [(r, full(atoms), ctrl, line) for r, atoms, ctrl, line in self.stores]
        self.conds[:] = [full(c) for c in self.conds]

    def assign_components(self, params, node):
        for x in params:
            self.writes.append(Write("", x, frozenset([("v", x)]), (), node.start_point[0] + 1))

    def declare(self, name, ty, args=()):
        x, k = name, 2
        while x in self.types:
            x, k = f"{name}~{k}", k + 1
        self.scope[name], self.types[x], self.home[x] = x, "" if ty.startswith("var") and ty in ("var", "var[]") else ty, self.block
        if args:
            self.args[x] = args
        return x

    def declared(self, n, ty, more=""):
        return self.declare(text(n), base_type(ty) + more if ty is not None else "", type_args(ty))

    def noted(self, node):
        """Shape of a written type."""
        a = type_args(node)
        if not a:
            return "T:" + base_type(node)
        self.written.append((base_type(node), a))
        return "$%d" % (len(self.written) - 1)

    def recv(self, n):
        """What is known about the type of the expression."""
        if n is None or n.type == "this":
            return ""
        t = n.type
        if t == "binary_expression" and n.id in self.sums:
            return "T:String"
        if t == "string_literal" or t == "binary_expression":
            if class_name(n):
                self.written.append(("String", ((class_name(n), ()),)))
                return "$%d" % (len(self.written) - 1)
        if t in LITERAL:
            return LITERAL[t]
        if t == "super":
            return "^"
        if t == "identifier":
            x = text(n)
            return "=" + self.scope[x] if x in self.scope else "?" + x
        if t == "field_access":
            o, x = n.child_by_field_name("object"), text(n.child_by_field_name("field"))
            if x == "this":
                return "T:" + text(o)
            if o.type == "this":
                return "?" + x
            if o.type == "super":
                return "." + x + "|^"
            s = text(n)
            if re.fullmatch(r"[\w.$]+", s) and s.split(".")[0] not in self.scope:
                if x[:1].isupper() or x[:1] == "$":
                    return "T:" + s
            return "." + x + "|" + self.recv(o)
        if t in ("method_invocation", "method_reference"):
            return "#%d" % self.f.anon[n.id] if n.id in self.f.anon else "!"
        if t == "object_creation_expression":
            if n.id in self.f.class_of:
                return "@%d" % self.f.class_of[n.id]
            if n.children[1].type == ".":
                return "N:%s|%s" % (base_type(n.child_by_field_name("type")), self.recv(n.named_children[0]))
            return self.noted(n.child_by_field_name("type"))
        if t == "parenthesized_expression":
            return self.recv(inner(n))
        if t == "cast_expression":
            return self.noted(n.child_by_field_name("type"))
        if t == "array_access":
            return "[" + self.recv(n.child_by_field_name("array"))
        if t == "class_literal":
            self.written.append(("Class", ((base_type(n.named_children[0]), ()),) if n.named_children else ()))
            return "$%d" % (len(self.written) - 1)
        if t == "array_creation_expression":
            return "T:" + base_type(n.child_by_field_name("type")) + "[]" * max(1, sum(c.text.count(b"[") if c.type == "dimensions" else c.type == "dimensions_expr" for c in n.children))
        if t == "assignment_expression":
            return self.recv(n.child_by_field_name("left"))
        if t == "ternary_expression":
            return self.one_of([self.recv(n.child_by_field_name(x)) for x in ("consequence", "alternative")])
        if t == "unary_expression":
            return "T:boolean" if text(n.child_by_field_name("operator")) == "!" else self.recv(n.child_by_field_name("operand"))
        if t == "update_expression":
            return self.recv(n.named_children[0])
        if t == "binary_expression":
            if text(n.child_by_field_name("operator")) in LOGIC:
                return "T:boolean"
            if text(n.child_by_field_name("operator")) in SHIFTS:
                a = self.recv(n.child_by_field_name("left"))
                return "!" if a == "!" else "%%%d:%s%s" % (len(a), a, a)
            noted = len(self.written), len(self.choices)
            a, b = self.recv(n.child_by_field_name("left")), self.recv(n.child_by_field_name("right"))
            if "T:String" in (a, b):
                if noted == (len(self.written), len(self.choices)):       # a long sum is asked for at each of its parts; one that notes something is read each time
                    self.sums.add(n.id)
                return "T:String"
            return "!" if "!" in (a, b) else a if a == b else "%%%d:%s%s" % (len(a), a, b)
        if t == "lambda_expression":
            return self.yields.get(n.id, "\\!")
        if t == "switch_expression":
            return self.yields.get(n.id, "!")
        if t.endswith("integer_literal"):
            return "T:long" if text(n)[-1] in "lL" else "T:int"
        if t.endswith("floating_point_literal"):
            return "T:float" if text(n)[-1] in "fF" else "T:double"
        return "!"

    def one_of(self, shapes):
        """Shape of a value that comes from one of several expressions; null and unknown ones say nothing."""
        known = tuple(dict.fromkeys(x for x in shapes if x not in ("0", "!")))
        if len(known) < 2:
            return known[0] if known else shapes[-1]
        self.choices.append(known)
        return "|%d" % (len(self.choices) - 1)

    def function(self, n, params):
        self.function_of[n.id] = len(self.functions)
        self.functions.append(tuple(params))
        return self.function_of[n.id]

    def bind(self, name, ty, ctrl):
        """A variable that a pattern declares. It holds the tested value or a part of it."""
        x = self.declared(name, ty)
        self.defs.setdefault(x, []).append(Def(self.matched[0], ctrl, name.start_point[0] + 1))
        self.aliases.setdefault(x, set()).update(self.matched[1])
        return x

    def pattern(self, n, ctrl):
        """case T x, and T x or var x inside a record pattern."""
        parts = [c for c in n.named_children if c.type != "modifiers" and not c.type.endswith("comment")]
        if len(parts) != 2 or parts[1].type != "identifier":
            return
        written = text(parts[0]) != "var"
        x = self.bind(parts[1], parts[0] if written else None, ctrl)
        if not written:                                   # the record declares the type of the component
            record = n.parent.parent
            place = [c.id for c in n.parent.named_children if c.type == "record_pattern_component"].index(n.id)
            self.hints[x] = "p%d|T:%s" % (place, base_type(record.named_children[0]))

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
            return frozenset([("v", self.scope[x])]) if x in self.scope else frozenset([("f", "", x)])
        if t == "switch_expression":
            return frozenset([("w", n.id)])
        if t == "lambda_expression":
            outer = self.scope
            self.scope = dict(outer)
            stack = [n.child_by_field_name("body")]
            for x, _ in lambda_names(n):
                self.scope[text(x)] = "~" + text(x)
            while stack:
                x = stack.pop()
                if x is not None and x.type != "class_body":
                    if x.type == "variable_declarator":
                        self.scope[text(x.child_by_field_name("name"))] = "~" + text(x.child_by_field_name("name"))
                    stack.extend(x.named_children)
            out = self.uses(n.child_by_field_name("body"))
            self.scope = outer
            return out | self.results.get(n.id, EMPTY) | {("n", self.function_of[n.id])} if n.id in self.function_of else out
        if t == "field_access":
            o = n.child_by_field_name("object")
            out = {("f", self.recv(o), text(n.child_by_field_name("field")))}
            return frozenset(out | self.uses(o))
        if t in ("method_invocation", "object_creation_expression", "explicit_constructor_invocation", "method_reference"):
            i = self.f.anon.get(n.id)
            if i is not None and n.id not in self.f.logged:
                return frozenset([("c", i)])
            a = n.child_by_field_name("arguments")
            return (self.shown(a) if a is not None else EMPTY) | (frozenset([("c", i)]) if i is not None else EMPTY)
        if t == "assignment_expression":
            out = self.uses(n.child_by_field_name("right"))
            if text(n.child_by_field_name("operator")) == "=":
                return out
            return out | self.uses(n.child_by_field_name("left")) | self.converted(n)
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
            r = self.recv(c)
            if r not in ("!", "0", "T:String", "T:int", "T:boolean", "T:char"):
                out |= {("s", r)}
        return out

    def converted(self, n):
        """text += object calls toString of the object (JLS 15.26.2)."""
        r = self.recv(n.child_by_field_name("right"))
        if text(n.child_by_field_name("operator")) != "+=" or r in ("!", "0", "T:String", "T:int", "T:boolean", "T:char"):
            return EMPTY
        return frozenset([("s", r)])

    def root(self, n):
        """The variable or field that holds the object, if the expression names one."""
        while n is not None and n.type in ("parenthesized_expression", "cast_expression", "array_access"):
            n = n.child_by_field_name("value") or n.child_by_field_name("array") or inner(n)
        if n is None or n.type in ("this", "super"):
            return None
        if n.type == "identifier":
            x = text(n)
            return ("v", self.scope[x]) if x in self.scope else ("f", "", x)
        if n.type == "field_access":
            return ("f", self.recv(n.child_by_field_name("object")), text(n.child_by_field_name("field")))
        if n.type in ("method_invocation", "object_creation_expression") and self.f.anon.get(n.id) is not None:
            return ("c", self.f.anon[n.id])
        return None

    def objects(self, n):
        """Variables, fields and calls whose object the value of the expression can be. An index does not matter: a[i] is an object of a."""
        if n.type == "ternary_expression":
            return self.objects(n.child_by_field_name("consequence")) | self.objects(n.child_by_field_name("alternative"))
        if n.type == "assignment_expression":
            return self.objects(n.child_by_field_name("right"))
        r = self.root(n)
        return {r} if r else set()

    def alias(self, x, value):
        self.aliases.setdefault(x, set()).update(self.objects(value))

    def renewed(self, n, x):
        """The assignment stands directly in the block of the declaration: every later use reads the new value, so it is a new variable."""
        s = n.parent
        if s is None or s.type != "expression_statement" or s.parent.id != self.home.get(x) or self.block != self.home.get(x) or self.lambdas:
            return x
        name = x.split("~")[0]
        return self.declare(name, self.types[x], self.args.get(x, ()))

    def assign(self, left, atoms, ctrl, line, value=None):
        whole = left.parent if left.type == "identifier" and left.parent.type == "assignment_expression" else None
        inside = left.type == "array_access"
        if left.type == "field_access":
            o = left.child_by_field_name("object")
            atoms = atoms | self.uses(o)
            if o.type not in ("this", "super"):                      # o.f = x fails when o is null
                self.risky.append(Def(self.uses(o), ctrl, line))
        while left.type in ("array_access", "parenthesized_expression"):
            if left.type == "array_access":
                atoms = atoms | self.uses(left.child_by_field_name("index"))
                left = left.child_by_field_name("array")
            else:
                left = inner(left)
        r = self.root(left)
        if r is None:
            return
        if inside:
            self.stores.append((r, atoms, ctrl, line))
        if r[0] == "v":
            x = self.renewed(whole, r[1]) if whole is not None else r[1]
            self.defs.setdefault(x, []).append(Def(atoms, ctrl, line))
            if value is not None:
                self.alias(x, value)
        elif r[0] == "f":
            self.writes.append(Write(r[1], r[2], atoms, ctrl, line))
            if value is not None and not inside:
                self.kept.append((r[1], r[2], tuple(self.objects(value))))

    # ---------- statements ----------
    def visit(self, n, ctrl):
        """Record definitions, writes, calls. Returns (leaves early, conditions that decide whether the code after it runs)."""
        t = n.type
        if t in TYPES:
            self.scopes[self.f.class_of.get(n.id, -1)] = {k: v for k, v in self.scope.items() if k != v}
        if t in SKIP:
            return False, ()
        line = n.start_point[0] + 1
        if t in SIMPLE:
            self.spot(n, self.uses(n) if t != "local_variable_declaration" else self.children(n), ctrl)
        if t == "block" or t in ("switch_block_statement_group", "constructor_body", "switch_block", "program"):
            outer = dict(self.scope)
            out = self.sequence(n.named_children, ctrl)
            if t != "switch_block_statement_group":
                self.scope = outer
            return out
        if t == "local_variable_declaration":
            for d in n.children_by_field_name("declarator"):
                v = d.child_by_field_name("value")
                if v is not None:
                    self.visit(v, ctrl)
                    atoms = self.uses(v)
                    ty = n.child_by_field_name("type")
                    if text(ty) == "var" and v.type == "object_creation_expression" and v.id not in self.f.class_of and v.children[1].type != ".":
                        ty = v.child_by_field_name("type")
                    x = self.declared(d.child_by_field_name("name"), ty, javafacts.dims(d))
                    if text(ty) == "var":                          # the type is that of the value
                        self.hints[x] = self.recv(v)
                    self.defs.setdefault(x, []).append(Def(atoms, ctrl, line))
                    self.alias(x, v)
                    if class_name(v):
                        self.args[x] = ((class_name(v), ()),)
                else:
                    self.declared(d.child_by_field_name("name"), n.child_by_field_name("type"), javafacts.dims(d))
            return False, ()
        if t == "assignment_expression":
            left, right = n.child_by_field_name("left"), n.child_by_field_name("right")
            self.visit(right, ctrl)
            atoms = self.uses(right)
            if text(n.child_by_field_name("operator")) != "=":
                atoms = atoms | self.uses(left) | self.converted(n)
            self.visit(right, ctrl)
            atoms |= self.results.get(right.id, EMPTY)
            self.visit(left, ctrl)
            self.assign(left, atoms, ctrl, line, right if n.child_by_field_name("operator").type == "=" else None)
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
        if t in ("switch_expression", "switch_statement"):
            self.switches.append(self.recv(n.child_by_field_name("condition")))
        if t in LOOPS or t in ("switch_expression", "switch_statement"):
            return self.loop(n, ctrl)
        if t in ("try_statement", "try_with_resources_statement"):
            return self.attempt(n, ctrl)
        if t in ("return_statement", "throw_statement"):      # the visit gives the value of a lambda and declares the variables of patterns
            for c in n.named_children:
                self.visit(c, ctrl)
        if t == "return_statement" and self.gathered:
            got, first = self.gathered[-1]
            got |= self.uses(n).union(*[self.conds[k] for k in ctrl if k not in first])
        if t == "return_statement" and not self.lambdas:
            for c in n.named_children:
                self.returned |= self.objects(c)
            own = n.named_children and n.named_children[0].type == "this"
            self.returns.append(Def(frozenset([("t",)]) if own else self.uses(n), ctrl, line))
        if t == "throw_statement":
            self.throws.append(Def(self.uses(n), ctrl, line))
        if t in ("return_statement", "throw_statement", "break_statement", "continue_statement"):
            if not self.lambdas:
                self.exits.append((t, label_of(n), ctrl))
            return not self.lambdas, ()
        if t == "field_access":
            self.loads.append((self.recv(n.child_by_field_name("object")), ctrl))
        if t == "method_invocation" and text(n.child_by_field_name("name")) == "forName":      # it initializes the class it names (JLS 12.4.1)
            a = [x for x in n.child_by_field_name("arguments").named_children if not x.type.endswith("comment")]
            s = joined(a[0]) if a else None
            if s:
                self.loads.append(("T:" + s.replace("$", "."), ctrl))
        if t == "assert_statement":                       # a throw that happens when the condition is false
            for c in n.named_children:
                self.visit(c, ctrl)
            k = self.cond(self.uses(n))
            self.throws.append(Def(self.conds[k], merge(ctrl, (k,)), line))
            return False, (k,)
        if t == "instanceof_expression":
            tested = n.child_by_field_name("left")
            self.visit(tested, ctrl)
            self.matched = self.uses(tested), self.objects(tested)
            if n.child_by_field_name("name") is not None:
                self.bind(n.child_by_field_name("name"), n.child_by_field_name("right"), ctrl)
            for c in n.named_children:
                if c.type == "record_pattern":
                    self.visit(c, ctrl)
            return False, ()
        if t in ("type_pattern", "record_pattern_component"):
            self.pattern(n, ctrl)
        if t == "record_pattern":
            i, tested = self.f.anon[n.id], self.matched
            line = n.start_point[0] + 1
            self.calls[i] = Call("<components>", "T:" + base_type(inner(n)), tested[0], (), ctrl, None, (), (), False, line)
            self.matched = tested[0] | {("c", i)}, tested[1]          # a binding inside is what an accessor returns
            result = self.generic(n, ctrl)
            self.matched = tested
            return result
        if t == "yield_statement":
            value = inner(n)
            self.visit(value, ctrl)
            self.yielded.append((self.uses(value), ctrl, self.recv(value)))
            if not self.lambdas:
                self.exits.append((t, None, ctrl))
            return not self.lambdas, ()
        if t == "switch_rule":
            result = self.generic(n, ctrl)
            body = n.named_children[-1]
            if body.type == "expression_statement":           # case x -> value;
                value = inner(body)
                self.yielded.append((self.uses(value), ctrl, self.recv(value)))
            return result
        operands = can_throw(n)
        if operands:
            self.risky.append(Def(EMPTY.union(*map(self.uses, operands)), ctrl, line))
        if t == "switch_label":
            for c in n.named_children:
                self.visit(c, ctrl)
            self.labels += [self.uses(c) for c in n.named_children if c.type != "pattern"]
            return False, ()
        if t == "labeled_statement":
            result = self.visit(n.named_children[-1], ctrl)
            self.exits = [x for x in self.exits if x[1] != label_of(n)]
            return result
        if t == "lambda_expression":
            self.lambdas += 1
            outer = dict(self.scope)
            f = self.function(n, [self.declared(x, ty) for x, ty in lambda_names(n)])
            b = n.child_by_field_name("body")
            if b is not None:
                self.body_of(n, b, merge(ctrl, (self.cond(frozenset([("d", f)])),)))
                self.yields[n.id] = "\\" + ("!" if b.type == "block" else self.recv(b))
            self.scope = outer
            self.lambdas -= 1
            return False, ()
        if t in ("method_invocation", "object_creation_expression", "explicit_constructor_invocation", "method_reference"):
            self.call(n, ctrl)
            return False, ()
        if t == "ternary_expression" or t == "binary_expression" and n.child_by_field_name("operator").type in ("&&", "||"):
            self.choice(n, ctrl)
            return False, ()
        return self.generic(n, ctrl)

    def generic(self, n, ctrl):
        leaves, more = False, ()
        for c in n.named_children:
            a, b = self.visit(c, ctrl)
            leaves |= a
            more = merge(more, b)
        return leaves, more

    def choice(self, n, ctrl):
        """c ? a : b, a && b, a || b: the first operand decides whether the others run."""
        first = n.child_by_field_name("condition") or n.child_by_field_name("left")
        self.visit(first, ctrl)
        others = [x for x in map(n.child_by_field_name, ("consequence", "alternative", "right")) if x is not None]
        if any(map(acts, others)):
            ctrl = merge(ctrl, (self.cond(self.uses(first)),))
        for x in others:
            self.visit(x, ctrl)

    def children(self, n):
        out = EMPTY
        for d in n.children_by_field_name("declarator"):
            v = d.child_by_field_name("value")
            if v is not None:
                out |= self.uses(v)
        return out

    def sequence(self, nodes, ctrl):
        leaves, all_more, outer = False, (), self.block
        for c in nodes:
            self.block = nodes[0].parent.id
            a, b = self.visit(c, ctrl)
            leaves |= a
            all_more = merge(all_more, b)
            ctrl = merge(ctrl, b)
        self.block = outer
        return leaves, all_more

    def loop(self, n, ctrl):
        head = n.child_by_field_name("condition") or n.child_by_field_name("value")
        if n.type not in LOOPS:
            self.matched = self.uses(head), self.objects(head)
        inner, k, exits, labels = ctrl, None, len(self.exits), len(self.labels)
        if n.type in LOOPS:
            self.loops.append((n.start_point[0] + 1, n.end_point[0] + 1))
        arms = len(self.yielded)
        outer = dict(self.scope)
        for x in n.children_by_field_name("init"):
            self.visit(x, ctrl)
        if head is not None:
            self.visit(head, ctrl)
            uses = self.uses(head)
            if n.type == "enhanced_for_statement":
                uses |= {("i", self.recv(head))}
            k = self.cond(uses)
            self.spot(head, self.conds[k], ctrl)
            inner = merge(ctrl, (k,))
            if n.type == "enhanced_for_statement":
                x = self.declared(n.child_by_field_name("name"), n.child_by_field_name("type"))
                self.defs.setdefault(x, []).append(Def(self.conds[k], ctrl, n.start_point[0] + 1))
                self.alias(x, head)                             # a change of the element is a change of the collection
        elif n.type == "for_statement":
            k = self.cond(EMPTY)                              # for (;;): only the jumps decide
            inner = merge(ctrl, (k,))
        for x in n.children_by_field_name("update"):
            self.visit(x, inner)
        b = n.child_by_field_name("body")
        leaves, more = self.visit(b, inner) if b is not None else (False, ())
        if n.type in LOOPS:
            self.end_loop(n, k, inner, exits)
        else:
            self.conds[k] = self.conds[k].union(*self.labels[labels:])      # what selects the arm
            del self.labels[labels:]
            if n.parent.type not in STATEMENTS:                             # the switch has a value
                self.end_switch(n, k, inner, arms)
            self.exits[exits:] = [x for x in self.exits[exits:] if x[:2] != ("break_statement", None)]
        self.scope = outer
        return leaves, merge(inner[len(ctrl):], more) if leaves else ()

    def end_switch(self, n, k, inner, first):
        """The value is one of the values of the arms; what selects the arm is a part of it."""
        mine = self.yielded[first:]
        del self.yielded[first:]
        chosen = [self.conds[x] for _, ctrl, _ in mine for x in ctrl if x not in inner]
        self.values[n.id] = self.conds[k].union(*[atoms for atoms, _, _ in mine], *chosen)
        self.yields[n.id] = self.one_of([shape for _, _, shape in mine] or ["!"])

    def end_loop(self, n, k, inner, first):
        """A jump out of a loop decides whether the next pass runs, so it controls the whole body, also the part above the jump."""
        own = label_of(n.parent) if n.parent.type == "labeled_statement" else None
        for statement, label, ctrl in self.exits[first:]:
            if not (statement == "continue_statement" and label in (None, own)):
                self.conds[k] = self.conds[k].union(*[self.conds[x] for x in ctrl if x not in inner])
        self.exits[first:] = [x for x in self.exits[first:] if x[1] is not None or x[0] not in ("break_statement", "continue_statement")]

    def attempt(self, n, ctrl):
        before = set(self.calls)
        thrown, risked = len(self.throws), len(self.risky)
        r = n.child_by_field_name("resources")
        outer = dict(self.scope)
        for x in r.named_children if r is not None else ():
            if x.type != "resource":
                continue
            v = x.child_by_field_name("value")
            if v is not None:
                self.visit(v, ctrl)
                atoms = self.uses(v)
                name = self.declared(x.child_by_field_name("name"), x.child_by_field_name("type"))
                self.defs.setdefault(name, []).append(Def(atoms, ctrl, x.start_point[0] + 1))
                self.alias(name, v)
                self.spot(x, atoms, ctrl)
                self.close(x, "=" + name, ("v", name), ctrl)
            else:
                held = inner(x)
                self.visit(held, ctrl)
                self.close(x, self.recv(held), self.root(held), ctrl)
        leaves, more = self.visit(n.child_by_field_name("body"), ctrl)
        self.scope = outer
        if any(map(swallows, n.named_children)):
            self.swallowed[0].update(set(self.calls) - before)
            self.swallowed[1].update(range(thrown, len(self.throws)))
        source = frozenset([("x", tuple(sorted(set(self.calls) - before)))]).union(*[d.atoms for d in self.throws[thrown:] + self.risky[risked:]])
        guards = ()
        for d in self.throws[thrown:]:
            guards = merge(guards, d.ctrl)
        for c in n.named_children:
            if c.type == "catch_clause":
                p = [x for x in c.named_children if x.type == "catch_formal_parameter"]
                name = p[0].child_by_field_name("name") if p else None
                if name is not None:
                    ty = [x for x in p[0].named_children if x.type == "catch_type"]
                    kinds = [k for k in ty[0].named_children if not k.type.endswith("comment")] if ty else []
                    x = self.declared(name, kinds[0] if len(kinds) == 1 else None)
                    if len(kinds) > 1:                        # catch (A | B e): e has the common supertype
                        self.hints[x] = self.one_of(["T:" + base_type(k) for k in kinds])
                    self.defs.setdefault(x, []).append(Def(source, merge(ctrl, guards), c.start_point[0] + 1))
                k = self.cond(source)
                a, b = self.visit(c.child_by_field_name("body"), merge(merge(ctrl, guards), (k,)))      # the clause runs when the throw does
                self.scope = dict(outer)
                leaves |= a
                more = merge(more, merge((k,), b) if a else b)
            elif c.type == "finally_clause":
                a, b = self.visit(c.named_children[-1], ctrl)
                leaves |= a
                more = merge(more, b)
        return leaves, more

    def close(self, resource, where, root, ctrl):
        """try (...) calls close() on the resource when the block is left."""
        i = self.f.anon[resource.id]
        holder = frozenset([root]) if root else EMPTY
        self.calls[i] = Call("close", where, holder, (), ctrl, root, (), (), True, resource.start_point[0] + 1)

    def call(self, n, ctrl):
        o = n.child_by_field_name("object")
        if n.type == "method_reference" and n.named_children:
            o = n.named_children[0]
        elif n.type in ("object_creation_expression", "explicit_constructor_invocation") and n.named_children and n.children[1].type == ".":
            o = n.named_children[0]                         # outer.new Inner(), outer.super()
        a = n.child_by_field_name("arguments")
        args = [x for x in a.named_children if not x.type.endswith("comment")] if a is not None else []
        if o is not None:
            self.visit(o, ctrl)
        lambdas = {x.id: self.function(x, []) for x in args if x.type == "lambda_expression"}
        values = [self.uses(x) for x in args]
        base = self.uses(o) if o is not None else EMPTY
        i = self.f.anon.get(n.id)
        for j, x in enumerate(args):
            if x.type == "lambda_expression":
                source = base.union(*[v for k, v in enumerate(values) if k != j])
                outer = dict(self.scope)
                names = [self.declared(y, ty) for y, ty in lambda_names(x)]
                self.functions[lambdas[x.id]] = tuple(names)
                for k, (y, (_, ty)) in enumerate(zip(names, lambda_names(x))):
                    if ty is None and i is not None:
                        self.hints[y] = "L%d:%d:%d" % (i, j, k)
                for y in names:
                    self.defs.setdefault(y, []).append(Def(source, ctrl, n.start_point[0] + 1))
                    if o is not None:
                        self.alias(y, o)                              # an element of the collection that the lambda walks over
                b = x.child_by_field_name("body")
                self.lambdas += 1
                if b is not None:
                    called = (self.cond(frozenset([("d", lambdas[x.id])])),)
                    self.body_of(x, b, merge(ctrl, (self.cond(frozenset([("l", i, j)])),) + called) if i is not None else merge(ctrl, called))
                    self.yields[x.id] = "\\" + ("!" if b.type == "block" else self.recv(b))
                self.lambdas -= 1
                self.scope = outer
                continue
            self.visit(x, ctrl)
        values = [v | (EMPTY if x.type == "lambda_expression" else self.uses(x)) | self.results.get(x.id, EMPTY) for v, x in zip(values, args)]
        for j, x in enumerate(args):
            k = self.f.anon.get(x.id) if x.type == "method_reference" else None
            source = base.union(*[v for other, v in enumerate(values) if other != j])
            if k is not None and source:
                self.calls[k] = self.calls[k]._replace(args=(source,))
        if n.id in self.f.class_of:
            self.scopes[self.f.class_of[n.id]] = {k: v for k, v in self.scope.items() if k != v}
        if i is None:
            self.spot(n, self.uses(n), ctrl)
            return
        name = n.child_by_field_name("name")
        bare = n.parent is not None and (n.parent.type == "expression_statement"
                                         or n.parent.type == "lambda_expression" and n.parent.child_by_field_name("body") == n)
        if n.type == "object_creation_expression":
            ty = base_type(n.child_by_field_name("type"))
            where = "@%d" % self.f.class_of[n.id] if n.id in self.f.class_of else f"N:{ty}|{self.recv(o)}" if o is not None else "T:" + ty
        elif n.type == "explicit_constructor_invocation":
            where = "^" if n.child_by_field_name("constructor").type == "super" else ""
        elif n.type == "enum_constant":
            where = "T:" + javafacts.simple_name(self.f.types[self.owner(n)][0])
        elif qualified_super(n, o):
            where = "^" + qualified_super(n, o)
        else:
            where = self.recv(o) if o is not None else ""
        plain = n.type in ("method_invocation", "method_reference")
        self.calls[i] = Call(text(name) if name is not None and n.type == "method_invocation" else "<ref>" if n.type == "method_reference" else "<init>",
                             where, base, tuple(values), ctrl, self.root(o) if o is not None and plain else None,
                             tuple(("t",) if x.type == "this" else self.root(x) for x in args),
                             tuple(self.recv(x) for x in args), bare, (name or n).start_point[0] + 1, explicit_type_arguments(n))

    def body_of(self, n, b, ctrl):
        self.gathered.append((set(), ctrl))
        self.visit(b, ctrl)
        got, _ = self.gathered.pop()
        self.results[n.id] = frozenset(got) if b.type == "block" else self.uses(b)

    def owner(self, n):
        n = n.parent
        while n.id not in self.f.class_of:
            n = n.parent
        return self.f.class_of[n.id]


def merge(a, b):
    return a + tuple(x for x in b if x not in a) if b else a


def bounds(node):
    """Bounds of the type variables a class or method declares: <T extends Foo<T> & Bar> gives {'T': ('Foo', 'Bar')}."""
    out = {}
    for c in node.children:
        if c.type == "type_parameters":
            for p in c.named_children:
                names = [x for x in p.named_children if x.type in ("type_identifier", "identifier")]
                limit = [x for x in p.named_children if x.type == "type_bound"]
                if names:
                    out[text(names[0])] = tuple(base_type(x) for x in limit[0].named_children) if limit and limit[0].named_children else ("Object",)
    return out


def bound_arguments(node):
    """{type variable: (bound, type arguments of the bound)} for the variables with a generic bound."""
    out = {}
    for c in node.children:
        if c.type == "type_parameters":
            for p in c.named_children:
                names = [x for x in p.named_children if x.type in ("type_identifier", "identifier")]
                limit = [x for x in p.named_children if x.type == "type_bound"]
                if names and limit and limit[0].named_children and type_args(limit[0].named_children[0]):
                    out[text(names[0])] = base_type(limit[0].named_children[0]), type_args(limit[0].named_children[0])
    return out


def members(f, root):
    """Type arguments of fields {(class index, field): args} and of method results {method index: args}; bounds of type variables
    {(class index, name): bound} and {(None, method index, name): bound}; methods marked @Override;
    classes named by a literal, X.class or "a.b.X", and #name for a string that can name a method when the file looks methods up by name; type arguments of the supertypes; classes named in annotations inside a class."""
    fields, results, private = {}, {}, set()
    limits, parents, marks, extending = {}, {}, {}, set()      # extending: classes whose first supertype is a class
    starts = {(t[3], t[4], javafacts.simple_name(t[0])): i for i, t in enumerate(f.types)}
    stack = [(root, -1)]
    while stack:
        n, ti = stack.pop()
        if n.type in TYPES:
            ti = starts.get((n.start_point[0] + 1, n.end_point[0] + 1, text(n.child_by_field_name("name"))), -1)
            limits.update({(ti, k): v for k, v in bounds(n).items()})
            limits.update({("args", ti, None, k): v for k, v in bound_arguments(n).items()})
            parents[ti] = generic_supers(n)
            if n.child_by_field_name("superclass") is not None:
                extending.add(ti)
        elif n.type == "object_creation_expression" and n.id in f.class_of:
            parents[f.class_of[n.id]] = [type_args(n.child_by_field_name("type"))]
            extending.add(f.class_of[n.id])                       # or an interface: then it keeps more, not less
        elif n.type in ("field_declaration", "constant_declaration"):      # the second is a field of an interface
            hidden = any(x.type == "private" for c in n.children if c.type == "modifiers" for x in c.children)
            private.update((ti, text(d.child_by_field_name("name"))) for d in n.children_by_field_name("declarator") if hidden)
            a = type_args(n.child_by_field_name("type"))
            for d in n.children_by_field_name("declarator"):
                v = d.child_by_field_name("value")
                if a or v is not None and class_name(v):
                    fields[ti, text(d.child_by_field_name("name"))] = a or ((class_name(v), ()),)
        if n.type == "class_body" and n.parent.id in f.class_of:
            ti = f.class_of[n.parent.id]
        if n.type == "class_literal" and n.named_children and inside_annotation(n):
            marks.setdefault(ti, set()).add(base_type(n.named_children[0]))
        stack.extend((c, ti) for c in n.named_children)
    for slot, (node, _, _) in enumerate(f.nodes):
        a = type_args(node.child_by_field_name("type")) if node.type == "method_declaration" else ()
        if a:
            results[slot] = a
        limits.update({(None, slot, k): v for k, v in bounds(node).items()})
        limits.update({("args", None, slot, k): v for k, v in bound_arguments(node).items()})
    named, members, lookup = set(), set(), False
    stack = [root]
    while stack:
        n = stack.pop()
        lookup |= n.type == "method_invocation" and text(n.child_by_field_name("name")) in LOOKUP
        if n.type == "class_literal" and n.named_children:
            named.add(base_type(n.named_children[0]))
        elif n.type in ("string_literal", "binary_expression"):
            s = joined(n)
            if s and CLASS_NAME.fullmatch(s):
                named.add(s)
            elif s and MEMBER_NAME.fullmatch(s):
                members.add("#" + s)
        stack.extend(n.named_children)
    named |= members                                  # names of methods: the file that looks them up can be another one
    if lookup:
        named.add("?lookup")
    return fields, results, limits, {slot for slot, (node, _, _) in enumerate(f.nodes) if node.type == "method_declaration" and any(
        c.type == "modifiers" and b"@Override" in c.text for c in node.children)}, named, parents, marks, extending, private


def generic_supers(node):
    """Type arguments of the supertypes, in the order of javafacts.supers_of."""
    out = []
    for c in node.children:
        if c.type in ("superclass", "super_interfaces", "extends_interfaces"):
            stack = list(c.named_children)
            while stack:
                x = stack.pop(0)
                if x.type == "type_list":
                    stack = list(x.named_children) + stack
                else:
                    out.append(type_args(x))
    return out


SUMS = {}                                      # node of a sum -> its text, for the file that is being read


def joined(n):
    """Text of a string constant, written in one piece or as a sum."""
    if n.type == "string_literal":
        return text(n)[1:-1]
    if n.type != "binary_expression" or n.child_by_field_name("operator").type != "+":
        return None
    if n.id not in SUMS:                       # a sum of thousands of strings is asked for at each of its parts
        b = joined(n.child_by_field_name("right"))
        a = joined(n.child_by_field_name("left")) if b is not None else None
        SUMS[n.id] = a + b if a is not None else None
    return SUMS[n.id]


def class_name(n):
    s = joined(n)
    return s if s and CLASS_NAME.fullmatch(s) else None


def inside_annotation(n):
    while n is not None and n.type not in TYPES and n.type != "block":
        if n.type == "annotation":
            return True
        n = n.parent
    return False


def safe(data, n, f=None):
    """parse, or empty facts for the n methods of a file that cannot be read. f: the file as javafacts.parse_file read it."""
    if not n:
        return [], {}, {}, {}, {}, set(), set(), {}, {}, set(), set()
    try:
        return parse(data, f)
    except (RecursionError, AttributeError, IndexError, TypeError):
        return [EMPTY_FACTS] * n, {}, {}, {}, {}, set(), set(), {}, {}, set(), set()


def parse(data, f=None):
    """(facts of every method in the order of javafacts.parse, {class index: enclosing method index}, type arguments of fields, of results)."""
    f = f or javafacts.parse_file(data)
    root = f.root
    SUMS.clear()
    return ([Method(node, bodies, body, f).facts for node, bodies, body in f.nodes], dict(f.enclosing)) + members(f, root)
