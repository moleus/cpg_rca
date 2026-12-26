"""What one expression is: which object it stands for and what its value is made of. Knows nothing about the other files.

A shape describes the object that an expression gives, as a tuple:
  ("local", name)            a local variable or a parameter; a second variable with the same name in the method is called name~2
  ("field", owner, name)     a field, owner is the shape of the object; THIS also for a bare name that is not a local variable
  ("call", i)                the result of call i of the method
  ("this",)                  ("super", X)  the parent; X is the name in X.super, else ""       ("null",)       ("unknown",)
  ("type", name, args)       an object of a type written in the code: new X<A>(), (X) y, a literal
  ("class", k)               an object of class k of the file, a class declared at this place
  ("inner", name, outer)     outer.new Name()
  ("element", array)         ("component", k, record)  component k of a record        ("arithmetic", a, b)
  ("lambda", value)          a function whose body has this value                     ("choice", shapes)  one of several expressions
  ("lambda parameter", i, j, k)     parameter k of the lambda that is argument j of call i

A source is one thing a value is made of. The first three shapes are sources, and also:
  ("this",)                  the object itself
  ("text", object)           its toString                ("elements", object)  its iterator
  ("thrown", calls)          an exception thrown by one of these calls
  ("function", f)            the value is lambda f of the method
  ("inside", f)              the code is in lambda f, it runs when somebody calls the lambda
  ("runs", i, j)             the code is a lambda passed as argument j to call i
  ("switch", node)           the value of a switch; only while the method is read
"""

import re

from .syntax import COMMENTS, TYPE_KINDS, TypeRef, base_type, inner, text_of, type_args, without_comments

THIS, SUPER, NULL, UNKNOWN = ("this",), ("super", ""), ("null",), ("unknown",)
STRING, BOOLEAN, INT = ("type", "String", ()), ("type", "boolean", ()), ("type", "int", ())
NOTHING = frozenset()

CALLS = ("method_invocation", "object_creation_expression", "explicit_constructor_invocation", "method_reference")
NO_VALUE = {"class_body", *COMMENTS, "type_identifier", "generic_type", "modifiers", "annotation", "marker_annotation", "class_literal", "this", "super",
            *TYPE_KINDS}
LITERALS = {"string_literal": STRING, "true": BOOLEAN, "false": BOOLEAN, "character_literal": ("type", "char", ()), "null_literal": NULL,
            "instanceof_expression": BOOLEAN}
COMPARISONS = {"==", "!=", "<", ">", "<=", ">=", "&&", "||"}
SHIFTS = ("<<", ">>", ">>>")
PLAIN_TEXT = (UNKNOWN, NULL, STRING, INT, BOOLEAN, ("type", "char", ()))
CAN_CHANGE_SOMETHING = {"method_invocation", "object_creation_expression", "assignment_expression", "update_expression"}
PRIMITIVE_TYPES = ("integral_type", "floating_point_type", "boolean_type")


def declared_names(node):
    """Names of the variables that this node declares."""
    kind = node.type
    if kind in ("variable_declarator", "instanceof_expression", "enhanced_for_statement", "catch_formal_parameter", "resource"):
        name = node.child_by_field_name("name")
        return [text_of(name)] if name is not None else []
    if kind in ("type_pattern", "record_pattern_component") and node.named_children and node.named_children[-1].type == "identifier":
        return [text_of(node.named_children[-1])]
    return []


def reads_own_variable(source):
    """Is a variable of the lambda, renamed to ~name, a part of this source?"""
    if source[:1] == ("local",):
        return source[1].startswith("~")
    return any(isinstance(x, tuple) and reads_own_variable(x) for x in source)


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


def operator(node):
    return node.child_by_field_name("operator").type


def outer_object(node):
    """outer of outer.new Inner() and of outer.super(), None for others."""
    return node.named_children[0] if node.named_children and node.children[1].type == "." else None


