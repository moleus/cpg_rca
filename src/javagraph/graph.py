"""The graph of a project: who calls a method, who changes a field or an object. Built from source text, nothing is compiled."""

from collections import defaultdict


from .calls import Calls
from .java import CHANGES_RECEIVER, FILLS_ARGUMENT, PART_OF_OBJECT, SAME_ELEMENTS
from .library import Library

from .syntax import CONSTRUCTOR, EMPTY_FILE, SyntaxTree
from .types import FieldPlace, Targets, Types, VariablePlace
from .values import EMPTY_VALUES, NOTHING, read_values

MAX_LISTED_TARGETS = 4          # a call with more targets is kept as a group


def parse(data):
    """(SourceFile, [MethodValues]) of one file; empty for a file that cannot be read."""
    try:
        tree = SyntaxTree(data)
        source = tree.source_file()
    except (RecursionError, AttributeError, IndexError, TypeError):         # the parser leaves holes in the tree of a broken file
        return EMPTY_FILE, []
    try:
        return source, read_values(tree)
    except (RecursionError, AttributeError, IndexError, TypeError):
        return source, [EMPTY_VALUES] * len(source.methods)


class Change:
    """A place where the value of a variable or a field, or the content of the object in it, is changed."""
    __slots__ = ("method", "sources", "conditions", "line", "is_content")

    def __init__(self, method, sources, conditions, line, is_content):
        self.method, self.sources, self.conditions, self.line, self.is_content = method, sources, conditions, line, is_content


