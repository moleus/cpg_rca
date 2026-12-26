"""What every value inside one method is made of and which conditions decide that code runs. Knows nothing about the other files.

Shapes and sources are tuples, see expressions.py. A holder is the ("local", name), ("field", owner, name) or ("call", i) that holds an object, or THIS.
"""

from typing import NamedTuple

from .expressions import CALLS, NO_VALUE, NOTHING, THIS, Expressions, can_change_something, lambda_params, operands_that_can_throw, operator, outer_object
from .syntax import (COMPONENTS, CONSTRUCTOR, FIELD_NODES, TYPE_KINDS, TypeRef, arguments, array_suffix, base_type, components, end_line, inner, line_of,
                     parameters, text_of, without_comments)

METHOD_REFERENCE = "<ref>"


class Assignment(NamedTuple):
    """A value and the conditions under which it is assigned, returned or thrown."""
    sources: tuple
    conditions: tuple       # indexes in MethodValues.conditions
    line: int


class FieldWrite(NamedTuple):
    owner: tuple            # shape of the object
    name: str
    sources: tuple
    conditions: tuple
    line: int


class Store(NamedTuple):
    """array[i] = value"""
    holder: tuple
    sources: tuple
    conditions: tuple
    line: int


class Call(NamedTuple):
    name: str               # METHOD_REFERENCE for a::b
    receiver: tuple         # shape of the object
    receiver_sources: tuple
    args: tuple             # sources of every argument
    conditions: tuple
    receiver_holder: tuple  # or None
    arg_holders: tuple
    arg_shapes: tuple
    is_statement: bool      # nobody uses the result
    line: int
    type_witness: tuple = ()        # TypeRefs of <A, B>name(...)

    @property
    def sources(self):
        """What the receiver and all arguments are made of."""
        return self.receiver_sources + sum(self.args, ())


class Statement(NamedTuple):
    start: int
    end: int
    sources: tuple
    conditions: tuple


class MethodValues(NamedTuple):
    params: tuple           # names of the variables
    locals: dict            # variable -> TypeRef
    assignments: dict       # variable -> [Assignment]
    writes: tuple           # FieldWrite
    calls: dict             # index in MethodDecl.calls -> Call
    returns: tuple          # Assignment
    throws: tuple           # Assignment
    conditions: tuple       # sources of every condition
    statements: tuple
    stores: tuple
    captured: dict          # index of a class declared in the method -> {name: variable} that its code sees
    aliases: dict           # variable -> holders of the objects that it can be
    kept: tuple             # (owner, field, holders of the objects that are written into it)
    returned: tuple         # holders of the objects that the method can return
    value_shapes: dict      # variable without a written type -> shape of its value
    functions: tuple        # names of the parameters of every lambda
    class_uses: tuple       # (shape of X, conditions) of every X.field: the class X may be loaded here
    selectors: tuple        # shapes of the values that a switch selects by
    loops: tuple            # (first line, last line)
    can_throw: tuple        # Assignment: operands of every operator that can throw
    swallowed_calls: frozenset      # a catch of everything takes the exceptions of these calls
    swallowed_throws: frozenset     # and of these throws


NO_NAMES = {}               # shared by the methods that have nothing to say
EMPTY_VALUES = MethodValues((), NO_NAMES, NO_NAMES, (), NO_NAMES, (), (), (), (), (), NO_NAMES, NO_NAMES, (), (), NO_NAMES, (), (), (), (), (),
                            NOTHING, NOTHING)

SIMPLE_STATEMENTS = {"expression_statement", "local_variable_declaration", "return_statement", "throw_statement", "assert_statement",
                     "explicit_constructor_invocation", "yield_statement", "field_declaration"}
BLOCKS = ("block", "switch_block_statement_group", "constructor_body", "switch_block", "program")
LOOPS = ("while_statement", "do_statement", "for_statement", "enhanced_for_statement")
# Inside these a switch is a statement, elsewhere it has a value.
STATEMENT_LISTS = {"block", "switch_block_statement_group", "constructor_body", "labeled_statement", "if_statement", *LOOPS}
ALL_EXCEPTIONS = ("Throwable", "Exception", "RuntimeException")


def read_values(tree):
    """MethodValues of every method of the SyntaxTree, in the same order."""
    return [MethodReader(tree, node, bodies).values() for node, bodies in tree.bodies]


def merge(a, b):
    return a + tuple(x for x in b if x not in a) if b else a


