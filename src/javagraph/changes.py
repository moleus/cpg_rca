"""Who changes the content of a variable or a field, and which variables and fields hold the same object."""

from collections import defaultdict
from functools import cached_property
from typing import NamedTuple

from .expressions import SUPER, THIS
from .java import CALLS_NOTHING, CHANGES_RECEIVER, FILLS_ARGUMENT, FINAL, IMMUTABLE, WIDER
from .jdk import simple
from .syntax import CONSTRUCTOR
from .types import INHERITED_CONTENT, FieldPlace, VariablePlace


WRITTEN, CHANGED = "written", "changed"     # another object is put into the field; the content of the object is changed
MAY_CHANGE = "may change"                   # code without a source gets the object; nothing says that it changes it
NOTHING_RETURNED = frozenset(), frozenset()


class Change(NamedTuple):
    """A place in the code where the value of a variable or a field is changed."""
    method: int
    sources: tuple
    conditions: tuple
    line: int
    effect: str


class Uses:
    """What the project does with an object that a set of places holds. Thousands of calls use the same sets."""
    __slots__ = ("number", "places", "changes", "passed", "called_on")

    def __init__(self, number, places):
        self.number, self.places = number, places
        self.changes = []           # numbers of the changes of the content of the object
        self.passed = []            # [(method, call, argument)]: the object is an argument there
        self.called_on = []         # [(method, call)] on the object


