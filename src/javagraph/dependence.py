"""What every value depends on, over method borders. A node of the walk is a tuple, its first item is the kind. Dependences._of_<kind> finds its edges.

  VARIABLE place up        value of a local variable or parameter        FIELD place            content of a field
  CHANGE m k up            change k of method m                          PASSED m i up          the arguments of a call that changes one of them
  CALL m i up              result of call i                              CONDITION m k up       a condition that decides whether code runs
  RESULT m                 what the method returns                       EXCEPTION m            project exceptions that leave it
  FAILED m i up            call i ended with a project exception         FAILURE m              anything thrown inside the method
  CAUGHT m i up            anything thrown by call i, inside a try       BEFORE m k up          what stands before a line and can end with an exception
  RUN m                    why the method runs                           LOAD m conditions      m loads the class whose initializer runs
  SITE m i                 the call that enters a method                 ARGUMENT m i j n       arguments j to n - 1 of that call
  OBJECTS m i              receiver and arguments of a library call      ELEMENTS m i           receiver of a library call that walks over it
  FILLED m k               what the method puts into its parameter k     RUNNER m k             who runs the code passed as parameter k
  RUN_THERE m i            the code runs where call i is made            START m line whole     the observed line; not whole: only its conditions
  FAILED_LOAD m            a class that the method uses failed to load
  LOADS t                  the places that load a class                  LIBRARY name           results of the objects that a library got earlier
  GROUP_RESULT g           results of a group that a library runs        GROUP_EXCEPTION g      project exceptions from a group
  GROUP_RUN g              why a method of the group runs                GROUP_ARGUMENT g k     what it gets as parameter k
  BUNDLE_RESULT b          results of a bundle, see library.Groups       BUNDLE_EXCEPTION b     its project exceptions
  SITES b                  the calls of a bundle                         ARGUMENTS b k          argument k of its calls of the project
  LIBRARY_OBJECTS b        what its library calls get                    TARGET_RESULTS g       results of the methods that a call enters
  TARGET_FAILURES g        FAILURE of those that can fail                TARGET_LOADS g t       exceptions from loading their classes, but not t
  TARGETS_FILLED g k       FILLED of those that fill their parameter k   BUNDLE_FAILURES b      TARGET_FAILURES of the groups of a bundle
  CHANGES u up is_field    changes of an object, see changes.Uses        PASSED_ON u up         calls that get the object and change it
  CALLED_ON u              calls on the object                           CALLED_FIELD place     the same for the object in a field
  FUNCTION_SITES s         calls that run a set of functions, see flows  FUNCTION_ARGUMENTS s k argument k of these calls
  FUNCTION_ELEMENTS s      what a library walks over to feed the functions
  FAMILY_SITES f, FAMILY_ARGUMENTS f k, FAMILY_ELEMENTS f: the same for all sets that hold a lambda

Kinds without a method stand for a list that many nodes share. A walk that leaves out methods still goes through them, so what a method reads never stands in
such a list, only a node of the method.

`up` is False inside a method entered through its result: its parameters then do not lead to all callers, the call itself has the arguments.
"""

import math
from bisect import bisect_left
from collections import defaultdict
from functools import lru_cache

from .changes import MAY_CHANGE
from .expressions import SUPER, THIS
from .flows import Numbers
from .graph import Graph
from .java import CALLS_NOTHING
from .syntax import CONSTRUCTOR
from .types import INHERITED_CONTENT, FieldPlace, VariablePlace

VARIABLE, FIELD, CHANGE, PASSED, CALL, CONDITION = "variable", "field", "change", "passed", "call", "condition"
RESULT, EXCEPTION, FAILED, FAILURE, CAUGHT, BEFORE = "result", "exception", "failed", "failure", "caught", "before"
RUN, LOAD, SITE, ARGUMENT, OBJECTS, ELEMENTS, FILLED, RUNNER, RUN_THERE, START = (
    "run", "load", "site", "argument", "objects", "elements", "filled", "runner", "run_there", "start")