class Graph:
    def __init__(self, project):
        self.project = project
        self.targets = Targets(project)
        self.types = Types(project, self.targets)
        self.calls = Calls(project, self.types, self.targets)
        self.library = Library(project, self.types, self.targets, self.calls)
        self.groups = self.library.groups
        self.callers = defaultdict(list)            # method -> [(method, call)], call is -1 for what a constructor runs without a written call
        self.changes = defaultdict(list)            # place -> [Change]
        self.passed = defaultdict(list)             # place -> [(method, call, argument)]
        self.called_on = defaultdict(list)          # field -> [(method, call)] on the object in the field
        self._getters, self._fills, self._raises = {}, {}, {}
        self._index_callers()
        for m in range(len(project.methods)):
            self._index_changes(m)

    def _index_callers(self):
        for m, run in self.calls.implicit.items():
            for t in run:
                self.callers[t].append((m, -1))
        for m, targets in enumerate(self.targets.of_method):
            for i, ts in enumerate(targets):
                if len(ts) > MAX_LISTED_TARGETS:
                    self.groups.callers[self.groups.id_of(ts)].append((m, i))
                else:
                    for t in ts:
                        self.callers[t].append((m, i))

    def _index_changes(self, m):
        values = self.project.values[m]
        for w in values.writes:
            place = self.types.place(m, ("field", w.owner, w.name))
            if place:
                self.changes[place].append(Change(m, w.sources, w.conditions, w.line, False))
        for s in values.stores:
            for place in self.holders(m, s.holder):
                if place != VariablePlace(m, s.holder[1]) or s.holder[1] in values.params:      # other local variables have the store as an assignment
                    self.changes[place].append(Change(m, s.sources, s.conditions, s.line, True))
        for i, call in values.calls.items():
            self._index_call(m, i, call)

    def _index_call(self, m, i, call):
        receivers = self.holders(m, call.receiver_holder) if call.receiver_holder else ()
        for place in receivers:
            if isinstance(place, FieldPlace):
                self.called_on[place].append((m, i))
        if self.targets.of(m, i):
            for k, place in self._held_arguments(m, call):
                self.passed[place].append((m, i, k))
            if (m, i) not in self.targets.open:
                return
        content = NOTHING.union(*call.args)
        if call.is_statement or call.name.startswith(CHANGES_RECEIVER):
            for place in receivers:
                self.changes[place].append(Change(m, content, call.conditions, call.line, True))
        if call.name in FILLS_ARGUMENT:
            for _, place in self._held_arguments(m, call):
                self.changes[place].append(Change(m, content | call.receiver_sources, call.conditions, call.line, True))

    def _held_arguments(self, m, call):
        return [(k, place) for k, holder in enumerate(call.arg_holders) if holder for place in self.holders(m, holder)]

    # ---------- which places hold an object ----------
    def holders(self, m, holder, depth=0):
        """Variables and fields that hold the object, followed through local aliases, getters and containers."""
        if depth > 4:
            return set()
        if holder[0] == "field":
            place = self.types.place(m, holder)
            return {place} if place else set()
        values = self.project.values[m]
        if holder[0] == "local":
            out = {VariablePlace(m, holder[1])}
            for a in values.assignments.get(holder[1], ()):
                if len(a.sources) == 1:
                    (source,) = a.sources
                    if source[0] in ("local", "field", "call") and source != holder:
                        out |= self.holders(m, source, depth + 1)
            return out
        return self._holders_of_result(m, holder[1], values.calls.get(holder[1]), depth)

    def _holders_of_result(self, m, i, call, depth):
        targets, out = self.targets.of(m, i), set()
        if call is not None and call.name == CONSTRUCTOR:
            for holder in call.arg_holders if not targets else ():          # a library wrapper: new BufferedWriter(writer)
                if holder:
                    out |= self.holders(m, holder, depth + 1)
            return out
        for t in targets[:8]:
            out |= self._returned_fields(t)
        is_library = not targets or (m, i) in self.targets.open
        if is_library and call is not None and call.receiver_holder and (call.name in SAME_ELEMENTS or call.name.startswith(PART_OF_OBJECT)):
            out |= self.holders(m, call.receiver_holder, depth + 1)
        return out

    def _returned_fields(self, m):
        """Fields whose object the method returns."""
        if m not in self._getters:
            self._getters[m] = set()
            out = set()
            for value in self.project.values[m].returns:
                for source in value.sources:
                    if source[0] == "field" and len(value.sources) <= 2:
                        place = self.types.place(m, source)
                        out |= {place} if isinstance(place, FieldPlace) else set()
                    elif source[0] in ("local", "call") and len(value.sources) == 1:
                        out |= {p for p in self.holders(m, source, 2) if isinstance(p, FieldPlace)}
            self._getters[m] = out
        return self._getters[m]

    # ---------- what a method does to its arguments and callers ----------
    def parameter(self, m, k):
        """Name of parameter k, the last one takes all further arguments; None when the method has none."""
        params = self.project.values[m].params
        return params[min(k, len(params) - 1)] if params else None

    def fills(self, m, k):
        """Does the method put something into the object passed as parameter k?"""
        key = (m, k)
        if key not in self._fills:
            self._fills[key] = False
            name = self.parameter(m, k)
            if name is not None:
                place = VariablePlace(m, name)
                self._fills[key] = place in self.changes or bool(self.keeps(m, name)) or any(
                    self.fills(t, j) for u, i, j in self.passed.get(place, ()) for t in self.targets.of(u, i))
        return self._fills[key]

    def keeps(self, m, name):
        """Fields that keep the object of a parameter and whose content is changed through the field."""
        out = []
        for w in self.project.values[m].writes:
            if w.sources == {("local", name)}:
                place = self.types.place(m, ("field", w.owner, w.name))
                if isinstance(place, FieldPlace) and any(c.is_content for c in self.changes.get(place, ())):
                    out.append(place)
        return out

    def raises(self, m):
        """Can the method throw an exception of its own, directly or through its calls?"""
        if m not in self._raises:
            self._raises[m] = False
            values = self.project.values[m]
            self._raises[m] = bool(values.throws) or any(self.raises(t) for i in values.calls for t in self.targets.of(m, i)[:8])
        return self._raises[m]