def label_of(node):
    return next((text_of(c) for c in node.named_children if c.type == "identifier"), None)


def catches_everything(clause):
    """A catch clause that takes every exception of the program and throws nothing itself."""
    if clause.type != "catch_clause":
        return False
    front = [clause.child_by_field_name("body")]
    while front:
        x = front.pop()
        if x.type == "throw_statement":
            return False
        front += x.named_children
    return any(base_type(kind).split(".")[-1] in ALL_EXCEPTIONS for kind in caught_types(clause))


def caught_types(clause):
    parameter = next((x for x in clause.named_children if x.type == "catch_formal_parameter"), None)
    return [kind for c in parameter.named_children if c.type == "catch_type" for kind in without_comments(c)] if parameter is not None else []


def is_statement(node):
    parent = node.parent
    return parent is not None and (parent.type == "expression_statement" or parent.type == "lambda_expression" and parent.child_by_field_name("body") == node)


class Jump(NamedTuple):
    """return, throw, break, continue or yield"""
    kind: str
    label: str
    conditions: tuple


class MethodReader(Expressions):
    def __init__(self, tree, node, bodies):
        super().__init__(tree)
        self.assignments, self.writes, self.calls, self.returns, self.throws = {}, [], {}, [], []
        self.conditions, self.statements, self.stores, self.captured = [], [], [], {}
        self.aliases, self.kept, self.returned, self.shapes_of_locals = {}, [], set(), {}
        self.class_uses, self.selectors, self.loops, self.can_throw = [], [], [], []
        self.swallowed_calls, self.swallowed_throws = set(), set()
        self.lambda_depth = 0
        self.lambdas = []           # lambdas that are read now: (sources of the returned values, conditions around the lambda)
        self.tested = NOTHING, set()        # value that the patterns read now test: sources, holders
        self.arms = []              # values of the arms of the switches that are read now: (sources, conditions, shape)
        self.labels = []            # sources of the labels and guards of these switches
        self.jumps = []             # jumps that have not reached their target yet
        self.switch_values = {}     # node id of a switch -> sources of its value
        self.params = ()
        self._read(node, bodies)

    def _read(self, node, bodies):
        kind = node.type
        if kind == "formal_parameters":                     # the implied constructor of a record
            self.params = tuple(self.declare(*p) for p in parameters(node.parent))
            self.assign_components(node)
        elif kind in ("formal_parameter", "spread_parameter"):      # the implied accessor of a component
            record = node.parent.parent
            name = parameters(record)[[x.id for x in components(record)].index(node.id)][0]
            self.returns.append(Assignment({("field", THIS, name)}, (), line_of(node)))
        elif kind in FIELD_NODES:
            self.field_values(node)
        elif kind == "enum_constant":
            self.call(node, ())
            self.writes.append(FieldWrite(THIS, text_of(node.child_by_field_name("name")), {("call", self.tree.call_index[node.id])}, (), line_of(node)))
        else:
            is_compact = kind == "compact_constructor_declaration"
            if is_compact or kind in ("method_declaration", "constructor_declaration"):
                self.params = tuple(self.declare(*p) for p in parameters(node.parent.parent if is_compact else node))
            self.sequence(bodies, ())
            if is_compact:                                  # after its body the parameters become the fields
                self.assign_components(node)

    def assign_components(self, node):
        self.writes += [FieldWrite(THIS, name, {("local", name)}, (), line_of(node)) for name in self.params]

    def field_values(self, node):
        for d in node.children_by_field_name("declarator"):
            name, value = text_of(d.child_by_field_name("name")), d.child_by_field_name("value")
            if value is not None:
                self.visit(value, ())
                sources = self.sources(value)
                self.writes.append(FieldWrite(THIS, name, sources, (), line_of(d)))
                self.kept.append((THIS, name, self.possible_holders(value)))
                self.statement(node, sources, ())

    # ---------- the result ----------
    def values(self):
        seal = self._sealed
        return MethodValues(
            self.params, self.locals or NO_NAMES, {name: seal(found) for name, found in self.assignments.items()} or NO_NAMES, seal(self.writes),
            {i: self._sealed_call(c) for i, c in self.calls.items()} or NO_NAMES,
            seal(self.returns), seal(self.throws), tuple(map(self._ordered, self.conditions)), seal(self.statements), seal(self.stores),
            self.captured or NO_NAMES, {name: tuple(sorted(found)) for name, found in self.aliases.items() if found} or NO_NAMES,
            tuple((owner, name, tuple(sorted(holders))) for owner, name, holders in self.kept if holders), tuple(sorted(self.returned)),
            self.shapes_of_locals or NO_NAMES, tuple(self.functions), tuple(self.class_uses), tuple(self.selectors), tuple(self.loops), seal(self.can_throw),
            frozenset(self.swallowed_calls) or NOTHING, frozenset(self.swallowed_throws) or NOTHING)

    def _sealed(self, records):
        return tuple([x._replace(sources=self._ordered(x.sources)) for x in records])

    def _sealed_call(self, call):
        return call._replace(receiver_sources=self._ordered(call.receiver_sources), args=tuple([self._ordered(x) for x in call.args]))

    def _ordered(self, sources):
        """Sorted, with the value of a switch in the place of its mark; equal ones are one object."""
        if any(s[0] == "switch" for s in sources):
            marks = {s for s in sources if s[0] == "switch"}
            sources = (sources - marks).union(*[self._ordered(self.switch_values.get(s[1], NOTHING)) for s in marks])
        found = tuple(sorted(sources))
        return self.tree.shared.setdefault(found, found)

    # ---------- records ----------
    def assign(self, variable, sources, conditions, line):
        self.assignments.setdefault(variable, []).append(Assignment(sources, conditions, line))

    def add_alias(self, variable, value):
        self.aliases.setdefault(variable, set()).update(self.possible_holders(value))

    def statement(self, node, sources, conditions):
        self.statements.append(Statement(line_of(node), end_line(node), sources, conditions))

    def condition(self, sources):
        self.conditions.append(sources)
        return len(self.conditions) - 1

    def extend_condition(self, k, *sources):
        self.conditions[k] = self.conditions[k].union(*sources)

    def assign_to(self, left, sources, conditions, line, value=None):
        """value: node of the value when it replaces the old one."""
        whole = left.parent if left.type == "identifier" and left.parent.type == "assignment_expression" else None
        is_element = left.type == "array_access"
        if left.type == "field_access":
            owner = left.child_by_field_name("object")
            sources = sources | self.sources(owner)
            if owner.type not in ("this", "super"):         # o.f = x fails when o is null
                self.can_throw.append(Assignment(self.sources(owner), conditions, line))
        while left.type in ("array_access", "parenthesized_expression"):
            if left.type == "array_access":
                sources = sources | self.sources(left.child_by_field_name("index"))
                left = left.child_by_field_name("array")
            else:
                left = inner(left)
        holder = self.holder(left)
        if holder is None:
            return
        if is_element:
            self.stores.append(Store(holder, sources, conditions, line))
        if holder[0] == "local":
            variable = holder[1] if whole is None else self.new_version(whole, holder[1])
            self.assign(variable, sources, conditions, line)
            if value is not None:
                self.add_alias(variable, value)
        elif holder[0] == "field":
            self.writes.append(FieldWrite(holder[1], holder[2], sources, conditions, line))
            if value is not None and not is_element:
                self.kept.append((holder[1], holder[2], self.possible_holders(value)))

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
            sources, is_var = self.sources(value), text_of(kind) == "var"
            if is_var and value.type == "object_creation_expression" and value.id not in self.tree.class_index and outer_object(value) is None:
                kind, is_var = value.child_by_field_name("type"), False
            variable = self.declare_node(name, kind, array_suffix(d))
            if is_var:
                self.shapes_of_locals[variable] = self.shape(value)
            self.assign(variable, sources, conditions, line_of(node))
            self.add_alias(variable, value)
            if self.tree.class_name(value):
                self.locals[variable] = TypeRef(self.locals[variable].name, (TypeRef(self.tree.class_name(value)),))
        return False, ()

    def on_assignment(self, node, conditions):
        left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
        is_plain = operator(node) == "="
        self.visit(right, conditions)
        sources = self.sources(right) | self.returned_by.get(right.id, NOTHING)
        if not is_plain:
            sources = sources | self.sources(left) | self.appended_text(node)
        self.visit(left, conditions)
        self.assign_to(left, sources, conditions, line_of(node), right if is_plain else None)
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

    def on_choice(self, node, conditions):
        """c ? a : b, a && b, a || b: the first operand decides whether the others run."""
        if node.type == "binary_expression" and operator(node) not in ("&&", "||"):
            return self.on_operator(node, conditions)
        first = node.child_by_field_name("condition") or node.child_by_field_name("left")
        others = [x for x in map(node.child_by_field_name, ("consequence", "alternative", "right")) if x is not None]
        self.visit(first, conditions)
        if any(map(can_change_something, others)):
            conditions = merge(conditions, (self.condition(self.sources(first)),))
        self.visit_all(others, conditions)
        return False, ()

    def on_operator(self, node, conditions):
        operands = operands_that_can_throw(node)
        if operands:
            self.can_throw.append(Assignment(NOTHING.union(*map(self.sources, operands)), conditions, line_of(node)))
        return self.visit_all(node.named_children, conditions)

    def on_field(self, node, conditions):
        self.class_uses.append((self.shape(node.child_by_field_name("object")), conditions))
        return self.visit_all(node.named_children, conditions)

    def on_assert(self, node, conditions):
        """A throw that happens when the condition is false."""
        self.visit_all(node.named_children, conditions)
        sources = self.sources(node)
        own = (self.condition(sources),)
        self.throws.append(Assignment(sources, merge(conditions, own), line_of(node)))
        return False, own

    # ---------- loops and switches ----------
    def on_loop(self, node, conditions):
        self.loops.append((line_of(node), end_line(node)))
        outer, first_jump, k = dict(self.scope), len(self.jumps), None
        self.visit_all(node.children_by_field_name("init"), conditions)
        head = node.child_by_field_name("condition") or node.child_by_field_name("value")
        if head is not None:
            k = self.head(node, head, conditions)
        elif node.type == "for_statement":                  # for (;;): only the jumps decide
            k = self.condition(NOTHING)
        around = merge(conditions, (k,)) if k is not None else conditions
        self.visit_all(node.children_by_field_name("update"), around)
        body = node.child_by_field_name("body")
        leaves, more = self.visit(body, around) if body is not None else (False, ())
        self.end_loop(node, k, around, first_jump)
        self.scope = outer
        return leaves, merge(around[len(conditions):], more) if leaves else ()

    def head(self, node, head, conditions):
        """What decides whether the body runs. Returns the index of the condition."""
        is_for_each = node.type == "enhanced_for_statement"
        self.visit(head, conditions)
        sources = self.sources(head) | ({("elements", self.shape(head))} if is_for_each else NOTHING)
        k = self.condition(sources)
        self.statement(head, sources, conditions)
        if is_for_each:
            variable = self.declare_node(node.child_by_field_name("name"), node.child_by_field_name("type"))
            self.assign(variable, sources, conditions, line_of(node))
            self.add_alias(variable, head)                  # a change of the element is a change of the collection
        return k

    def end_loop(self, node, k, around, first_jump):
        """A jump out of a loop decides whether the next pass runs, so it controls the whole body, also the part above the jump."""
        own = label_of(node.parent) if node.parent.type == "labeled_statement" else None
        jumps = self.jumps[first_jump:]
        for jump in jumps:
            if jump.kind != "continue_statement" or jump.label not in (None, own):
                self.extend_condition(k, *[self.conditions[x] for x in jump.conditions if x not in around])
        self.jumps[first_jump:] = [x for x in jumps if x.label is not None or x.kind not in ("break_statement", "continue_statement")]

    def on_switch(self, node, conditions):
        head = node.child_by_field_name("condition")
        self.selectors.append(self.shape(head))
        self.tested = self.sources(head), self.possible_holders(head)
        outer, first_jump, first_label, first_arm = dict(self.scope), len(self.jumps), len(self.labels), len(self.arms)
        k = self.head(node, head, conditions)
        around = merge(conditions, (k,))
        leaves, more = self.visit(node.child_by_field_name("body"), around)
        self.extend_condition(k, *self.labels[first_label:])            # what selects the arm
        del self.labels[first_label:]
        if node.parent.type not in STATEMENT_LISTS:
            self.end_switch(node, k, around, first_arm)
        self.jumps[first_jump:] = [x for x in self.jumps[first_jump:] if (x.kind, x.label) != ("break_statement", None)]
        self.scope = outer
        return leaves, merge(around[len(conditions):], more) if leaves else ()

    def end_switch(self, node, k, around, first_arm):
        """The value is one of the values of the arms; what selects the arm is a part of it."""
        arms = self.arms[first_arm:]
        del self.arms[first_arm:]
        selected = [self.conditions[x] for _, conditions, _ in arms for x in conditions if x not in around]
        self.switch_values[node.id] = self.conditions[k].union(*[sources for sources, _, _ in arms], *selected)
        self.value_shapes[node.id] = self.one_of([shape for _, _, shape in arms] or [("unknown",)])

    def add_arm(self, value, conditions):
        self.arms.append((self.sources(value), conditions, self.shape(value)))

    def on_switch_rule(self, node, conditions):
        out = self.visit_all(node.named_children, conditions)
        body = node.named_children[-1]
        if body.type == "expression_statement":             # case x -> value;
            self.add_arm(inner(body), conditions)
        return out

    def on_switch_label(self, node, conditions):
        self.visit_all(node.named_children, conditions)
        self.labels += [self.sources(c) for c in node.named_children if c.type != "pattern"]
        return False, ()

    # ---------- patterns ----------
    def on_instanceof(self, node, conditions):
        tested, name = node.child_by_field_name("left"), node.child_by_field_name("name")
        self.visit(tested, conditions)
        self.tested = self.sources(tested), self.possible_holders(tested)
        if name is not None:
            self.bind(name, node.child_by_field_name("right"), conditions)
        self.visit_all([c for c in node.named_children if c.type == "record_pattern"], conditions)
        return False, ()

    def bind(self, name, kind, conditions):
        """A variable that a pattern declares. It holds the tested value or a part of it."""
        variable, (sources, holders) = self.declare_node(name, kind), self.tested
        self.assign(variable, sources, conditions, line_of(name))
        self.aliases.setdefault(variable, set()).update(holders)
        return variable

    def on_pattern(self, node, conditions):
        """case T x, and T x or var x inside a record pattern."""
        parts = [c for c in without_comments(node) if c.type != "modifiers"]
        if len(parts) == 2 and parts[1].type == "identifier":
            is_var = text_of(parts[0]) == "var"
            variable = self.bind(parts[1], None if is_var else parts[0], conditions)
            if is_var:                                      # the record declares the type of the component
                k = [c.id for c in node.parent.named_children if c.type == "record_pattern_component"].index(node.id)
                self.shapes_of_locals[variable] = ("component", k, ("type", base_type(node.parent.parent.named_children[0]), ()))
        return self.visit_all(node.named_children, conditions)

    def on_record_pattern(self, node, conditions):
        i, (sources, holders) = self.tree.call_index[node.id], self.tested
        self.calls[i] = Call(COMPONENTS, ("type", base_type(inner(node)), ()), sources, (), conditions, None, (), (), False, line_of(node))
        self.tested = sources | {("call", i)}, holders      # a variable inside holds what an accessor returns
        out = self.visit_all(node.named_children, conditions)
        self.tested = sources, holders
        return out

    # ---------- jumps ----------
    def on_return(self, node, conditions):
        self.visit_all(node.named_children, conditions)     # first: it gives the value of a lambda and declares the variables of patterns
        sources = self.sources(node)
        if self.lambdas:
            returned, around = self.lambdas[-1]
            returned |= sources.union(*[self.conditions[k] for k in conditions if k not in around])
        if not self.lambda_depth:
            self.returned.update(*map(self.possible_holders, node.named_children))
            is_this = bool(node.named_children) and node.named_children[0].type == "this"
            self.returns.append(Assignment({THIS} if is_this else sources, conditions, line_of(node)))
        return self.jump(node, conditions)

    def on_throw(self, node, conditions):
        self.visit_all(node.named_children, conditions)
        self.throws.append(Assignment(self.sources(node), conditions, line_of(node)))
        return self.jump(node, conditions)

    def on_yield(self, node, conditions):
        self.visit(inner(node), conditions)
        self.add_arm(inner(node), conditions)
        return self.jump(node, conditions)

    def jump(self, node, conditions):
        has_label = node.type in ("break_statement", "continue_statement")
        self.jumps.append(Jump(node.type, label_of(node) if has_label else None, conditions))
        return True, ()

    def on_label(self, node, conditions):
        out = self.visit(node.named_children[-1], conditions)
        self.jumps = [x for x in self.jumps if x.label != label_of(node)]
        return out

    # ---------- exceptions ----------
    def on_try(self, node, conditions):
        calls_before, throws_before, operators_before, outer = set(self.calls), len(self.throws), len(self.can_throw), dict(self.scope)
        resources = node.child_by_field_name("resources")
        for x in resources.named_children if resources is not None else ():
            if x.type == "resource":
                self.open_resource(x, conditions)
        leaves, more = self.visit(node.child_by_field_name("body"), conditions)
        self.scope = outer
        calls, thrown = set(self.calls) - calls_before, self.throws[throws_before:]
        if any(map(catches_everything, node.named_children)):
            self.swallowed_calls |= calls
            self.swallowed_throws.update(range(throws_before, len(self.throws)))
        caught = frozenset([("thrown", tuple(sorted(calls)))]).union(*[t.sources for t in thrown + self.can_throw[operators_before:]])
        around = conditions
        for t in thrown:                                    # the clause runs when the throw does
            around = merge(around, t.conditions)
        for clause in node.named_children:
            leaves_here, more_here = False, ()
            if clause.type == "catch_clause":
                leaves_here, more_here = self.catch(clause, caught, around)
                self.scope = dict(outer)
            elif clause.type == "finally_clause":
                leaves_here, more_here = self.visit(clause.named_children[-1], conditions)
            leaves, more = leaves or leaves_here, merge(more, more_here)
        return leaves, more

    def open_resource(self, node, conditions):
        """try (...) calls close() on the resource when the block is left."""
        value = node.child_by_field_name("value")
        self.visit(value if value is not None else inner(node), conditions)
        if value is None:
            shape, holder = self.shape(inner(node)), self.holder(inner(node))
        else:
            sources = self.sources(value)
            shape = holder = ("local", self.declare_node(node.child_by_field_name("name"), node.child_by_field_name("type")))
            self.assign(holder[1], sources, conditions, line_of(node))
            self.add_alias(holder[1], value)
            self.statement(node, sources, conditions)
        held = frozenset([holder]) if holder else NOTHING
        self.calls[self.tree.call_index[node.id]] = Call("close", shape, held, (), conditions, holder, (), (), True, line_of(node))

    def catch(self, clause, caught, conditions):
        parameter = next((x for x in clause.named_children if x.type == "catch_formal_parameter"), None)
        name = parameter.child_by_field_name("name") if parameter is not None else None
        if name is not None:
            kinds = caught_types(clause)
            variable = self.declare_node(name, kinds[0] if len(kinds) == 1 else None)
            if len(kinds) > 1:                              # catch (A | B e): e has the common supertype
                self.shapes_of_locals[variable] = self.one_of([("type", base_type(x), ()) for x in kinds])
            self.assign(variable, caught, conditions, line_of(clause))
        own = (self.condition(caught),)
        leaves, more = self.visit(clause.child_by_field_name("body"), merge(conditions, own))
        return leaves, merge(own, more) if leaves else more

    # ---------- calls ----------
    def on_call(self, node, conditions):
        self.call(node, conditions)
        return False, ()

    def call(self, node, conditions):
        i, receiver, args = self.tree.call_index.get(node.id), self.receiver_of(node), arguments(node)
        if node.type == "method_invocation" and text_of(node.child_by_field_name("name")) == "forName":     # it initializes the class (JLS 12.4.1)
            named = self.tree.constant_text(args[0]) if args else None
            if named:
                self.class_uses.append((("type", named.replace("$", "."), ()), conditions))
        if receiver is not None:
            self.visit(receiver, conditions)
        for arg in args:
            if arg.type == "lambda_expression":
                self.number(arg)
        first = [self.sources(x) for x in args]
        receiver_sources = self.sources(receiver) if receiver is not None else NOTHING
        values = []
        for j, arg in enumerate(args):
            if arg.type == "lambda_expression":
                self.lambda_argument(node, i, j, arg, receiver, receiver_sources.union(*first[:j], *first[j + 1:]), conditions)
            else:
                self.visit(arg, conditions)                     # declares the variables of patterns: before that `b` would be a field
            values.append((first[j] if arg.type == "lambda_expression" else self.sources(arg)) | self.returned_by.get(arg.id, NOTHING))
        self.give_to_references(args, values, receiver_sources)
        if node.id in self.tree.class_index:
            self.capture(node)
        if i is None:                                           # a log statement
            self.statement(node, self.sources(node), conditions)
            return
        name = node.child_by_field_name("name")
        is_plain = node.type in ("method_invocation", "method_reference")
        self.calls[i] = Call(
            text_of(name) if node.type == "method_invocation" else METHOD_REFERENCE if is_plain else CONSTRUCTOR, self.receiver_shape(node, receiver),
            receiver_sources, tuple(values), conditions, self.holder(receiver) if is_plain else None,
            tuple(THIS if x.type == "this" else self.holder(x) for x in args), tuple(map(self.shape, args)), is_statement(node), line_of(name or node),
            self.type_witness(node))

    def give_to_references(self, args, values, receiver_sources):
        """list.forEach(this::add): the method gets what the receiver and the other arguments hold."""
        for j, arg in enumerate(args):
            k = self.tree.call_index.get(arg.id) if arg.type == "method_reference" else None
            given = receiver_sources.union(*values[:j], *values[j + 1:])
            if k is not None and given:
                self.calls[k] = self.calls[k]._replace(args=(given,))

    # ---------- lambdas ----------
    def number(self, node):
        self.function_of[node.id] = len(self.functions)
        self.functions.append(())

    def on_lambda(self, node, conditions):
        """A lambda that is no argument of a call."""
        outer, self.scope = self.scope, dict(self.scope)
        params = [self.declare_node(*p) for p in lambda_params(node)]
        self.number(node)
        self.lambda_body(node, params, conditions)
        self.scope = outer
        return False, ()

    def lambda_argument(self, call, i, j, node, receiver, given, conditions):
        """given: sources of the receiver and of the other arguments, a library passes them to the lambda."""
        outer, self.scope = self.scope, dict(self.scope)
        params = [self.declare_node(*p) for p in lambda_params(node)]
        for k, (variable, (_, kind)) in enumerate(zip(params, lambda_params(node))):
            if kind is None and i is not None:
                self.shapes_of_locals[variable] = ("lambda parameter", i, j, k)
            self.assign(variable, given, conditions, line_of(call))
            if receiver is not None:
                self.add_alias(variable, receiver)          # an element of the collection that the lambda walks over
        self.lambda_body(node, params, conditions, ("runs", i, j) if i is not None else None)
        self.scope = outer

    def lambda_body(self, node, params, conditions, runs=None):
        f, body = self.function_of[node.id], node.child_by_field_name("body")
        self.functions[f] = tuple(params)
        if body is None:
            return
        inside = (self.condition(frozenset([("inside", f)])),)
        if runs:
            inside = (self.condition(frozenset([runs])), *inside)
        self.lambda_depth += 1
        self.lambdas.append((set(), merge(conditions, inside)))
        first_jump = len(self.jumps)
        self.visit(body, merge(conditions, inside))
        del self.jumps[first_jump:]                             # a jump of the body does not leave the code around the lambda
        returned, _ = self.lambdas.pop()
        self.returned_by[node.id] = frozenset(returned) if body.type == "block" else self.sources(body)
        self.value_shapes[node.id] = ("lambda", ("unknown",) if body.type == "block" else self.shape(body))
        self.lambda_depth -= 1


