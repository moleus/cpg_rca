"""What every value depends on, over method borders. A node of the walk is a tuple, its first item is the kind:

  VARIABLE place up        value of a local variable or parameter        FIELD place            content of a field
  CALL method i up         result of call i                              FAILED method i up     call i ended with an exception
  RESULT method            what the method returns                       EXCEPTION method       exceptions that leave it
  RUN method               why the method runs                           CONDITION method k up  a condition that decides whether code runs
  FILLED method k          what the method puts into its parameter k     RUNNER method k        who runs the code passed as parameter k
  SITE method i            the call that enters a method                 ARGUMENT method i k    argument k of that call
  GROUP_RESULT g           methods of a group, run by a library          LIBRARY name           the same for objects the library got earlier
  GROUP_RUN g              why a method of the group runs                GROUP_ARGUMENT g k     what it gets as parameter k
  BUNDLE_RESULT b          the groups of a bundle, see library.Groups    SITES b, ARGUMENTS b k the calls of a bundle, their argument k
  START method line whole  the observed line; not whole: only the conditions of the line, for a caller in a stack trace

`up` is False inside a method entered through its result: its parameters then do not lead to all callers, the call itself has the arguments.
"""

import math
from functools import lru_cache

from .graph import Graph
from .types import FieldPlace, VariablePlace
from .values import NOTHING, THIS

VARIABLE, FIELD, CALL, FAILED, RESULT, EXCEPTION, RUN, CONDITION = "variable", "field", "call", "failed", "result", "exception", "run", "condition"
FILLED, RUNNER, SITE, ARGUMENT, START = "filled", "runner", "site", "argument", "start"
GROUP_RESULT, GROUP_RUN, GROUP_ARGUMENT, LIBRARY = "group result", "group run", "group argument", "library"
BUNDLE_RESULT, SITES, ARGUMENTS = "bundle result", "sites", "arguments"
WITHOUT_METHOD = {FIELD, SITE, ARGUMENT, START, GROUP_RESULT, GROUP_RUN, GROUP_ARGUMENT, LIBRARY, BUNDLE_RESULT, SITES, ARGUMENTS}

# Cost of one step back. The larger the cost, the weaker the connection.
TO_CALL = TO_CALLER = TO_FIELD = TO_RUN = TO_TEXT = TO_FILLED = 1.0
TO_CONDITION, TO_EXCEPTION, TO_EARLIER_CALL, TO_LIBRARY = 0.5, 1.5, 2.0, 2.0
KEY_METHODS = ("equals", "hashCode", "compareTo", "compare")


@lru_cache(None)
def spread(count, weight=0.5):
    """Extra cost for one of many possible ways. The logarithm is a multiple of 2**-38, so that sums are exact and equal ways have equal costs."""
    return weight * round(math.log2(count) * 2 ** 38) / 2 ** 38


class Edges:
    """Nodes a node depends on and the methods that take part in it, by the cost of the step."""

    def __init__(self, id_of):
        self.nodes, self.methods, self._id_of = {}, {}, id_of

    def add(self, step, *node):
        self.nodes.setdefault(step, {})[self._id_of(node)] = None

    def reach(self, step, method):
        self.methods.setdefault(step, {})[method] = None

    def frozen(self):
        return [(step, tuple(ids)) for step, ids in self.nodes.items()], [(step, tuple(ms)) for step, ms in self.methods.items()]


