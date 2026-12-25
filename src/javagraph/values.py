"""What every value inside one method is made of and which conditions decide that code runs. Knows nothing about the other files.

An expression is described by a tuple:
  ("local", name)            a local variable or a parameter; a second variable with the same name in the method is called name~2
  ("field", owner, name)     a field, owner is the description of the object; THIS also for a bare name that is not a local variable
  ("call", i)                the result of call i of the method
  ("this",) ("super",)       ("null",)       ("unknown",)
  ("type", name, args)       an object of a type written in the code: new X<A>(), (X) y, a literal
  ("class", k)               an object of class k of the file, a class declared at this place
  ("inner", name, outer)     outer.new Name()
  ("element", array)         ("arithmetic", a, b)      ("lambda", value of its body)

A source is one thing a value is made of. The first three descriptions are sources, and also:
  ("this",)                  the object itself
  ("text", object)           its toString                ("elements", object)  its iterator
  ("thrown", calls)          an exception thrown by one of these calls
  ("runs", i, k)             the code is a lambda passed as argument k to call i: it runs when somebody calls it
"""

import re
from typing import NamedTuple

from .syntax import (COMMENTS, CONSTRUCTOR, FIELD_NODES, TYPE_KINDS, TypeRef, array_suffix, arguments, base_type, line_of, parameters, text_of, type_args)

THIS, SUPER, NULL, UNKNOWN = ("this",), ("super",), ("null",), ("unknown",)
STRING, BOOLEAN, INT = ("type", "String", ()), ("type", "boolean", ()), ("type", "int", ())
METHOD_REFERENCE = "<ref>"
NOTHING = frozenset()


class Assignment(NamedTuple):
    """A value and the conditions under which it is assigned, returned or thrown."""
    sources: frozenset
    conditions: tuple       # indexes in MethodValues.conditions
    line: int


class FieldWrite(NamedTuple):
    owner: tuple            # description of the object
    name: str
    sources: frozenset
    conditions: tuple
    line: int


class Store(NamedTuple):
    """array[i] = value"""
    holder: tuple
    sources: frozenset
    conditions: tuple
    line: int


class Call(NamedTuple):
    name: str               # METHOD_REFERENCE for a::b
    receiver: tuple         # description of the object
    receiver_sources: frozenset
    args: tuple             # sources of every argument
    conditions: tuple
    receiver_holder: tuple  # the variable, field or call that holds the object, or None
    arg_holders: tuple
    arg_shapes: tuple       # description of every argument
    is_statement: bool      # nobody uses the result
    line: int


class Statement(NamedTuple):
    start: int
    end: int
    sources: frozenset
    conditions: tuple


class MethodValues(NamedTuple):
    params: tuple           # names of the variables
    locals: dict            # variable -> TypeRef
    assignments: dict       # variable -> [Assignment]
    writes: list            # FieldWrite
    calls: dict             # index in MethodDecl.calls -> Call
    returns: list           # Assignment
    throws: list            # Assignment
    conditions: list        # sources of every condition
    statements: list
    stores: list
    captured: dict          # index of a class declared in the method -> {name: variable} that its code sees


EMPTY_VALUES = MethodValues((), {}, {}, [], {}, [], [], [], [], [], {})

SIMPLE_STATEMENTS = {"expression_statement", "local_variable_declaration", "return_statement", "throw_statement", "assert_statement",
                     "explicit_constructor_invocation", "yield_statement", "field_declaration"}
JUMPS = ("return_statement", "throw_statement", "break_statement", "continue_statement", "yield_statement")
BLOCKS = ("block", "switch_block_statement_group", "constructor_body", "switch_block", "program")
LOOPS = ("while_statement", "do_statement", "for_statement", "enhanced_for_statement", "switch_expression", "switch_statement")
CALLS = ("method_invocation", "object_creation_expression", "explicit_constructor_invocation", "method_reference")
NO_VALUE = {"class_body", *COMMENTS, "type_identifier", "generic_type", "modifiers", "annotation", "marker_annotation", "class_literal", "this", "super",
            *TYPE_KINDS}