STATEMENTS = {
    **dict.fromkeys(BLOCKS, MethodReader.on_block), **dict.fromkeys(LOOPS, MethodReader.on_loop), **dict.fromkeys(CALLS, MethodReader.on_call),
    "break_statement": MethodReader.jump, "continue_statement": MethodReader.jump, "yield_statement": MethodReader.on_yield,
    "return_statement": MethodReader.on_return, "throw_statement": MethodReader.on_throw, "assert_statement": MethodReader.on_assert,
    "local_variable_declaration": MethodReader.on_declaration, "assignment_expression": MethodReader.on_assignment,
    "update_expression": MethodReader.on_update, "if_statement": MethodReader.on_if, "labeled_statement": MethodReader.on_label,
    "switch_expression": MethodReader.on_switch, "switch_rule": MethodReader.on_switch_rule, "switch_label": MethodReader.on_switch_label,
    "try_statement": MethodReader.on_try, "try_with_resources_statement": MethodReader.on_try, "lambda_expression": MethodReader.on_lambda,
    "ternary_expression": MethodReader.on_choice, "binary_expression": MethodReader.on_choice, "array_access": MethodReader.on_operator,
    "cast_expression": MethodReader.on_operator, "field_access": MethodReader.on_field, "instanceof_expression": MethodReader.on_instanceof,
    "type_pattern": MethodReader.on_pattern, "record_pattern_component": MethodReader.on_pattern, "record_pattern": MethodReader.on_record_pattern,
}