FAILED_LOAD = "failed_load"
GROUP_RESULT, GROUP_EXCEPTION, GROUP_RUN, GROUP_ARGUMENT, LIBRARY = "group_result", "group_exception", "group_run", "group_argument", "library"
LOADS, BUNDLE_RESULT, BUNDLE_EXCEPTION, BUNDLE_FAILURES = "loads", "bundle_result", "bundle_exception", "bundle_failures"
SITES, ARGUMENTS, LIBRARY_OBJECTS = "sites", "arguments", "library_objects"
TARGET_RESULTS, TARGET_FAILURES, TARGET_LOADS, TARGETS_FILLED = "target_results", "target_failures", "target_loads", "targets_filled"
CHANGES, PASSED_ON, CALLED_ON, CALLED_FIELD = "changes", "passed_on", "called_on", "called_field"
FUNCTION_SITES, FUNCTION_ARGUMENTS, FUNCTION_ELEMENTS = "function_sites", "function_arguments", "function_elements"
FAMILY_SITES, FAMILY_ARGUMENTS, FAMILY_ELEMENTS = "family_sites", "family_arguments", "family_elements"
WITHOUT_METHOD = {
    FIELD, LOADS, GROUP_RESULT, GROUP_EXCEPTION, GROUP_RUN, GROUP_ARGUMENT, LIBRARY, BUNDLE_RESULT, BUNDLE_EXCEPTION, BUNDLE_FAILURES, SITES, ARGUMENTS,
    LIBRARY_OBJECTS, TARGET_RESULTS, TARGET_FAILURES, TARGET_LOADS, TARGETS_FILLED, CHANGES, PASSED_ON, CALLED_ON, CALLED_FIELD, FUNCTION_SITES,
    FUNCTION_ARGUMENTS, FUNCTION_ELEMENTS, FAMILY_SITES, FAMILY_ARGUMENTS, FAMILY_ELEMENTS}

# Cost of one step back. The larger the cost, the weaker the connection.
TO_CALL = TO_CALLER = TO_FIELD = TO_RUN = TO_TEXT = TO_FILLED = 1.0
TO_CONDITION, TO_EXCEPTION, TO_EARLIER, TO_LIBRARY = 0.5, 1.5, 2.0, 2.0
KEY_METHODS = ("equals", "hashCode", "compareTo", "compare")
LAST_LINE = 10 ** 9


@lru_cache(None)
def spread(count, weight=0.5):
    """Extra cost for one of many possible ways. The logarithm is a multiple of 2**-38, so that sums are exact and equal ways have equal costs."""
    return weight * round(math.log2(count) * 2 ** 38) / 2 ** 38 if count else 0


def method_of(node):
    """-1 for a node that stays although some methods are left out of a walk."""
    return -1 if node[0] in WITHOUT_METHOD else node[1].method if node[0] == VARIABLE else node[1]


class Edges:
    """Nodes a node depends on and the methods that take part in it, by the cost of the step. One of them can be in the lists twice."""
    __slots__ = ("nodes", "methods", "_number_of")

    def __init__(self, number_of):
        self.nodes, self.methods, self._number_of = {}, {}, number_of

    def add(self, step, *node):
        n = self._number_of[node]
        if step in self.nodes:
            self.nodes[step].append(n)
        else:
            self.nodes[step] = [n]

    def reach(self, step, method):
        if step in self.methods:
            self.methods[step].append(method)
        else:
            self.methods[step] = [method]