LITERALS = {"string_literal": STRING, "true": BOOLEAN, "false": BOOLEAN, "character_literal": ("type", "char", ()), "null_literal": NULL,
            "instanceof_expression": BOOLEAN}
COMPARISONS = {"==", "!=", "<", ">", "<=", ">=", "&&", "||"}
PLAIN_TEXT = (UNKNOWN, NULL, STRING, INT, BOOLEAN, ("type", "char", ()))


def read_values(tree):
    """MethodValues of every method of the SyntaxTree, in the same order."""
    return [MethodReader(tree, node, bodies).values() for node, bodies in tree.bodies]


def merge(a, b):
    return a + tuple(x for x in b if x not in a) if b else a


def lambda_params(node):
    """[(name node, type node or None)]"""
    params = node.child_by_field_name("parameters")
    if params is None:
        return []
    if params.type == "identifier":
        return [(params, None)]
    return [(p.child_by_field_name("name") or p, p.child_by_field_name("type")) for p in params.named_children]


def written_type(node):
    return ("type", base_type(node), type_args(node))


class MethodReader:
    def __init__(self, tree, node, bodies):
        self.tree = tree
        self.assignments, self.writes, self.calls, self.returns, self.throws = {}, [], {}, [], []
        self.conditions, self.statements, self.stores, self.captured = [], [], [], {}
        self.locals = {}
        self.scope = {}             # name in this place -> its variable
        self.block = None           # the block that is read now
        self.block_of = {}          # variable -> block of its declaration
        self.lambda_depth = 0
        self.lambda_results = {}    # node id of a lambda -> description of the value of its body
        self.params = tuple(self.declare(*p) for p in self.parameters_of(node))
        if node.type in FIELD_NODES:
            self.field_values(node)
        elif node.type == "enum_constant":
            self.call(node, ())
            self.writes.append(FieldWrite(THIS, text_of(node.child_by_field_name("name")), frozenset([("call", tree.call_index[node.id])]), (), line_of(node)))
        else:
            self.sequence(bodies, ())

    @staticmethod
    def parameters_of(node):
        if node.type == "compact_constructor_declaration":      # its parameters are those of the record
            return parameters(node.parent.parent)
        return parameters(node) if node.type in ("method_declaration", "constructor_declaration") else ()

    def values(self):
        return MethodValues(self.params, self.locals, self.assignments, self.writes, self.calls, self.returns, self.throws, self.conditions,
                            self.statements, self.stores, self.captured)

    def field_values(self, node):
        for d in node.children_by_field_name("declarator"):
            value = d.child_by_field_name("value")
            if value is not None:
                self.visit(value, ())
                sources = self.sources(value)
                self.writes.append(FieldWrite(THIS, text_of(d.child_by_field_name("name")), sources, (), line_of(d)))
                self.statement(node, sources, ())

    # ---------- variables ----------
    def declare(self, name, kind="", args=()):
        variable, number = name, 2
        while variable in self.locals:
            variable, number = f"{name}~{number}", number + 1
        self.scope[name], self.block_of[variable] = variable, self.block
        self.locals[variable] = TypeRef("" if kind in ("var", "var[]") else kind, args)
        return variable

    def declare_node(self, name, kind, suffix=""):
        return self.declare(text_of(name), base_type(kind) + suffix if kind is not None else "", type_args(kind))

    def assign(self, variable, sources, conditions, line):
        self.assignments.setdefault(variable, []).append(Assignment(sources, conditions, line))

    def statement(self, node, sources, conditions):
        self.statements.append(Statement(line_of(node), node.end_point[0] + 1, sources, conditions))

    def condition(self, sources):
        self.conditions.append(sources)
        return len(self.conditions) - 1

    def holder(self, node):
        """The variable, field or call that holds the object, None when the expression names none."""
        while node is not None and node.type in ("parenthesized_expression", "cast_expression", "array_access"):
            node = node.child_by_field_name("value") or node.child_by_field_name("array") or node.named_children[0]
        if node is None:
            return None
        if node.type in ("identifier", "field_access"):
            return self.variable_or_field(node)
        if node.type in ("method_invocation", "object_creation_expression") and node.id in self.tree.call_index:
            return ("call", self.tree.call_index[node.id])
        return None

    def variable_or_field(self, node):
        if node.type == "field_access":
            return ("field", self.describe(node.child_by_field_name("object")), text_of(node.child_by_field_name("field")))
        name = text_of(node)
        return ("local", self.scope[name]) if name in self.scope else ("field", THIS, name)

    # ---------- what is known about the type of an expression ----------
    def describe(self, node):
        if node is None or node.type == "this":
            return THIS
        kind = node.type
        if kind in DESCRIBE:
            return DESCRIBE[kind](self, node)
        if kind.endswith("integer_literal"):
            return ("type", "long", ()) if text_of(node)[-1] in "lL" else INT
        if kind.endswith("floating_point_literal"):
            return ("type", "float" if text_of(node)[-1] in "fF" else "double", ())
        return LITERALS.get(kind, UNKNOWN)

    def describe_string(self, node):
        named = self.tree.class_name(node)
        return ("type", "String", (TypeRef(named),)) if named else STRING

    def describe_field(self, node):
        owner, name = node.child_by_field_name("object"), text_of(node.child_by_field_name("field"))
        if name == "this":
            return ("type", text_of(owner), ())
        if owner.type in ("this", "super"):
            return ("field", THIS, name)
        text = text_of(node)
        if name[:1].isupper() and re.fullmatch(r"[\w.]+", text) and text.split(".")[0] not in self.scope:
            return ("type", text, ())
        return ("field", self.describe(owner), name)

    def describe_call(self, node):
        return ("call", self.tree.call_index[node.id]) if node.id in self.tree.call_index else UNKNOWN

    def describe_creation(self, node):
        if node.id in self.tree.class_index:
            return ("class", self.tree.class_index[node.id])
        return written_type(node.child_by_field_name("type"))

    def describe_class_literal(self, node):
        return ("type", "Class", (TypeRef(base_type(node.named_children[0])),) if node.named_children else ())

    def describe_new_array(self, node):
        dimensions = sum(c.type in ("dimensions", "dimensions_expr") for c in node.children)
        return ("type", base_type(node.child_by_field_name("type")) + "[]" * max(1, dimensions), ())

    def describe_ternary(self, node):
        a, b = self.describe(node.child_by_field_name("consequence")), self.describe(node.child_by_field_name("alternative"))
        return b if a in (NULL, UNKNOWN) else a

    def describe_unary(self, node):
        return BOOLEAN if node.child_by_field_name("operator").type == "!" else self.describe(node.child_by_field_name("operand"))

    def describe_binary(self, node):
        if self.tree.class_name(node):
            return self.describe_string(node)
        if node.child_by_field_name("operator").type in COMPARISONS:
            return BOOLEAN
        a, b = self.describe(node.child_by_field_name("left")), self.describe(node.child_by_field_name("right"))
        if STRING in (a, b):
            return STRING
        if UNKNOWN in (a, b):
            return UNKNOWN
        return a if a == b else ("arithmetic", a, b)

    def describe_lambda(self, node):
        return self.lambda_results.get(node.id, ("lambda", UNKNOWN))

    def describe_parentheses(self, node):
        return self.describe(next((c for c in node.named_children if c.type not in COMMENTS), None))

    # ---------- what a value is made of ----------
    def sources(self, node):
        kind = node.type
        if kind in NO_VALUE:
            return NOTHING
        if kind == "identifier":
            return frozenset([self.variable_or_field(node)])
        if kind == "field_access":
            return self.sources(node.child_by_field_name("object")) | {self.variable_or_field(node)}
        if kind in CALLS:
            return self.call_sources(node)
        if kind == "lambda_expression":
            return self.lambda_sources(node)
        if kind == "assignment_expression":
            right = self.sources(node.child_by_field_name("right"))
            return right if node.child_by_field_name("operator").type == "=" else right | self.sources(node.child_by_field_name("left"))
        if kind == "cast_expression":
            return self.sources(node.child_by_field_name("value"))
        if kind == "instanceof_expression":
            return self.sources(node.child_by_field_name("left"))
        if kind == "binary_expression" and node.child_by_field_name("operator").type == "+":
            return self.text_sources(node)
        return NOTHING.union(*[self.sources(c) for c in node.named_children])

    def call_sources(self, node):
        i = self.tree.call_index.get(node.id)
        own = frozenset([("call", i)]) if i is not None else NOTHING
        if i is not None and node.id not in self.tree.logger_calls:
            return own
        args = node.child_by_field_name("arguments")            # a log statement shows its arguments
        return own | self.text_sources(args) if args is not None else own

    def lambda_sources(self, node):
        """Values of the outside that the body of a lambda uses; its own variables are renamed to ~name and lead nowhere."""
        outer, self.scope = self.scope, dict(self.scope)
        body = node.child_by_field_name("body")
        names, stack = [text_of(name) for name, _ in lambda_params(node)], [body]
        while stack:
            x = stack.pop()
            if x is not None and x.type != "class_body":
                if x.type == "variable_declarator":
                    names.append(text_of(x.child_by_field_name("name")))
                stack.extend(x.named_children)
        self.scope.update((name, "~" + name) for name in names)
        out = self.sources(body)
        self.scope = outer
        return out

    def text_sources(self, node):
        """Sources of the operands, and their toString when they are objects."""
        out = set()
        for c in node.named_children:
            out |= self.sources(c)
            shape = self.describe(c)
            if shape not in PLAIN_TEXT:
                out.add(("text", shape))
        return frozenset(out)

    # ---------- assignments ----------
    def assign_to(self, left, sources, conditions, line):
        whole = left.parent if left.type == "identifier" and left.parent.type == "assignment_expression" else None
        is_element = left.type == "array_access"
        if left.type == "field_access":
            sources = sources | self.sources(left.child_by_field_name("object"))
        while left.type in ("array_access", "parenthesized_expression"):
            if left.type == "array_access":
                sources = sources | self.sources(left.child_by_field_name("index"))
                left = left.child_by_field_name("array")
            else:
                left = left.named_children[0]
        holder = self.holder(left)
        if holder is None:
            return
        if is_element:
            self.stores.append(Store(holder, sources, conditions, line))
        if holder[0] == "local":
            variable = holder[1] if whole is None else self.new_version(whole, holder[1])
            self.assign(variable, sources, conditions, line)
        elif holder[0] == "field":
            self.writes.append(FieldWrite(holder[1], holder[2], sources, conditions, line))

    def new_version(self, assignment, variable):
        """An assignment that stands directly in the block of the declaration replaces the value for all code after it, so it starts a new variable."""
        statement, home = assignment.parent, self.block_of.get(variable)
        if self.lambda_depth or self.block != home or statement is None or statement.type != "expression_statement" or statement.parent.id != home:
            return variable
        return self.declare(variable.split("~")[0], *self.locals[variable])

    # ---------- statements ----------
    def visit(self, node, conditions):
        """Record assignments, writes and calls under the given conditions.
        Returns (the code can leave the method or the loop here, conditions that then decide whether the code after it runs)."""
        kind = node.type
        if kind in NO_VALUE:
            if kind in TYPE_KINDS:
                self.capture(node)
            return False, ()
        if kind in SIMPLE_STATEMENTS:
            self.statement(node, self.sources(node) if kind != "local_variable_declaration" else self.declared_sources(node), conditions)
        if kind in STATEMENTS:
            return STATEMENTS[kind](self, node, conditions)
        return self.visit_all(node.named_children, conditions)

    def visit_all(self, nodes, conditions):
        leaves, more = False, ()
        for c in nodes:
            leaves_here, more_here = self.visit(c, conditions)
            leaves, more = leaves or leaves_here, merge(more, more_here)
        return leaves, more

    def capture(self, node):
        self.captured[self.tree.class_index.get(node.id, -1)] = {name: variable for name, variable in self.scope.items() if name != variable}

    def declared_sources(self, node):
        values = [d.child_by_field_name("value") for d in node.children_by_field_name("declarator")]
        return NOTHING.union(*[self.sources(v) for v in values if v is not None])

    def sequence(self, nodes, conditions):
        """Statements one after another: a statement that can leave adds its conditions to all the next ones."""
        leaves, more = False, ()
        for c in nodes:
            leaves_here, more_here = self.visit(c, conditions)
            leaves, more, conditions = leaves or leaves_here, merge(more, more_here), merge(conditions, more_here)
        return leaves, more

    def on_block(self, node, conditions):
        outer_scope, outer_block = dict(self.scope), self.block
        self.block = node.id
        out = self.sequence(node.named_children, conditions)
        self.block = outer_block
        if node.type != "switch_block_statement_group":
            self.scope = outer_scope
        return out

    def on_declaration(self, node, conditions):
        for d in node.children_by_field_name("declarator"):
            name, value, kind = d.child_by_field_name("name"), d.child_by_field_name("value"), node.child_by_field_name("type")
            if value is None:
                self.declare_node(name, kind, array_suffix(d))
                continue
            self.visit(value, conditions)
            sources = self.sources(value)
            if text_of(kind) == "var" and value.type == "object_creation_expression":
                kind = value.child_by_field_name("type")
            variable = self.declare_node(name, kind, array_suffix(d))
            self.assign(variable, sources, conditions, line_of(node))
            if self.tree.class_name(value):
                self.locals[variable] = TypeRef(self.locals[variable].name, (TypeRef(self.tree.class_name(value)),))
        return False, ()

    def on_assignment(self, node, conditions):
        left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
        sources = self.sources(right)
        if node.child_by_field_name("operator").type != "=":
            sources = sources | self.sources(left)
        self.visit(right, conditions)
        self.visit(left, conditions)
        self.assign_to(left, sources, conditions, line_of(node))
        return False, ()

    def on_update(self, node, conditions):
        target = node.named_children[0]
        self.assign_to(target, self.sources(target), conditions, line_of(node))
        self.visit(target, conditions)
        return False, ()

    def on_if(self, node, conditions):
        test = node.child_by_field_name("condition")
        self.visit(test, conditions)
        sources = self.sources(test)
        own = (self.condition(sources),)
        self.statement(test, sources, conditions)
        branches = [node.child_by_field_name(x) for x in ("consequence", "alternative")]
        leaves, more = self.visit_all([x for x in branches if x is not None], merge(conditions, own))
        return leaves, merge(own, more) if leaves else ()

    def on_loop(self, node, conditions):
        outer, inner = dict(self.scope), conditions
        self.visit_all(node.children_by_field_name("init"), conditions)
        head = node.child_by_field_name("condition") or node.child_by_field_name("value")
        if head is not None:
            is_for_each = node.type == "enhanced_for_statement"
            self.visit(head, conditions)
            sources = self.sources(head)
            if is_for_each:
                sources = sources | {("elements", self.describe(head))}
            inner = merge(conditions, (self.condition(sources),))
            self.statement(head, sources, conditions)
            if is_for_each:
                variable = self.declare_node(node.child_by_field_name("name"), node.child_by_field_name("type"))
                self.assign(variable, sources, conditions, line_of(node))
        self.visit_all(node.children_by_field_name("update"), inner)
        body = node.child_by_field_name("body")
        leaves, more = self.visit(body, inner) if body is not None else (False, ())
        self.scope = outer
        return leaves, merge(inner[len(conditions):], more) if leaves else ()

    def on_return(self, node, conditions):
        if not self.lambda_depth:
            is_this = bool(node.named_children) and node.named_children[0].type == "this"
            self.returns.append(Assignment(frozenset([THIS]) if is_this else self.sources(node), conditions, line_of(node)))
        return self.on_jump(node, conditions)

    def on_throw(self, node, conditions):
        if not self.lambda_depth:
            self.throws.append(Assignment(self.sources(node), conditions, line_of(node)))
        return self.on_jump(node, conditions)

    def on_jump(self, node, conditions):
        self.visit_all(node.named_children, conditions)
        return not self.lambda_depth, ()

    # ---------- exceptions ----------
    def on_try(self, node, conditions):
        calls_before, throws_before, outer = set(self.calls), len(self.throws), dict(self.scope)
        resources = node.child_by_field_name("resources")
        for x in resources.named_children if resources is not None else ():
            self.open_resource(x, conditions)
        leaves, more = self.visit(node.child_by_field_name("body"), conditions)
        self.scope = outer
        thrown = self.throws[throws_before:]
        caught = frozenset([("thrown", tuple(sorted(set(self.calls) - calls_before)))]).union(*[t.sources for t in thrown])
        guards = ()
        for t in thrown:
            guards = merge(guards, t.conditions)
        for clause in node.named_children:
            leaves_here, more_here = False, ()
            if clause.type == "catch_clause":
                leaves_here, more_here = self.catch(clause, caught, guards, conditions)
                self.scope = dict(outer)
            elif clause.type == "finally_clause":
                leaves_here, more_here = self.visit(clause.named_children[-1], conditions)
            leaves, more = leaves or leaves_here, merge(more, more_here)
        return leaves, more

    def open_resource(self, node, conditions):
        value = node.child_by_field_name("value")
        if value is None:
            self.visit(node, conditions)
            return
        self.visit(value, conditions)
        sources = self.sources(value)
        self.assign(self.declare_node(node.child_by_field_name("name"), node.child_by_field_name("type")), sources, conditions, line_of(node))
        self.statement(node, sources, conditions)

    def catch(self, clause, caught, guards, conditions):
        parameter = next((x for x in clause.named_children if x.type == "catch_formal_parameter"), None)
        name = parameter.child_by_field_name("name") if parameter is not None else None
        if name is not None:
            kinds = next((x.named_children for x in parameter.named_children if x.type == "catch_type"), None)
            self.assign(self.declare_node(name, kinds[0] if kinds else None), caught, merge(conditions, guards), line_of(clause))
        own = (self.condition(caught),)
        leaves, more = self.visit(clause.child_by_field_name("body"), merge(conditions, own))
        return leaves, merge(own, more) if leaves else more

    # ---------- calls ----------
    def on_call(self, node, conditions):
        self.call(node, conditions)
        return False, ()

    def on_lambda(self, node, conditions):
        self.lambda_body(node, conditions)
        return False, ()

    def lambda_body(self, node, conditions, given=None, runs=None):
        """given: sources of its parameters, runs: the source that says who runs it; both are known when the lambda is an argument of a call."""
        outer, self.scope = self.scope, dict(self.scope)
        for name, kind in lambda_params(node):
            variable = self.declare_node(name, kind)
            if given is not None:
                self.assign(variable, given, conditions, line_of(node))
        body = node.child_by_field_name("body")
        self.lambda_depth += 1
        if body is not None:
            self.visit(body, merge(conditions, (self.condition(frozenset([runs])),)) if runs else conditions)
            self.lambda_results[node.id] = ("lambda", UNKNOWN if body.type == "block" else self.describe(body))
        self.lambda_depth -= 1
        self.scope = outer

    def call(self, node, conditions):
        i, receiver, args = self.tree.call_index.get(node.id), self.receiver_of(node), arguments(node)
        if receiver is not None:
            self.visit(receiver, conditions)
        values = [self.sources(x) for x in args]
        receiver_sources = self.sources(receiver) if receiver is not None else NOTHING
        for k, arg in enumerate(args):
            if arg.type == "lambda_expression":
                given = receiver_sources.union(*[v for j, v in enumerate(values) if j != k])
                self.lambda_body(arg, conditions, given, ("runs", i, k) if i is not None else None)
            else:
                self.visit(arg, conditions)
        if node.id in self.tree.class_index:
            self.capture(node)
        if i is None:                                           # a log statement
            self.statement(node, self.sources(node), conditions)
            return
        name = node.child_by_field_name("name")
        is_plain = node.type in ("method_invocation", "method_reference")
        self.calls[i] = Call(
            text_of(name) if node.type == "method_invocation" else METHOD_REFERENCE if is_plain else CONSTRUCTOR, self.describe_receiver(node, receiver),
            receiver_sources, tuple(values), conditions, self.holder(receiver) if is_plain else None, tuple(self.holder(x) for x in args),
            tuple(self.describe(x) for x in args), is_statement(node), line_of(name or node))

    @staticmethod
    def receiver_of(node):
        if node.type == "method_reference" and node.named_children:
            return node.named_children[0]
        if node.type in ("object_creation_expression", "explicit_constructor_invocation") and node.named_children and node.children[1].type == ".":
            return node.named_children[0]                       # outer.new Inner(), outer.super()
        return node.child_by_field_name("object")

    def describe_receiver(self, node, receiver):
        if node.type == "object_creation_expression":
            if node.id in self.tree.class_index:
                return ("class", self.tree.class_index[node.id])
            name = base_type(node.child_by_field_name("type"))
            return ("inner", name, self.describe(receiver)) if receiver is not None else ("type", name, ())
        if node.type == "explicit_constructor_invocation":
            return SUPER if node.child_by_field_name("constructor").type == "super" else THIS
        if node.type == "enum_constant":
            return ("type", self.tree.types[self.tree.class_around(node.parent)].name.split("$")[-1], ())
        return self.describe(receiver)