class Changes:
    def __init__(self, types, targets):
        self.types, self.targets, self.project = types, targets, types.project
        self.every = []                             # number -> Change
        self.writes = defaultdict(list)             # field -> numbers of its assignments
        self.uses = []                              # number -> Uses
        self.uses_of = defaultdict(list)            # place -> Uses of the sets with it
        self._uses_of_set, self._uses_of_holder, self._filled_by = {}, {}, {}
        self._holders, self._shared, self._returned, self._returned_by_targets = {}, {}, {}, {}
        self._unsolved = None                       # methods whose answers in _returned are not finished
        self._put = defaultdict(list)               # field -> [(method, holders of the object that is put there)]
        for m, values in enumerate(self.project.values):
            for owner, name, holders in values.kept:
                place = self.types.place(m, ("field", owner, name))
                if isinstance(place, FieldPlace):
                    self._put[place].append((m, holders))
        for m, values in enumerate(self.project.values):
            self._read_method(m, values)
        for memo in (self._holders, self._shared, self._uses_of_holder, self._returned_by_targets):     # large, and rarely needed again
            memo.clear()

    def is_changed(self, place):
        return place in self.writes or any(uses.changes or uses.passed for uses in self.uses_of.get(place, ()))

    def is_content_changed(self, place):
        return any(uses.changes for uses in self.uses_of.get(place, ()))

    # ---------- changes ----------
    def _add(self, changed, *change):
        """changed: lists that get the number of the new change."""
        for numbers in changed:
            numbers.append(len(self.every))
        if changed:
            self.every.append(Change(*change))

    def _uses_of_places(self, places):
        places = frozenset(places)
        if places not in self._uses_of_set:
            uses = self._uses_of_set[places] = Uses(len(self.uses), places)
            self.uses.append(uses)
            for place in places:
                self.uses_of[place].append(uses)
        return self._uses_of_set[places]

    def _uses(self, m, holder):
        """Uses of the object in the variable, field or call."""
        key = (m, holder)
        if key not in self._uses_of_holder:
            self._uses_of_holder[key] = self._uses_of_places(self.holders(m, holder))
        return self._uses_of_holder[key]

    def _read_method(self, m, values):
        for w in values.writes:
            self._add([self.writes[place] for place in self.types.places(m, ("field", w.owner, w.name))], m, w.sources, w.conditions, w.line, WRITTEN)
        for s in values.stores:
            uses, itself = self._uses(m, s.holder), VariablePlace(m, s.holder[1])
            if itself in uses.places and s.holder[1] not in values.params:      # a local variable has the store as an assignment
                uses = self._uses_of_places(uses.places - {itself})
            self._add([uses.changes], m, s.sources, s.conditions, s.line, CHANGED)
        for i, call in values.calls.items():
            self._read_call(m, i, call)

    def _read_call(self, m, i, call):
        receiver = self._uses(m, call.receiver_holder) if call.receiver_holder else None
        arguments = [(k, self._uses(m, holder)) for k, holder in enumerate(call.arg_holders) if holder]
        if receiver:
            receiver.called_on.append((m, i))
        if self.targets.of(m, i):
            for k, uses in arguments:
                uses.passed.append((m, i, k))
        if not self.targets.is_library(m, i):
            return
        add = lambda uses, sources, effect: self._add([x.changes for x in uses], m, sources, call.conditions, call.line, effect)
        names_change, calls_nothing = call.name.startswith(CHANGES_RECEIVER), call.name in CALLS_NOTHING
        is_changed = receiver and (call.is_statement or names_change)
        if is_changed:
            add([receiver], sum(call.args, ()), CHANGED)
        if self.is_on_this(m, i, call) and (names_change or call.name == CONSTRUCTOR):
            add([self._uses_of_places([FieldPlace(self.project.method_type[m], INHERITED_CONTENT)])], sum(call.args, ()), CHANGED)
        if call.name in FILLS_ARGUMENT:
            add([uses for _, uses in arguments], call.sources, CHANGED)
            arguments = []
        # Code without a source can change what it is given, whatever its name is.
        add([uses for k, uses in arguments if not calls_nothing and self._is_changeable(m, call.arg_shapes[k])], (("call", i),), MAY_CHANGE)
        if receiver and not is_changed and not calls_nothing and self._is_changeable(m, call.receiver):
            add([receiver], (("call", i),), MAY_CHANGE)

    def _is_changeable(self, m, shape):
        name = simple(self.types.type_of(m, shape).name)
        return name not in WIDER and name not in FINAL and name not in IMMUTABLE

    def is_on_this(self, m, i, call):
        """A call of an inherited library method on the object itself."""
        if call.name == CONSTRUCTOR:                        # super(x) of a library class
            return call.receiver == SUPER and not self.targets.of(m, i)
        return not call.receiver_holder and call.receiver in (THIS, SUPER) and (m, i) in self.targets.open

    # ---------- which places hold an object ----------
    def holders(self, m, holder):
        """Variables and fields that hold the object, followed through aliases, fields, getters and containers."""
        key = (m, holder)
        found = self._holders.get(key)
        if found is None:
            found = self._find_holders(m, holder)
            if self._unsolved is None:
                found = frozenset(found)
                found = self._holders[key] = self._shared.setdefault(found, found)      # many names have equal sets
        return found

    def _find_holders(self, m, holder):
        out, seen, front = set(), {(m, holder)}, [(m, holder)]
        while front:
            places, more = self._step(*front.pop())
            out.update(places)
            for x in more:
                if x not in seen:
                    known = self._holders.get(x)
                    if known is not None:
                        out |= known
                    else:
                        front.append(x)
                    seen.add(x)
        return out

    def _step(self, m, holder):
        """(places that hold the object itself, [(method, holder)] of other names of the object)"""
        kind = holder[0]
        if kind == "field":
            place = self.types.place(m, holder)
            return ([place] if place else ()), [(x, h) for x, holders in self._put.get(place, ()) for h in holders]
        if kind == "this":                                  # what its library parent keeps
            return [FieldPlace(self.project.method_type[m], INHERITED_CONTENT)], ()
        values = self.project.values[m]
        if kind == "local":
            return [VariablePlace(m, holder[1])], [(m, h) for h in values.aliases.get(holder[1], ())]
        call = values.calls.get(holder[1])
        return self._step_of_result(m, holder[1], call) if call is not None else (self._returned_by_call(m, holder[1])[0], ())

    def _step_of_result(self, m, i, call):
        if call.name == CONSTRUCTOR:                        # a library wrapper: new BufferedWriter(writer)
            return (), () if self.targets.of(m, i) else [(m, h) for h in call.arg_holders if h]
        fields, parameters = self._returned_by_call(m, i)   # a parameter that is returned: a second name of the argument
        more = [call.arg_holders[min(k, len(call.arg_holders) - 1)] for k in parameters] if call.arg_holders else []
        if self.targets.is_library(m, i):                   # a library call can return a part of its receiver or an argument
            more += [call.receiver_holder, *call.arg_holders]
        return fields, [(m, h) for h in more if h]

    def _returned_by_call(self, m, i):
        """(fields, numbers of parameters) whose object one of the called methods can return"""
        targets = tuple(self.targets.of(m, i))
        if len(targets) == 1:
            return self._returned_by(targets[0])
        found = self._returned_by_targets.get(targets)
        if found is None:
            every = [self._returned_by(t) for t in targets]
            found = frozenset().union(*(fields for fields, _ in every)), frozenset().union(*(parameters for _, parameters in every))
            if self._unsolved is None:
                self._returned_by_targets[targets] = found
        return found

    def _returned_by(self, m):
        """(fields, numbers of parameters) whose object the method can return. Methods that call one another are solved together."""
        if self._unsolved is not None:
            if m not in self._returned:
                self._returned[m] = NOTHING_RETURNED
                self._unsolved.add(m)
            return self._returned[m]
        if m not in self._returned:
            self._returned[m], self._unsolved = NOTHING_RETURNED, {m}
            grew = True
            while grew:
                grew = False
                for x in list(self._unsolved):
                    count, found = len(self._unsolved), self._find_returned(x)
                    grew |= found != self._returned[x] or len(self._unsolved) != count
                    self._returned[x] = found
            self._unsolved = None
        return self._returned[m]

    def _find_returned(self, m):
        places, values = set(), self.project.values[m]
        for holder in values.returned:                      # the arm of ?: that is returned, whatever decides it
            places |= self.holders(m, holder)
        parameters = frozenset(values.params.index(p.name) for p in places if isinstance(p, VariablePlace) and p.method == m and p.name in values.params)
        for value in values.returns:
            for source in value.sources:
                if source[0] == "field":
                    places.add(self.types.place(m, source))
                elif source[0] in ("local", "call") and len(value.sources) == 1:
                    places |= self.holders(m, source)
        return frozenset(p for p in places if isinstance(p, FieldPlace)), parameters

    # ---------- what a method does to its arguments ----------
    def parameter(self, m, k):
        """Name of parameter k, the last one takes all further arguments; None when the method has none."""
        params = self.project.values[m].params
        return params[min(k, len(params) - 1)] if params else None

    def filled_by(self, uses):
        """[(method, call, [(called method, k)])]: calls that get the object as an argument and put something into it, as parameter k."""
        if uses.number not in self._filled_by:
            found = ((m, i, [(t, k) for t in self.targets.of(m, i) if (t, self.parameter(t, k)) in self._filled]) for m, i, k in uses.passed)
            self._filled_by[uses.number] = [x for x in found if x[2]]
        return self._filled_by[uses.number]

    @cached_property
    def _filled(self):
        """(method, parameter) that put something into the object, themselves or through a method that they pass it to."""
        found, givers = set(), defaultdict(list)            # givers: parameter -> Uses of the objects that are passed into it
        for m, values in enumerate(self.project.values):
            found.update((m, name) for name in values.params if self._is_filled_here(m, name))
        for uses in self.uses:
            for parameter in {(t, self.parameter(t, k)) for m, i, k in uses.passed for t in self.targets.of(m, i)}:
                givers[parameter].append(uses)
        front, done = list(found), set()
        while front:
            for uses in givers.get(front.pop(), ()):
                if uses.number not in done:
                    done.add(uses.number)
                    new = {(p.method, p.name) for p in uses.places if isinstance(p, VariablePlace) and p.name in self.project.values[p.method].params} - found
                    found |= new
                    front += new
        return found

    def _is_filled_here(self, m, name):
        place = VariablePlace(m, name)
        return place in self.writes or self.is_content_changed(place) or bool(self.keeps(m, name))

    def keeps(self, m, name):
        """Fields that keep the object of a parameter and whose content is changed through the field."""
        values, parameter = self.project.values[m], ("local", name)

        def is_parameter(holder):
            if holder[0] != "call":
                return holder == parameter
            return holder[1] in values.calls and parameter in values.calls[holder[1]].arg_holders and not self.targets.of(m, holder[1])
        places = [self.types.place(m, ("field", owner, field)) for owner, field, holders in values.kept if any(map(is_parameter, holders))]
        return [p for p in places if isinstance(p, FieldPlace) and self.is_content_changed(p)]