def can_change_something(node):
    return node.type in CAN_CHANGE_SOMETHING or any(map(can_change_something, node.named_children))


def operands_that_can_throw(node):
    """They decide whether an operator ends with an exception: a divisor, an array and its index, the value of a cast."""
    kind = node.type
    if kind == "binary_expression" and operator(node) in ("/", "%"):
        divisor = node.child_by_field_name("right")
        return [] if divisor.type.endswith("literal") else [divisor]
    if kind == "array_access":
        return [node.child_by_field_name("array"), node.child_by_field_name("index")]
    if kind == "cast_expression" and not node.child_by_field_name("type").type.endswith(PRIMITIVE_TYPES):
        return [node.child_by_field_name("value")]
    return []


def named_parent(node, receiver):
    """X of X.super.m() and of X.super::m, None for other calls."""
    if receiver is None:
        return None
    if node.type == "method_invocation" and any(c.type == "super" and c.id != receiver.id for c in node.children):
        return text_of(receiver)
    if node.type == "method_reference" and receiver.type == "scoped_type_identifier" and text_of(receiver.named_children[-1]) == "super":
        return text_of(receiver.named_children[0])
    return None


class Expressions:
    """Names of one method and the expressions made of them."""

    def __init__(self, tree):
        self.tree = tree
        self.locals = {}            # variable -> TypeRef
        self.scope = {}             # name in this place -> its variable
        self.block = None           # the block that is read now
        self.block_of = {}          # variable -> block of its declaration
        self.functions = []         # parameters of every lambda
        self.function_of = {}       # node id of a lambda -> its number
        self.returned_by = {}       # node id of a lambda -> sources of what its body returns
        self.value_shapes = {}      # node id of a lambda or a switch -> shape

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

    def variable_or_field(self, node):
        if node.type == "field_access":
            return ("field", self.shape(node.child_by_field_name("object")), text_of(node.child_by_field_name("field")))
        name = text_of(node)
        return ("local", self.scope[name]) if name in self.scope else ("field", THIS, name)

    def holder(self, node):
        """The variable, field or call that holds the object, None when the expression names none."""
        while node is not None and node.type in ("parenthesized_expression", "cast_expression", "array_access"):
            node = node.child_by_field_name("value") or node.child_by_field_name("array") or inner(node)
        if node is None:
            return None
        if node.type in ("identifier", "field_access"):
            return self.variable_or_field(node)
        if node.type in ("method_invocation", "object_creation_expression", "method_reference") and node.id in self.tree.call_index:
            return ("call", self.tree.call_index[node.id])
        return None

    def possible_holders(self, node):
        """Variables, fields and calls whose object the value can be. An index does not matter: a[i] is an object of a."""
        if node.type == "ternary_expression":
            return self.possible_holders(node.child_by_field_name("consequence")) | self.possible_holders(node.child_by_field_name("alternative"))
        if node.type == "assignment_expression":
            return self.possible_holders(node.child_by_field_name("right"))
        holder = self.holder(node)
        return {holder} if holder else set()

    # ---------- shapes ----------
    def shape(self, node):
        if node is None or node.type == "this":
            return THIS
        kind = node.type
        if kind in SHAPES:
            return SHAPES[kind](self, node)
        if kind.endswith("integer_literal"):
            return ("type", "long", ()) if text_of(node)[-1] in "lL" else INT
        if kind.endswith("floating_point_literal"):
            return ("type", "float" if text_of(node)[-1] in "fF" else "double", ())
        return LITERALS.get(kind, UNKNOWN)

    @staticmethod
    def one_of(shapes):
        """Shape of a value that comes from one of several expressions; null and unknown ones say nothing."""
        known = tuple(dict.fromkeys(x for x in shapes if x not in (NULL, UNKNOWN)))
        return ("choice", known) if len(known) > 1 else known[0] if known else shapes[-1]

    def of_string(self, node):
        named = self.tree.class_name(node)
        return ("type", "String", (TypeRef(named),)) if named else STRING

    def of_field(self, node):
        owner, name = node.child_by_field_name("object"), text_of(node.child_by_field_name("field"))
        if name == "this":
            return ("type", text_of(owner), ())
        if owner.type in ("this", "super"):
            return ("field", self.shape(owner), name)
        text = text_of(node)
        if (name[:1].isupper() or name[:1] == "$") and re.fullmatch(r"[\w.$]+", text) and text.split(".")[0] not in self.scope:
            return ("type", text, ())
        return ("field", self.shape(owner), name)

    def of_call(self, node):
        return ("call", self.tree.call_index[node.id]) if node.id in self.tree.call_index else UNKNOWN

    def of_creation(self, node):
        if node.id in self.tree.class_index:
            return ("class", self.tree.class_index[node.id])
        kind, outer = node.child_by_field_name("type"), outer_object(node)
        return ("inner", base_type(kind), self.shape(outer)) if outer is not None else written_type(kind)

    def of_class_literal(self, node):
        return ("type", "Class", (TypeRef(base_type(node.named_children[0])),) if node.named_children else ())

    def of_new_array(self, node):
        dimensions = sum(c.text.count(b"[") if c.type == "dimensions" else c.type == "dimensions_expr" for c in node.children)
        return ("type", base_type(node.child_by_field_name("type")) + "[]" * max(1, dimensions), ())

    def of_ternary(self, node):
        return self.one_of([self.shape(node.child_by_field_name(x)) for x in ("consequence", "alternative")])

    def of_unary(self, node):
        return BOOLEAN if operator(node) == "!" else self.shape(node.child_by_field_name("operand"))

    def of_binary(self, node):
        if self.tree.class_name(node):
            return self.of_string(node)
        if operator(node) in COMPARISONS:
            return BOOLEAN
        a = self.shape(node.child_by_field_name("left"))
        if operator(node) in SHIFTS:
            return UNKNOWN if a == UNKNOWN else ("arithmetic", a, a)
        b = self.shape(node.child_by_field_name("right"))
        if STRING in (a, b):
            return STRING
        if UNKNOWN in (a, b):
            return UNKNOWN
        return a if a == b else ("arithmetic", a, b)

    # ---------- sources ----------
    def sources(self, node):
        kind = node.type
        if kind in NO_VALUE:
            return NOTHING
        if kind == "identifier":
            return frozenset([self.variable_or_field(node)])
        if kind in SOURCES:
            return SOURCES[kind](self, node)
        return NOTHING.union(*[self.sources(c) for c in node.named_children])

    def field_sources(self, node):
        return self.sources(node.child_by_field_name("object")) | {self.variable_or_field(node)}

    def call_sources(self, node):
        i = self.tree.call_index.get(node.id)
        own = frozenset([("call", i)]) if i is not None else NOTHING
        if i is not None and node.id not in self.tree.logger_calls:
            return own
        args = node.child_by_field_name("arguments")            # a log statement shows its arguments
        return own | self.text_sources(args) if args is not None else own

    def assignment_sources(self, node):
        right = self.sources(node.child_by_field_name("right"))
        return right if operator(node) == "=" else right | self.sources(node.child_by_field_name("left")) | self.appended_text(node)

    def binary_sources(self, node):
        return self.text_sources(node) if operator(node) == "+" else NOTHING.union(*[self.sources(c) for c in node.named_children])

    def lambda_sources(self, node):
        """Values of the outside that the body of a lambda uses; its own variables are renamed to ~name and lead nowhere."""
        outer, self.scope = self.scope, dict(self.scope)
        body = node.child_by_field_name("body")
        names, stack = [text_of(name) for name, _ in lambda_params(node)], [body]
        while stack:
            x = stack.pop()
            if x is not None and x.type != "class_body":
                names += declared_names(x)
                stack.extend(x.named_children)
        self.scope.update((name, "~" + name) for name in names)
        # What is read through them, such as a field of a pattern variable, is read by the body itself; its result carries it (returned_by).
        out = frozenset(x for x in self.sources(body) if not reads_own_variable(x))
        self.scope = outer
        if node.id in self.function_of:
            out |= self.returned_by.get(node.id, NOTHING) | {("function", self.function_of[node.id])}
        return out

    def text_sources(self, node):
        """Sources of the operands, and their toString when they are objects."""
        operands = node.named_children
        return NOTHING.union(*[self.sources(c) for c in operands], [("text", shape) for shape in map(self.shape, operands) if shape not in PLAIN_TEXT])

    def appended_text(self, node):
        """text += object calls toString of the object (JLS 15.26.2)."""
        shape = self.shape(node.child_by_field_name("right"))
        return NOTHING if operator(node) != "+=" or shape in PLAIN_TEXT else frozenset([("text", shape)])

    # ---------- parts of calls ----------
    @staticmethod
    def receiver_of(node):
        if node.type == "method_reference" and node.named_children:
            return node.named_children[0]
        if node.type in ("object_creation_expression", "explicit_constructor_invocation"):
            return outer_object(node)
        return node.child_by_field_name("object")

    def receiver_shape(self, node, receiver):
        if node.type == "object_creation_expression":
            if node.id in self.tree.class_index:
                return ("class", self.tree.class_index[node.id])
            name = base_type(node.child_by_field_name("type"))
            return ("inner", name, self.shape(receiver)) if receiver is not None else ("type", name, ())
        if node.type == "explicit_constructor_invocation":
            return SUPER if node.child_by_field_name("constructor").type == "super" else THIS
        if node.type == "enum_constant":
            return ("type", self.tree.enum_name(node), ())
        parent = named_parent(node, receiver)
        return ("super", parent) if parent else self.shape(receiver)

    @staticmethod
    def type_witness(node):
        """<Item>first(...) says what the type variables of the method are."""
        args = node.child_by_field_name("type_arguments") if node.type == "method_invocation" else None
        return tuple(TypeRef(base_type(x), type_args(x)) for x in without_comments(args)) if args is not None else ()


