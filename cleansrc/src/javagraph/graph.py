"""The graph of a project: who calls a method, who changes a field or an object, which exceptions pass. Built from source text, nothing is compiled."""

from collections import Counter, defaultdict
from functools import cached_property

from .calls import Calls
from .changes import Changes
from .expressions import SUPER, THIS
from .flows import Flows, Functions
from .library import Library
from .names import Names
from .syntax import CONSTRUCTOR, STATIC_BLOCK
from .types import FieldPlace, Targets, Types

MAX_LISTED_TARGETS = 4          # more targets of a call are a group: calls on an object of unknown type have hundreds, and many calls have the same ones


class Graph:
    def __init__(self, project):
        self.project = project
        self.targets = Targets(project)
        self.names = Names(project)
        self.types = Types(self.names, self.targets)
        self.calls = Calls(self.types, self.targets)
        flows = Flows(self.types, self.targets)
        self.library = Library(self.types, self.targets, self.calls, flows)
        self.functions = Functions(flows)
        del flows                                   # large
        self.library.read_calls()
        self.groups = self.library.groups
        self.callers = defaultdict(list)            # method -> [(method, call)], call is -1 for what a constructor runs without a written call
        self.target_group = {}                      # call with many targets -> the group of them
        self._index_callers()
        self.changes = Changes(self.types, self.targets, self.groups, self.target_group)
        self.classes_loaded = []                    # method -> classes that it can load
        self.loaders = defaultdict(Counter)         # class -> {(method, conditions): number of places that load it}
        self.loaded_with = {x: t for t in range(len(project.types)) for x in self.initializers(t)}      # method that runs when a class is loaded -> the class
        for m in range(len(project.methods)):
            self._index_loads(m)

    def _index_callers(self):
        for m, run in self.calls.implicit.items():
            for t in run:
                self.callers[t].append((m, -1))
        for m, targets in enumerate(self.targets.of_method):
            for i, ts in enumerate(targets):
                if len(ts) > MAX_LISTED_TARGETS:
                    self.target_group[m, i] = g = self.groups.id_of(ts)
                    targets[i] = self.groups.methods[g]     # equal lists of thousands of methods are kept once
                    self.groups.add_call((m, i), self.groups.bundle([g]))
                else:
                    for t in ts:
                        self.callers[t].append((m, i))

    # ---------- loading of classes ----------
    def initializers(self, t):
        """Methods that run when the class is loaded. An enum creates its constants then, some of them with a body of their own (JLS 8.9)."""
        project = self.project
        out = list(project.own_methods[t].get(STATIC_BLOCK, ()))
        if project.types[t].kind == "enum":
            bodies = [u for u in project.descendants(t) if project.outer[u] == t and project.types[u].kind == "anonymous"]
            out += [m for u in [t, *bodies] for m in project.own_methods[u].get(CONSTRUCTOR, ())]
        return out

    def _index_loads(self, m):
        """The first use of a class runs its static initializers: a static field, a static method or a new object."""
        uses, ancestors = [(t, conditions) for t, conditions in self._loads(m) if t >= 0], self.project.ancestors
        self.classes_loaded.append(tuple({t for t, _ in uses}))
        own = ancestors[self.project.method_type[m]]
        for t, conditions in uses:
            for u in ancestors[t]:
                if u not in own:
                    self.loaders[u][m, conditions] += 1

    def _loads(self, m):
        """(class or -1, conditions) for every place of the method that uses a class."""
        project, types, values = self.project, self.types, self.project.values[m]
        for shape, conditions in values.class_uses:
            is_class = shape[0] == "type" and not shape[2] or shape[:2] == ("field", THIS) and types.place(m, shape) is None
            yield types.class_of(m, shape) if is_class else -1, conditions
        for i, call in values.calls.items():
            targets = self.targets.of(m, i)
            if call.name == CONSTRUCTOR:
                yield types.class_of(m, call.receiver) if call.receiver not in (THIS, SUPER) else -1, call.conditions
                continue
            for t in targets:
                if project.methods[t].is_static:
                    yield project.method_type[t], call.conditions
            if call.name in ("values", "valueOf") and call.receiver != THIS and not targets:       # an enum has them without a text
                t = types.class_of(m, call.receiver)
                yield t if t >= 0 and project.types[t].kind == "enum" else -1, call.conditions
        for sources, conditions in self._values(values):
            for source in sources:
                if source[0] == "field" and source[1] == THIS:      # a bare name: inherited, of a class around or imported
                    place = types.place(m, source)
                    yield place.owner if isinstance(place, FieldPlace) else -1, conditions

    @staticmethod
    def _values(values):
        for s in values.statements:
            yield s.sources, s.conditions
        for found in values.assignments.values():
            for a in found:
                yield a.sources, a.conditions
        for call in values.calls.values():
            for sources in (*call.args, call.receiver_sources):
                yield sources, call.conditions

    # ---------- exceptions ----------
    @cached_property
    def _raising(self):
        """(methods that can end with an exception of the project, groups of methods run by a library that passes it on: Method.invoke, forEach)"""
        front = [m for m, v in enumerate(self.project.values) if any(k not in v.swallowed_throws for k in range(len(v.throws)))]
        groups, bundles = set(), set()

        def through_libraries(m):
            for g in self.groups.of_method.get(m, ()):
                new = [b for b in self.groups.bundles_of[g] if b not in bundles] if g not in groups else ()
                groups.add(g)
                bundles.update(new)
                for b in new:
                    yield from (u for u, i in self.groups.bundles[b] if i not in self.project.values[u].swallowed_calls)
        return self._passed_on(front, through_libraries), groups

    @cached_property
    def _failing(self):
        """Methods inside which anything can end with an exception: a throw, an operator, a method without a source."""
        values, entered = self.project.values, defaultdict(list)
        front = [m for m, v in enumerate(values) if v.can_throw or any(k not in v.swallowed_throws for k in range(len(v.throws)))
                 or any(i not in v.swallowed_calls and not self.targets.of(m, i) for i in v.calls)]
        for (m, i), g in self.target_group.items():
            if i in values[m].calls and i not in values[m].swallowed_calls:         # creating an anonymous object does not run its methods
                entered[g].append(m)
        return self._passed_on(front, lambda m: (u for g in self.groups.of_method.get(m, ()) for u in entered.pop(g, ())))

    @cached_property
    def _passes_exceptions_to(self):
        """method -> methods that call it and catch nothing, without the calls with many targets"""
        out = defaultdict(list)
        for m, values in enumerate(self.project.values):
            for t in self.calls.implicit.get(m, ()):
                out[t].append(m)
            for i in values.calls:
                if i not in values.swallowed_calls and (m, i) not in self.target_group:
                    for t in self.targets.of(m, i):
                        out[t].append(m)
        return out

    def _passed_on(self, front, more):
        found = set(front)
        while front:
            m = front.pop()
            for u in (*self._passes_exceptions_to.get(m, ()), *more(m)):
                if u not in found:
                    found.add(u)
                    front.append(u)
        return found

    def raises(self, m):
        return m in self._raising[0]

    def can_fail(self, m):
        return m in self._failing

    def can_raise(self, m, i):
        """Can the call end with an exception of the project?"""
        g = self.target_group.get((m, i))
        entered = any(map(self.raises, self.targets.of(m, i))) if g is None else g in self._raising[1]
        return entered or bool(self.raising_groups[self.bundle(m, i)])

    @cached_property
    def raising_groups(self):
        """bundle -> its groups that can end with an exception of the project"""
        return [[g for g in groups if g in self._raising[1]] for groups in self.groups.of_bundle]

    def bundle(self, m, i):
        """Bundle of the groups that a library can run during the call."""
        return self.library.run_by_call.get((m, i), 0)