class Dependences:
    def __init__(self, graph: Graph, stack_callers=None, ignored_callers=()):
        """stack_callers: {method: (caller, line, name of the called method)} from a stack trace. ignored_callers: methods that did not start the run."""
        self.graph, self.project = graph, graph.project
        self.stack_callers, self.ignored_callers = stack_callers or {}, ignored_callers
        self.nodes = []             # number -> node
        self.method_of = []         # number -> method of the node, -1 when the node stays although its method is excluded from a walk
        self._ids, self._edges = {}, {}
        self._bundles = {}          # bundle -> its calls without the ignored callers

    def id_of(self, node):
        n = self._ids.get(node)
        if n is None:
            n = self._ids[node] = len(self.nodes)
            self.nodes.append(node)
            self.method_of.append(-1 if node[0] in WITHOUT_METHOD else node[1].method if node[0] == VARIABLE else node[1])
        return n

    def edges(self, n):
        """([(cost, nodes)], [(cost, methods)])"""
        if n not in self._edges:
            out, node = Edges(self.id_of), self.nodes[n]
            self._BY_KIND[node[0]](self, out, *node[1:])
            self._edges[n] = out.frozen()
        return self._edges[n]

    # ---------- parts of an edge list ----------
    def _add_sources(self, out, m, sources, step, up):
        graph = self.graph
        for source in sorted(sources):
            kind = source[0]
            if kind == "local":
                out.add(step, VARIABLE, VariablePlace(m, source[1]), up)
            elif kind == "field":
                place = graph.types.place(m, source)
                if isinstance(place, FieldPlace):
                    out.add(step + TO_FIELD, FIELD, place)
                elif place:                         # a variable of the method around
                    out.add(step, VARIABLE, place, True)
            elif kind == "call":
                out.add(step, CALL, m, source[1], up)
            elif kind == "thrown":
                self._add_thrown(out, m, source[1], step, up)
            elif kind in ("text", "elements"):
                g = graph.library.implied(m, source)
                if g >= 0:
                    out.add(step + (TO_TEXT if kind == "text" else TO_CALL) + spread(len(graph.groups.methods[g])), GROUP_RESULT, g)
            elif kind == "runs":
                for t in graph.targets.of(m, source[1]):
                    out.add(step + TO_CALL, RUNNER, t, source[2])

    def _add_thrown(self, out, m, calls, step, up):
        for i in calls:
            self._add_failure(out, m, i, step + TO_EXCEPTION, up)
            if i in self.project.values[m].calls and (not self.graph.targets.of(m, i) or (m, i) in self.graph.targets.open):
                out.add(step + TO_EXCEPTION, CALL, m, i, up)

    def _add_failure(self, out, m, i, step, up):
        if any(self.graph.raises(t) for t in self.graph.targets.of(m, i)):
            out.add(step, FAILED, m, i, up)

    def _add_conditions(self, out, m, conditions, step, up):
        for k in conditions:
            out.add(step + TO_CONDITION, CONDITION, m, k, up)

    def _add_value(self, out, m, value, step, up):
        """An Assignment, Change, Statement or anything else with sources and conditions."""
        self._add_sources(out, m, value.sources, step, up)
        self._add_conditions(out, m, value.conditions, step, up)

    def _add_changes(self, out, place, changes, step, up):
        is_field = isinstance(place, FieldPlace)
        up = up or is_field
        first = step + spread(1 + len(changes), 0.25)
        for change in changes:
            out.reach(first, change.method)
            self._add_value(out, change.method, change, first, up)
            if is_field:
                out.add(first + TO_RUN, RUN, change.method)
        for m, i, k in self.graph.passed.get(place, ()):
            filled = [t for t in self.graph.targets.of(m, i) if self.graph.fills(t, k)]
            for t in filled:
                out.add(step + TO_FILLED, FILLED, t, k)
            if filled:
                call = self.project.values[m].calls[i]
                out.reach(first, m)
                self._add_sources(out, m, NOTHING.union(*call.args), step + TO_FILLED, up)
                self._add_conditions(out, m, call.conditions, step + TO_FILLED, up)

    # ---------- values ----------
    def _of_variable(self, out, place, up):
        m, name = place.method, place.name
        values = self.project.values[m]
        for a in values.assignments.get(name, ()):
            out.reach(0, m)
            self._add_value(out, m, a, 0, up)
        self._add_changes(out, place, self.graph.changes.get(place, ()), 0, up)
        if up and name in values.params:
            k = values.params.index(name)
            sites, groups = self._sites(m)
            self._add_arguments(out, sites, k, TO_CALLER + spread(len(sites) or 1))
            for g in groups:
                out.add(0, GROUP_ARGUMENT, g, k)

    def _add_arguments(self, out, sites, k, step):
        for m, i in sites:
            call = self.project.values[m].calls.get(i)
            if call and call.args:
                out.add(step, ARGUMENT, m, i, min(k, len(call.args) - 1))

    def _of_argument(self, out, m, i, k):
        out.reach(0, m)
        self._add_sources(out, m, self.project.values[m].calls[i].args[k], 0, True)

    def _of_group_argument(self, out, g, k):
        step = TO_CALLER + self._spread_of_group(g)
        for b in self.graph.groups.bundles_of[g]:
            out.add(step, ARGUMENTS, b, k)

    def _of_arguments(self, out, b, k):
        self._add_arguments(out, self._bundle(b), k, 0)

    def _of_field(self, out, place):
        self._add_changes(out, place, self.graph.changes.get(place, ()), 0, True)

    def _of_filled(self, out, m, k):
        graph, name = self.graph, self.graph.parameter(m, k)
        out.reach(0, m)
        if name is None:
            return
        place = VariablePlace(m, name)
        self._add_changes(out, place, graph.changes.get(place, ()), 0, False)
        for field in graph.keeps(m, name):
            self._add_changes(out, field, [c for c in graph.changes[field] if c.is_content], TO_FIELD, True)

    # ---------- calls ----------
    def _of_call(self, out, m, i, up):
        graph, call = self.graph, self.project.values[m].calls.get(i)
        if call is None:
            return
        self._add_sources(out, m, call.receiver_sources.union(*call.args), 0, up)
        targets = graph.targets.of(m, i)
        for t in targets:
            out.add(TO_CALL + spread(len(targets)), RESULT, t)
        if (m, i) in graph.library.enters:
            out.add(TO_LIBRARY + 1, LIBRARY, graph.library.enters[m, i])
        if graph.library.run_by_call[m, i]:
            out.add(0, BUNDLE_RESULT, graph.library.run_by_call[m, i])

    def _of_bundle(self, out, b):
        for g in self.graph.groups.of_bundle[b]:
            out.add(self._cost_of_group(g), GROUP_RESULT, g)

    def _cost_of_group(self, g):
        methods = self.graph.groups.methods[g]
        compares_keys = all(self.project.methods[m].name in KEY_METHODS for m in methods)
        return (TO_CALL if compares_keys else TO_LIBRARY) + spread(len(methods), 0.25)

    def _of_failed(self, out, m, i, up):
        for t in self.graph.targets.of(m, i):
            if self.graph.raises(t):
                out.add(0, EXCEPTION, t)
        call = self.project.values[m].calls[i]
        self._add_sources(out, m, call.receiver_sources.union(*call.args), 0, up)
        self._add_conditions(out, m, call.conditions, 0, up)

    def _of_result(self, out, m):
        returns = self.project.values[m].returns
        if self.project.extends_library[self.project.method_type[m]]:
            for value in returns:                   # the caller is a library, it calls the object that it gets
                for source in sorted(value.sources):
                    t = self._class_returned(m, source)
                    for x in self.graph.library.entries(t) if t >= 0 else ():
                        out.add(TO_LIBRARY, RESULT, x)
                        out.add(TO_LIBRARY + TO_EXCEPTION, EXCEPTION, x)
        for value in returns:
            if value.sources != {THIS} or value.conditions:
                out.reach(0, m)
            self._add_value(out, m, value, 0, False)

    def _class_returned(self, m, source):
        is_name = source[0] in ("call", "local") or source[0] == "field" and source[1] == THIS
        return self.graph.types.class_of(m, source) if is_name else -1

    def _of_exception(self, out, m):
        values = self.project.values[m]
        out.reach(0, m)
        for value in values.throws:
            self._add_value(out, m, value, 0, False)
        for i in values.calls:
            self._add_failure(out, m, i, TO_EXCEPTION, False)

    def _of_group(self, out, g):
        for m in self.graph.groups.methods[g]:
            out.add(0, RESULT, m)
            out.add(TO_EXCEPTION, EXCEPTION, m)

    def _of_library(self, out, name):
        methods = self.graph.library.callbacks[name]
        for m in methods:
            out.add(spread(1 + len(methods)), RESULT, m)

    # ---------- why code runs ----------
    def _of_condition(self, out, m, k, up):
        self._add_sources(out, m, self.project.values[m].conditions[k], 0, up)

    def _of_run(self, out, m):
        sites, groups = self._sites(m)
        library = self.graph.library.library_of.get(m)
        if not sites and not groups and library:
            sites = [x for x in self.graph.library.calls_into[library] if x[0] not in self.ignored_callers]
        for site in sites:
            out.add(TO_RUN + spread(len(sites)), SITE, *site)
        for g in groups:
            out.add(0, GROUP_RUN, g)

    def _of_group_run(self, out, g):
        step = TO_RUN + self._spread_of_group(g)
        for b in self.graph.groups.bundles_of[g]:
            out.add(step, SITES, b)

    def _of_sites(self, out, b):
        for site in self._bundle(b):
            out.add(0, SITE, *site)

    def _of_site(self, out, m, i):
        out.reach(0, m)
        call = self.project.values[m].calls.get(i)
        if call:
            self._add_conditions(out, m, call.conditions, 0, True)
        out.add(0, RUN, m)

    def _bundle(self, b):
        if b not in self._bundles:
            self._bundles[b] = [x for x in self.graph.groups.bundles[b] if x[0] not in self.ignored_callers]
        return self._bundles[b]

    def _spread_of_group(self, g):
        return spread(sum(len(self._bundle(b)) for b in self.graph.groups.bundles_of[g]) or 1)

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
        values, name = self.project.values[m], self.graph.parameter(m, k)
        out.reach(0, m)
        out.add(0, RUN, m)
        if name is None:
            return
        code, kept = ("local", name), {self.graph.types.place(m, ("field", w.owner, w.name)) for w in values.writes if ("local", name) in w.sources}
        for i, call in values.calls.items():
            targets = self.graph.targets.of(m, i)
            if call.receiver_holder == code:
                self._add_conditions(out, m, call.conditions, 0, True)
            if code not in call.arg_holders:
                continue
            for j, holder in enumerate(call.arg_holders):
                for t in targets if holder == code else ():
                    out.add(TO_CALL, RUNNER, t, j)
            if call.receiver_holder and (not targets or (m, i) in self.graph.targets.open):     # put into a library container
                kept |= self.graph.holders(m, call.receiver_holder)
        for place in sorted(p for p in kept if isinstance(p, FieldPlace)):
            self._add_callers_of_field(out, place)

    def _add_callers_of_field(self, out, place):
        """The code is kept in a field: it runs where the object in the field is called."""
        out.add(TO_FIELD, FIELD, place)
        sites = self.graph.called_on.get(place, ())
        for m, i in sites:
            step = TO_FIELD + spread(len(sites))
            out.reach(step, m)
            self._add_conditions(out, m, self.project.values[m].calls[i].conditions, step, True)
            out.add(step, RUN, m)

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
        for i, call in values.calls.items():
            if not line or call.line < line:
                self._add_failure(out, m, i, step + TO_EARLIER_CALL, True)
        out.add(step, RUN, m)

    _BY_KIND = {VARIABLE: _of_variable, FIELD: _of_field, CALL: _of_call, FAILED: _of_failed, RESULT: _of_result, EXCEPTION: _of_exception, RUN: _of_run,
                CONDITION: _of_condition, FILLED: _of_filled, RUNNER: _of_runner, SITE: _of_site, ARGUMENT: _of_argument, START: _of_start,
                GROUP_RESULT: _of_group, GROUP_RUN: _of_group_run, GROUP_ARGUMENT: _of_group_argument, LIBRARY: _of_library,
                BUNDLE_RESULT: _of_bundle, SITES: _of_sites, ARGUMENTS: _of_arguments}