SHAPES = {
    "string_literal": Expressions.of_string, "binary_expression": Expressions.of_binary, "super": lambda self, node: SUPER,
    "identifier": Expressions.variable_or_field, "field_access": Expressions.of_field, "method_invocation": Expressions.of_call,
    "method_reference": Expressions.of_call, "object_creation_expression": Expressions.of_creation,
    "parenthesized_expression": lambda self, node: self.shape(inner(node)),
    "cast_expression": lambda self, node: written_type(node.child_by_field_name("type")),
    "array_access": lambda self, node: ("element", self.shape(node.child_by_field_name("array"))), "class_literal": Expressions.of_class_literal,
    "array_creation_expression": Expressions.of_new_array, "ternary_expression": Expressions.of_ternary,
    "assignment_expression": lambda self, node: self.shape(node.child_by_field_name("left")), "unary_expression": Expressions.of_unary,
    "update_expression": lambda self, node: self.shape(node.named_children[0]),
    "lambda_expression": lambda self, node: self.value_shapes.get(node.id, ("lambda", UNKNOWN)),
    "switch_expression": lambda self, node: self.value_shapes.get(node.id, UNKNOWN),
}
SOURCES = {
    **dict.fromkeys(CALLS, Expressions.call_sources), "field_access": Expressions.field_sources, "lambda_expression": Expressions.lambda_sources,
    "assignment_expression": Expressions.assignment_sources, "binary_expression": Expressions.binary_sources,
    "cast_expression": lambda self, node: self.sources(node.child_by_field_name("value")),
    "instanceof_expression": lambda self, node: self.sources(node.child_by_field_name("left")),
    "switch_expression": lambda self, node: frozenset([("switch", node.id)]),
}