class Dependences:
    def __init__(self, graph: Graph, stack_callers=None, ignored_callers=(), keep_edges=False):
        """stack_callers: {method: (caller, line, name of the called method)} from a stack trace. ignored_callers: methods that did not start the run.
        keep_edges: for several walks; the edges take more memory than the graph."""
        self.graph, self.project, self.targets, self.library = graph, graph.project, graph.targets, graph.library
        self.stack_callers, self.ignored_callers = stack_callers or {}, ignored_callers
        self.number_of = Numbers()                      # of nodes
        self.nodes, self._edges = self.number_of.listed, {} if keep_edges else None
        self._bundles, self._sizes, self._costs = {}, {}, {}
        self._earlier = {}          # method -> (lines, {line: what can end with an exception there})
        self._raising_loads, self._loads_of_group, self._used_loads = {}, {}, {}
        self._has_records = any(t.kind == "record" for t in self.project.types)

    def edges(self, n):
        """([(cost, nodes)], [(cost, methods)])"""
        if self._edges and n in self._edges:
            return self._edges[n]
        out, node = Edges(self.number_of), self.nodes[n]
        getattr(self, "_of_" + node[0])(out, *node[1:])
        if self._edges is None:
            return out.nodes.items(), out.methods.items()
        self._edges[n] = tuple(out.nodes.items()), tuple(out.methods.items())
        return self._edges[n]

    # ---------- parts of an edge list ----------
    def _add_sources(self, out, m, sources, step, up):
        for source in sources:
            add = self._BY_SOURCE.get(source[0])
            if add:
                add(self, out, m, source, step, up)

    def _add_local(self, out, m, source, step, up):
        out.add(step, VARIABLE, VariablePlace(m, source[1]), up)

    def _add_field(self, out, m, source, step, up):
        places = self.graph.types.places(m, source)
        for place in places:
            if isinstance(place, FieldPlace):
                out.add(step + TO_FIELD + spread(len(places)), FIELD, place)
            else:                                           # a variable of the method around
                out.add(step, VARIABLE, place, True)

    def _add_text(self, out, m, source, step, up):
        self._add_components(out, m, source[1], step)
        self._add_implied(out, m, source, step + TO_TEXT)

    def _add_implied(self, out, m, source, step):
        g = self.library.implied(m, source)
        if g >= 0:
            out.add(step + spread(len(self.graph.groups.methods[g])), GROUP_RESULT, g)

    def _add_components(self, out, m, shape, step):
        """toString, equals and hashCode that the compiler writes for a record read all its components."""
        if not self._has_records:
            return
        project, names = self.project, self.graph.names
        name, args, scope = self.graph.types.type_of(m, shape)
        found = [names.class_named(x, scope, m) for x in (name, *(a[0] for a in args)) if x] if scope >= 0 else []
        front, seen = [u for t in found if t >= 0 for u in project.descendants(t)], set()
        while front:
            t = front.pop()
            if t not in seen and project.types[t].kind == "record":
                seen.add(t)
                for name, kind in project.types[t].fields.items():
                    out.add(step + TO_TEXT + TO_FIELD, FIELD, FieldPlace(t, name))
                    component = names.class_named(kind.name, t) if kind.name else -1
                    front += project.descendants(component) if component >= 0 else ()

    def _add_lambda(self, out, m, f, step):
        """Why lambda f of the method runs."""
        family = self.graph.functions.family_of.get((m, f))
        if family is not None:
            out.add(step, FAMILY_SITES, family)

    def _add_conditions(self, out, m, conditions, step, up):
        for k in conditions:
            out.add(step + TO_CONDITION, CONDITION, m, k, up)

    def _add_value(self, out, m, value, step, up):
        """An Assignment, Change, Statement or anything else with sources and conditions."""
        self._add_sources(out, m, value.sources, step, up)
        self._add_conditions(out, m, value.conditions, step, up)

    def _add_changes(self, out, place, step, up, only_content=False):
        changes, is_field = self.graph.changes, isinstance(place, FieldPlace)
        writes, up = () if only_content else changes.writes.get(place, ()), up or is_field
        first = step + spread(1 + len(writes) + changes.content_changes[place], 0.25)
        for number in writes:
            self._add_change(out, number, first, up, changes.constant_class(number) != place.owner if is_field else self._is_captured_change(number))
        for number in changes.constants_elsewhere.get(place, ()):
            out.add(first + TO_RUN, RUN, changes.every[number].method)
        for uses in changes.uses_of.get(place, ()):
            if uses.is_of_one_place():
                self._of_changes(out, uses.number, up, is_field, first)
                self._of_passed_on(out, uses.number, up, step + TO_FILLED)
                continue
            if uses.is_changed or uses.is_passed:
                out.add(first, CHANGES, uses.number, up, is_field)
            if uses.is_passed:
                out.add(step + TO_FILLED, PASSED_ON, uses.number, up)

    def _is_captured_change(self, number):
        """A method of a local or anonymous class changes a variable or an object of the method around: whether it ran matters as well."""
        return self.project.declared_in[self.project.method_type[self.graph.changes.every[number].method]] >= 0

    def _add_change(self, out, number, step, up, is_run_needed):
        """is_run_needed: the value of a field also depends on whether the change ran."""
        change = self.graph.changes.every[number]
        at = step + (TO_LIBRARY if change.effect == MAY_CHANGE else 0)
        out.add(at, CHANGE, change.method, number, up)
        if is_run_needed:
            out.add(at + TO_RUN, RUN, change.method)

    def _of_changes(self, out, number, up, is_field, step=0):
        changes = self.graph.changes
        uses = changes.uses[number]
        for change in uses.changes:
            self._add_change(out, change, step, up, changes.constant_class(change) < 0 if is_field else self._is_captured_change(change))
        for m, _, _ in changes.filled_by(uses):
            out.reach(step, m)
        for wider in uses.wider:
            if wider.is_changed or wider.is_passed:
                out.add(step, CHANGES, wider.number, up, is_field)

    def _of_passed_on(self, out, number, up, step=0):
        """The object is an argument of calls that change it."""
        uses = self.graph.changes.uses[number]
        for m, i, k in self.graph.changes.filled_by(uses):
            out.add(step, PASSED, m, i, up)
            if (m, i) in self.graph.target_group:
                out.add(step, TARGETS_FILLED, self.graph.target_group[m, i], k)
            else:
                self._add_filled(out, self.graph.changes.fillers(self.targets.of(m, i), k), k, step)
        for wider in uses.wider:
            if wider.is_passed:
                out.add(step, PASSED_ON, wider.number, up)

    def _of_targets_filled(self, out, g, k):
        self._add_filled(out, self.graph.changes.fillers(self.graph.groups.methods[g], k, g), k, 0)

    @staticmethod
    def _add_filled(out, methods, k, step):
        for t in methods:
            out.add(step, FILLED, t, k)

    # ---------- exceptions ----------
    def _add_failure(self, out, m, i, step, up):
        """The call may have ended with an exception."""
        loads, group, own = self._raising_loads_of_call(m, i), self.graph.target_group.get((m, i)), self.project.method_type[m]
        if loads and group is not None:                     # the first use of a class: its loading may have thrown
            out.add(step + TO_EARLIER, TARGET_LOADS, group, own if own in loads else -1)
        elif loads:
            self._add_loads(out, loads, own, step + TO_EARLIER)
        if self.graph.can_raise(m, i):
            out.add(step + TO_EXCEPTION, FAILED, m, i, up)
        call = self.project.values[m].calls.get(i)
        if call and self.targets.is_library(m, i):          # code without a source can always throw: what it is given decides
            out.add(step + TO_EXCEPTION, CALL, m, i, up)
            self._add_conditions(out, m, call.conditions, step + TO_EXCEPTION, up)

    def _raising_load(self, t):
        """Methods run by the loading of the class that throw. Such a class is never usable: what decides the throw decides every use."""
        if t not in self._raising_loads:
            graph = self.graph
            self._raising_loads[t] = [m for u in self.project.ancestors[t] for m in graph.initializers(u) if graph.raises(m)]
        return self._raising_loads[t]

    def _raising_loads_of_call(self, m, i):
        """{class: methods} for the classes whose methods the call enters"""
        g = self.graph.target_group.get((m, i))
        return self._raising_loads_of(self.targets.of(m, i)) if g is None else self._raising_loads_of_group(g)

    def _raising_loads_of_group(self, g):
        if g not in self._loads_of_group:
            self._loads_of_group[g] = self._raising_loads_of(self.graph.groups.methods[g])
        return self._loads_of_group[g]

    def _raising_loads_of(self, methods):
        return {t: raising for t in {self.project.method_type[t]: None for t in methods} if (raising := self._raising_load(t))}

    def _of_target_loads(self, out, g, own):
        self._add_loads(out, self._raising_loads_of_group(g), own, 0)

    @staticmethod
    def _add_loads(out, loads, own, step):
        """own: the class around the call, it is loaded already."""
        for t, raising in loads.items():
            for x in raising if t != own else ():
                out.add(step, EXCEPTION, x)

    def _add_earlier(self, out, m, line, step, up):
        """A call that can throw decides whether what stands after it happens: the calls above the line, and all calls of a loop around it."""
        if self._raising_used(m):                           # so does a class whose first use fails, a field of it is a use (JLS 12.4.2)
            out.add(step + TO_EARLIER, FAILED_LOAD, m)
        self._add_language_failures(out, m, step)
        lines, _ = self._earlier_lines(m)
        if lines:
            loops = self.project.values[m].loops
            k = bisect_left(lines, max([line, *(last + 1 for first, last in loops if first <= line <= last)]))
            if k:
                out.add(step, BEFORE, m, k, up)

    def _raising_used(self, m):
        """{class: methods} for the classes that the method uses and whose loading throws"""
        if m not in self._used_loads:
            own = self.project.method_type[m]
            self._used_loads[m] = {t: x for t in self.graph.classes_loaded[m] if t != own and (x := self._raising_load(t))}
        return self._used_loads[m]

    def _of_failed_load(self, out, m):
        self._add_loads(out, self._raising_used(m), -1, 0)

    def _add_language_failures(self, out, m, step):
        """toString of a concatenation and iterator of a for-each loop can end with an exception as a call does."""
        bundle = self.library.run_by_language.get(m, 0)
        if self.graph.raising_groups[bundle]:
            out.add(step + TO_EXCEPTION, BUNDLE_EXCEPTION, bundle)

    def _earlier_lines(self, m):
        if m not in self._earlier:
            values, at_line = self.project.values[m], defaultdict(list)
            for i, call in values.calls.items():
                at_line[call.line].append((i, call))
            for value in values.can_throw:
                at_line[value.line].append((None, value))
            self._earlier[m] = sorted(at_line), at_line
        return self._earlier[m]

    def _of_before(self, out, m, k, up):
        """What stands on line number k of the method, and on the lines before it."""
        lines, at_line = self._earlier_lines(m)
        for i, found in at_line[lines[k - 1]]:
            if i is None:
                self._add_value(out, m, found, TO_EARLIER, up)
                continue
            self._add_failure(out, m, i, TO_EARLIER - TO_EXCEPTION, up)
            if found.name != CONSTRUCTOR:                   # a call on null does not happen
                self._add_sources(out, m, found.receiver_sources, TO_EARLIER, up)
        if k > 1:
            out.add(0, BEFORE, m, k - 1, up)

    def _of_failed(self, out, m, i, up):
        if (m, i) in self.graph.target_group:
            out.add(0, GROUP_EXCEPTION, self.graph.target_group[m, i])
        else:
            self._add_exceptions(out, self.targets.of(m, i))
        if self.graph.raising_groups[self.graph.bundle(m, i)]:
            out.add(0, BUNDLE_EXCEPTION, self.graph.bundle(m, i))
        self._add_value(out, m, self.project.values[m].calls[i], 0, up)

    def _of_bundle_exception(self, out, b):
        for g in self.graph.raising_groups[b]:
            out.add(self._cost_of_group(g), GROUP_EXCEPTION, g)

    def _of_group_exception(self, out, g):
        self._add_exceptions(out, self.graph.groups.methods[g])

    def _add_exceptions(self, out, methods):
        for m in methods:
            if self.graph.raises(m):
                out.add(0, EXCEPTION, m)

    def _of_caught(self, out, m, i, up):
        """The exception can start anywhere below: in an operator, in a library."""
        self._add_failure(out, m, i, 0, up)
        call = self.project.values[m].calls.get(i)
        if call is None:
            return
        self._add_value(out, m, call, TO_EXCEPTION, up)
        self._add_target_failures(out, m, i, TO_EXCEPTION)
        if self.graph.bundle(m, i):
            out.add(TO_EXCEPTION, BUNDLE_FAILURES, self.graph.bundle(m, i))

    def _of_bundle_failures(self, out, b):
        for g in self.graph.groups.of_bundle[b]:
            out.add(0, TARGET_FAILURES, g)

    def _add_target_failures(self, out, m, i, step):
        """Failures inside the methods that the call enters."""
        if (m, i) in self.graph.target_group:
            out.add(step, TARGET_FAILURES, self.graph.target_group[m, i])
            return
        for t in self.targets.of(m, i):
            if self.graph.can_fail(t):
                out.add(step, FAILURE, t)

    def _of_target_failures(self, out, g):
        for m in self.graph.groups.methods[g]:
            if self.graph.can_fail(m):
                out.add(0, FAILURE, m)

    def _of_exception(self, out, m):
        values = self.project.values[m]
        out.reach(0, m)
        self._add_language_failures(out, m, 0)
        for value in values.throws:
            self._add_value(out, m, value, 0, False)
        for i in values.calls:
            self._add_failure(out, m, i, 0, False)
        for t in self.graph.calls.implicit.get(m, ()):      # field initializers and the constructor of the superclass run inside
            if self.graph.raises(t):
                out.add(0, EXCEPTION, t)

    def _of_failure(self, out, m):
        """Inside a try: a library or an operator anywhere below can throw what the catch takes (JLS 11.1.1)."""
        values = self.project.values[m]
        self._of_exception(out, m)
        for value in values.can_throw:
            self._add_value(out, m, value, 0, False)
        for i in values.calls:
            if i not in values.swallowed_calls:
                self._add_target_failures(out, m, i, TO_CALL)

    # ---------- values ----------
    def _of_variable(self, out, place, up):
        m, name = place.method, place.name
        values = self.project.values[m]
        for a in values.assignments.get(name, ()):
            out.reach(0, m)
            self._add_value(out, m, a, 0, up)
            self._add_earlier(out, m, a.line, 0, up)
        self._add_changes(out, place, 0, up)
        if (m, name) in self.graph.functions.parameters:
            f, k = self.graph.functions.parameters[m, name]
            family = self.graph.functions.family_of.get((m, f))
            if family is not None:
                out.add(TO_CALLER, FAMILY_ARGUMENTS, family, k)
                out.add(TO_LIBRARY, FAMILY_ELEMENTS, family)
        if up and name in values.params:
            k = values.params.index(name)
            sites, groups = self._sites(m)
            takes_rest = k == len(values.params) - 1 and self.project.methods[m].params[k].endswith("[]")
            self._add_arguments(out, sites, k, TO_CALLER + spread(len(sites)), takes_rest)
            for g in groups:
                out.add(0, GROUP_ARGUMENT, g, k)

    def _of_family_arguments(self, out, family, k):
        count, sets = self.graph.functions.families[family]
        for held in sets:
            out.add(spread(count), FUNCTION_ARGUMENTS, held, k)

    def _of_function_arguments(self, out, held, k):
        self._add_arguments(out, self.graph.functions.calls[held], k, 0)

    def _of_family_elements(self, out, family):
        for held in self.graph.functions.families[family][1]:
            if self.graph.functions.walked[held]:
                out.add(0, FUNCTION_ELEMENTS, held)

    def _of_function_elements(self, out, held):
        for site in self.graph.functions.walked[held]:
            out.add(0, ELEMENTS, *site)

    def _add_arguments(self, out, sites, k, step, takes_rest=False):
        for m, i in sites:
            call = self.project.values[m].calls.get(i)
            n = len(call.args) if call else 0
            if n:
                first = min(k, n - 1)
                out.add(step, ARGUMENT, m, i, first, n if takes_rest else first + 1)

    def _of_argument(self, out, m, i, first, end):
        out.reach(0, m)
        for sources in self.project.values[m].calls[i].args[first:end]:
            self._add_sources(out, m, sources, 0, True)

    def _of_elements(self, out, m, i):
        out.reach(0, m)
        self._add_sources(out, m, self.project.values[m].calls[i].receiver_sources, 0, True)

    def _of_group_argument(self, out, g, k):
        own, every = self._size_of_group(g)
        for b in self.graph.groups.bundles_of[g]:
            out.add(TO_CALLER + spread(own), ARGUMENTS, b, k)
            out.add(TO_CALLER + spread(every), LIBRARY_OBJECTS, b)

    def _of_arguments(self, out, b, k):
        self._add_arguments(out, self._bundle(b)[0], k, 0)

    def _of_library_objects(self, out, b):
        for m, i in self._bundle(b)[1]:
            if i in self.project.values[m].calls:
                out.add(0, OBJECTS, m, i)

    def _of_objects(self, out, m, i):
        out.reach(0, m)
        self._add_sources(out, m, self.project.values[m].calls[i].sources, 0, True)

    def _of_field(self, out, place):
        self._add_changes(out, place, 0, True)

    def _of_change(self, out, m, number, up):
        change = self.graph.changes.every[number]
        out.reach(0, m)
        self._add_value(out, m, change, 0, up)
        self._add_earlier(out, m, change.line, 0, up)

    def _of_passed(self, out, m, i, up):
        call = self.project.values[m].calls[i]
        self._add_sources(out, m, call.sources if len(self.targets.of(m, i)) > 1 else sum(call.args, ()), 0, up)
        self._add_conditions(out, m, call.conditions, 0, up)

    def _of_filled(self, out, m, k):
        changes, name = self.graph.changes, self.graph.changes.parameter(m, k)
        out.reach(0, m)
        if name is None:
            return
        place = VariablePlace(m, name)
        self._add_changes(out, place, 0, False)
        for field in changes.keeps(m, name):
            self._add_changes(out, field, TO_FIELD, True, only_content=True)

    # ---------- calls ----------
    def _of_call(self, out, m, i, up):
        call, library = self.project.values[m].calls.get(i), self.library
        if call is None:
            return
        self._add_sources(out, m, call.sources, 0, up)
        self._add_inherited_content(out, m, i, call)
        if call.name not in CALLS_NOTHING and self.targets.is_library(m, i):
            for shape in (*call.arg_shapes, call.receiver):
                self._add_components(out, m, shape, 0)
        targets = self.targets.of(m, i)
        if (m, i) in self.graph.target_group:
            out.add(TO_CALL + spread(len(targets)), TARGET_RESULTS, self.graph.target_group[m, i])
        else:
            for t in targets:
                out.add(TO_CALL + spread(len(targets)), RESULT, t)
        if (m, i) in library.enters:
            out.add(TO_LIBRARY + 1, LIBRARY, library.enters[m, i])
        if self.graph.bundle(m, i):
            out.add(0, BUNDLE_RESULT, self.graph.bundle(m, i))

    def _add_inherited_content(self, out, m, i, call):
        """A new object, and a library method called on this, give what was put into the object by inherited library methods."""
        t, changes = -1, self.graph.changes
        if call.name == CONSTRUCTOR:
            t = self.graph.types.class_of(m, call.receiver) if call.receiver not in (THIS, SUPER) else -1
        elif changes.is_on_this(m, i, call):
            t = self.project.method_type[m]
        for u in self.project.ancestors[t] if t >= 0 else ():
            place = FieldPlace(u, INHERITED_CONTENT)
            if changes.is_changed(place):
                out.add(TO_FIELD, FIELD, place)

    def _of_bundle_result(self, out, b):
        for g in self.graph.groups.of_bundle[b]:
            out.add(self._cost_of_group(g), GROUP_RESULT, g)

    def _cost_of_group(self, g):
        if g not in self._costs:
            methods = self.graph.groups.methods[g]
            compares_keys = all(self.project.methods[m].name in KEY_METHODS for m in methods)
            self._costs[g] = (TO_CALL if compares_keys else TO_LIBRARY) + spread(len(methods), 0.25)
        return self._costs[g]

    def _of_result(self, out, m):
        returns = self.project.values[m].returns
        if self.project.extends_library[self.project.method_type[m]]:
            for value in returns:                           # the caller is a library, it calls the object that it gets
                for source in value.sources:
                    t = self._class_returned(m, source)
                    for x in self.library.entries(t) if t >= 0 else ():
                        out.add(TO_LIBRARY, RESULT, x)
                        out.add(TO_LIBRARY + TO_EXCEPTION, EXCEPTION, x)
        for value in returns:
            self._add_earlier(out, m, value.line, 0, False)
            if value.sources != (THIS,) or value.conditions:
                out.reach(0, m)
            self._add_value(out, m, value, 0, False)

    def _class_returned(self, m, source):
        is_name = source[0] in ("call", "local") or source[0] == "field" and source[1] == THIS
        return self.graph.types.class_of(m, source) if is_name else -1

    def _of_group_result(self, out, g):
        for m in self.graph.groups.methods[g]:
            out.add(0, RESULT, m)
            out.add(TO_EXCEPTION, EXCEPTION, m)

    def _of_target_results(self, out, g):
        for m in self.graph.groups.methods[g]:
            out.add(0, RESULT, m)

    def _of_library(self, out, name):
        methods = self.library.callbacks[name]
        for m in methods:
            out.add(spread(1 + len(methods)), RESULT, m)

    # ---------- why code runs ----------
    def _of_condition(self, out, m, k, up):
        self._add_sources(out, m, self.project.values[m].conditions[k], 0, up)

    def _of_run(self, out, m):
        if not self.project.methods[m].is_initializer:
            for x in self._raising_load(self.project.method_type[m]):
                out.add(TO_EARLIER, EXCEPTION, x)
        sites, groups = self._sites(m)
        library = self.library.library_of.get(m)
        if not sites and not groups and library:
            sites = [x for x in self.library.calls_into[library] if x[0] not in self.ignored_callers]
        for site in sites:
            out.add(TO_RUN + spread(len(sites)), SITE, *site)
        for g in groups:
            out.add(0, GROUP_RUN, g)
        if m in self.graph.loaded_with:
            out.add(TO_RUN, LOADS, self.graph.loaded_with[m])

    def _of_loads(self, out, t):
        loaders = {x: count for x, count in self.graph.loaders.get(t, {}).items() if x[0] not in self.ignored_callers}
        step = spread(sum(loaders.values()))
        for x in loaders:
            out.add(step, LOAD, *x)

    def _of_load(self, out, m, conditions):
        out.reach(0, m)
        self._add_conditions(out, m, conditions, 0, True)
        out.add(0, RUN, m)

    def _of_group_run(self, out, g):
        step = TO_RUN + spread(self._size_of_group(g)[1])
        for b in self.graph.groups.bundles_of[g]:
            out.add(step, SITES, b)

    def _of_sites(self, out, b):
        for sites in self._bundle(b):
            for site in sites:
                out.add(0, SITE, *site)

    def _of_family_sites(self, out, family):
        count, sets = self.graph.functions.families[family]
        for held in sets:
            out.add(spread(count), FUNCTION_SITES, held)

    def _of_function_sites(self, out, held):
        for site in self.graph.functions.calls[held]:
            out.add(0, SITE, *site)

    def _of_site(self, out, m, i):
        out.reach(0, m)
        out.add(0, RUN, m)
        call = self.project.values[m].calls.get(i)
        if call:
            conditions, line = call.conditions, call.line
            if len(self.targets.of(m, i)) > 1:              # the class of the receiver chooses the body
                self._add_sources(out, m, call.receiver_sources, 0, True)
        elif i < 0:                                         # the language makes the call
            conditions, line = self.library.language_calls[m]
        else:
            return
        self._add_conditions(out, m, conditions, 0, True)
        self._add_earlier(out, m, line, 0, True)

    def _bundle(self, b):
        """(calls of the project, calls of a library) without the ignored callers"""
        if b not in self._bundles:
            sites = [x for x in self.graph.groups.bundles[b] if x[0] not in self.ignored_callers]
            own = [x for x in sites if not self.targets.is_library(*x)]
            self._bundles[b] = own, [x for x in sites if self.targets.is_library(*x)]
        return self._bundles[b]

    def _size_of_group(self, g):
        """(number of calls of the project, number of all calls) that can run the group"""
        if g not in self._sizes:
            bundles = [self._bundle(b) for b in self.graph.groups.bundles_of[g]]
            own = sum(len(own) for own, _ in bundles)
            self._sizes[g] = own, own + sum(len(others) for _, others in bundles)
        return self._sizes[g]

    def _sites(self, m):
        """(calls that can enter the method, groups it is called as a part of); only the call in the stack trace when there is one."""
        if m in self.stack_callers:
            sites = self._sites_in_stack(m)
            if sites:
                return sites, ()
        return [x for x in self.graph.callers.get(m, ()) if x[0] not in self.ignored_callers], self.graph.groups.of_method.get(m, ())

    def _sites_in_stack(self, m):
        caller, line, name = self.stack_callers[m]
        calls = self.project.values[caller].calls
        every = self.graph.callers.get(m, []) + [x for g in self.graph.groups.of_method.get(m, ()) for x in self.graph.groups.callers(g)]
        sites = [x for x in every if x[0] == caller] or [(caller, i) for i, call in calls.items() if call.name == name]
        away = {i: abs(calls[i].line - line) for _, i in sites if i in calls}
        nearest = min(away.values(), default=0)
        return [(caller, i) for _, i in sites if away.get(i, -1) == nearest] or sites

    def _of_runner(self, out, m, k):
        values, name = self.project.values[m], self.graph.changes.parameter(m, k)
        out.reach(0, m)
        out.add(0, RUN, m)
        if name is None:
            return
        code, types = ("local", name), self.graph.types
        kept = {types.place(m, ("field", w.owner, w.name)) for w in values.writes if code in w.sources}
        for i, call in values.calls.items():
            if call.receiver_holder == code:
                self._add_conditions(out, m, call.conditions, 0, True)
            if code not in call.arg_holders:
                continue
            for j, holder in enumerate(call.arg_holders):
                for t in self.targets.of(m, i) if holder == code else ():
                    out.add(TO_CALL, RUNNER, t, j)
            if call.receiver_holder and self.targets.is_library(m, i):      # put into a library container
                kept.update(self.graph.changes.listed(self.graph.changes.holders(m, call.receiver_holder)))
        for place in sorted(p for p in kept if isinstance(p, FieldPlace)):
            out.add(TO_FIELD, FIELD, place)
            out.add(TO_FIELD, CALLED_FIELD, place)

    def _of_called_field(self, out, place):
        """The code runs where the object in the field is called."""
        for uses in self.graph.changes.uses_of.get(place, ()):
            if uses.is_called:
                out.add(spread(self.graph.changes.calls_on[place]), CALLED_ON, uses.number)

    def _of_called_on(self, out, number):
        uses = self.graph.changes.uses[number]
        for site in uses.called_on:
            out.add(0, RUN_THERE, *site)
        for wider in uses.wider:
            if wider.is_called:
                out.add(0, CALLED_ON, wider.number)

    def _of_run_there(self, out, m, i):
        out.reach(0, m)
        self._add_conditions(out, m, self.project.values[m].calls[i].conditions, 0, True)
        out.add(0, RUN, m)

    # ---------- the observed line ----------
    def _of_start(self, out, m, line, whole):
        values = self.project.values[m]
        out.reach(0, m)
        step, statements = 0, [s for s in values.statements if s.start <= line <= s.end]
        if statements:
            size = min(s.end - s.start for s in statements)
            statements = [s for s in statements if s.end - s.start == size]
        elif not line:
            step, statements = 1, values.statements
        for s in statements:
            if whole:
                self._add_sources(out, m, s.sources, step, True)
            self._add_conditions(out, m, s.conditions, step, True)
        self._add_earlier(out, m, line or LAST_LINE, step, True)
        out.add(step, RUN, m)

    _BY_SOURCE = {
        "local": _add_local, "field": _add_field, "text": _add_text,
        "call": lambda self, out, m, source, step, up: out.add(step, CALL, m, source[1], up),
        "elements": lambda self, out, m, source, step, up: self._add_implied(out, m, source, step + TO_CALL),
        "thrown": lambda self, out, m, source, step, up: [out.add(step, CAUGHT, m, i, up) for i in source[1]],
        "inside": lambda self, out, m, source, step, up: self._add_lambda(out, m, source[1], step + TO_RUN),
        "runs": lambda self, out, m, source, step, up: [out.add(step + TO_CALL, RUNNER, t, source[2]) for t in self.targets.of(m, source[1])]}