def is_statement(node):
    parent = node.parent
    return parent is not None and (parent.type == "expression_statement" or parent.type == "lambda_expression" and parent.child_by_field_name("body") == node)


DESCRIBE = {
    "string_literal": MethodReader.describe_string, "binary_expression": MethodReader.describe_binary, "super": lambda self, node: SUPER,
    "identifier": MethodReader.variable_or_field, "field_access": MethodReader.describe_field, "method_invocation": MethodReader.describe_call,
    "method_reference": MethodReader.describe_call, "object_creation_expression": MethodReader.describe_creation,
    "parenthesized_expression": MethodReader.describe_parentheses, "cast_expression": lambda self, node: written_type(node.child_by_field_name("type")),
    "array_access": lambda self, node: ("element", self.describe(node.child_by_field_name("array"))), "class_literal": MethodReader.describe_class_literal,
    "array_creation_expression": MethodReader.describe_new_array, "ternary_expression": MethodReader.describe_ternary,
    "assignment_expression": lambda self, node: self.describe(node.child_by_field_name("left")), "unary_expression": MethodReader.describe_unary,
    "update_expression": lambda self, node: self.describe(node.named_children[0]), "lambda_expression": MethodReader.describe_lambda,
}
STATEMENTS = {
    **dict.fromkeys(BLOCKS, MethodReader.on_block), **dict.fromkeys(LOOPS, MethodReader.on_loop), **dict.fromkeys(CALLS, MethodReader.on_call),
    **dict.fromkeys(JUMPS, MethodReader.on_jump), "return_statement": MethodReader.on_return, "throw_statement": MethodReader.on_throw,
    "local_variable_declaration": MethodReader.on_declaration, "assignment_expression": MethodReader.on_assignment,
    "update_expression": MethodReader.on_update, "if_statement": MethodReader.on_if, "try_statement": MethodReader.on_try,
    "try_with_resources_statement": MethodReader.on_try, "lambda_expression": MethodReader.on_lambda,
}
