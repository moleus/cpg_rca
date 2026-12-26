"""Who changes the content of a variable or a field, and which variables and fields hold the same object."""

from collections import defaultdict
from functools import cached_property
from typing import NamedTuple

from .expressions import SUPER, THIS
from .java import CALLS_NOTHING, CHANGES_RECEIVER, FILLS_ARGUMENT, FINAL, IMMUTABLE, WIDER
from .jdk import simple
from .syntax import CONSTRUCTOR
from .types import INHERITED_CONTENT, FieldPlace, VariablePlace


class Change(NamedTuple):
    """A place where the value of a variable or a field is changed."""
    method: int
    sources: tuple
    conditions: tuple
    line: int
    is_content: bool        # the content of the object is changed, not the reference to it
    is_possible: bool = False       # code without a source gets the object; nothing says that it changes it


class Changes:
    def __init__(self, types, targets):
        self.types, self.targets, self.project = types, targets, types.project
        self.of_place = defaultdict(list)           # place -> [Change]
        self.passed = defaultdict(list)             # place -> [(method, call, argument)]: the object is an argument there
        self.called_on = defaultdict(list)          # field -> [(method, call)] on the object in the field
        self._holders, self._returned = {}, {}
        self._unsolved = None                       # methods whose answers in _returned are not finished
        self._put = defaultdict(list)               # field -> [(method, holders of the object that is put there)]
        for m, values in enumerate(self.project.values):
            for owner, name, holders in values.kept:
                place = self.types.place(m, ("field", owner, name))
                if isinstance(place, FieldPlace):
                    self._put[place].append((m, holders))
        for m, values in enumerate(self.project.values):
            self._read_method(m, values)
        self._holders.clear()                       # large, and rarely needed again

    # ---------- changes ----------
    def _read_method(self, m, values):
        for w in values.writes:
            change = Change(m, w.sources, w.conditions, w.line, False)
            for place in self.types.places(m, ("field", w.owner, w.name)):
                self.of_place[place].append(change)
        for s in values.stores:
            change, itself = Change(m, s.sources, s.conditions, s.line, True), VariablePlace(m, s.holder[1])
            for place in self.holders(m, s.holder):
                if place != itself or s.holder[1] in values.params:     # another local variable has the store as an assignment
                    self.of_place[place].append(change)
        for i, call in values.calls.items():
            self._read_call(m, i, call)

    def _read_call(self, m, i, call):
        receivers = self.holders(m, call.receiver_holder) if call.receiver_holder else ()
        for place in receivers:
            if isinstance(place, FieldPlace):
                self.called_on[place].append((m, i))
        if self.targets.of(m, i):
            for k, place in self._held_arguments(m, call):
                self.passed[place].append((m, i, k))
        if not self.targets.is_library(m, i):
            return
        names_change = call.name.startswith(CHANGES_RECEIVER)
        change = Change(m, sum(call.args, ()), call.conditions, call.line, True)
        if self.is_on_this(m, i, call) and (names_change or call.name == CONSTRUCTOR):
            self.of_place[FieldPlace(self.project.method_type[m], INHERITED_CONTENT)].append(change)
        if call.is_statement or names_change:
            for place in receivers:
                self.of_place[place].append(change)
        if call.name in FILLS_ARGUMENT:
            change = change._replace(sources=call.sources)
            for _, place in self._held_arguments(m, call):
                self.of_place[place].append(change)
        if call.name not in CALLS_NOTHING:
            self._add_possible_changes(m, i, call, () if call.is_statement or names_change else receivers)

    def _add_possible_changes(self, m, i, call, receivers):
        """Code without a source can change what it is given, whatever its name is."""
        change = Change(m, (("call", i),), call.conditions, call.line, True, True)
        if receivers and self._is_changeable(m, call.receiver):
            for place in receivers:
                self.of_place[place].append(change)
        for holder, shape in zip(call.arg_holders, call.arg_shapes) if call.name not in FILLS_ARGUMENT else ():
            if holder and self._is_changeable(m, shape):
                for place in self.holders(m, holder):
                    self.of_place[place].append(change)

    def _is_changeable(self, m, shape):
        name = simple(self.types.type_of(m, shape).name)
        return name not in WIDER and name not in FINAL and name not in IMMUTABLE

    def _held_arguments(self, m, call):
        return [(k, place) for k, holder in enumerate(call.arg_holders) if holder for place in self.holders(m, holder)]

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
                self._holders[key] = found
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
        return self._step_of_result(m, holder[1], call) if call is not None else (self._returned_places(m, holder[1]), ())

    def _returned_places(self, m, i):
        return [x for t in self.targets.of(m, i) for x in self._returned_by(t) if not isinstance(x, int)]

    def _step_of_result(self, m, i, call):
        if call.name == CONSTRUCTOR:                        # a library wrapper: new BufferedWriter(writer)
            return (), () if self.targets.of(m, i) else [(m, h) for h in call.arg_holders if h]
        more = []
        for t in self.targets.of(m, i) if call.arg_holders else ():
            for k in self._returned_by(t):
                if isinstance(k, int):                      # the method returns this parameter: a second name of the argument
                    more.append(call.arg_holders[min(k, len(call.arg_holders) - 1)])
        if self.targets.is_library(m, i):                   # a library call can return a part of its receiver or an argument
            more += [call.receiver_holder, *call.arg_holders]
        return self._returned_places(m, i), [(m, h) for h in more if h]

    def _returned_by(self, m):
        """Fields, and numbers of the parameters, whose object the method can return. Methods that call one another are solved together."""
        if self._unsolved is not None:
            if m not in self._returned:
                self._returned[m] = frozenset()
                self._unsolved.add(m)
            return self._returned[m]
        if m not in self._returned:
            self._returned[m], self._unsolved = frozenset(), {m}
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
        out, values = set(), self.project.values[m]
        for holder in values.returned:                      # the arm of ?: that is returned, whatever decides it
            for place in self.holders(m, holder):
                if isinstance(place, FieldPlace):
                    out.add(place)
                elif place.method == m and place.name in values.params:
                    out.add(values.params.index(place.name))
        for value in values.returns:
            for source in value.sources:
                if source[0] == "field":
                    out.add(self.types.place(m, source))
                elif source[0] in ("local", "call") and len(value.sources) == 1:
                    out |= self.holders(m, source)
        return frozenset(x for x in out if isinstance(x, (FieldPlace, int)))

    # ---------- what a method does to its arguments ----------
    def parameter(self, m, k):
        """Name of parameter k, the last one takes all further arguments; None when the method has none."""
        params = self.project.values[m].params
        return params[min(k, len(params) - 1)] if params else None

    def fills(self, m, k):
        """Does the method put something into the object passed as parameter k?"""
        return (m, self.parameter(m, k)) in self._filled

    @cached_property
    def _filled(self):
        """(method, parameter) that put something into the object, themselves or through a method that they pass it to."""
        front, givers = [], defaultdict(list)               # givers: parameter -> parameters passed into it
        for m, values in enumerate(self.project.values):
            for name in values.params:
                place = VariablePlace(m, name)
                if place in self.of_place or self.keeps(m, name):
                    front.append((m, name))
                for u, i, k in self.passed.get(place, ()):
                    for t in self.targets.of(u, i):
                        givers[t, self.parameter(t, k)].append((m, name))
        found = set(front)
        while front:
            for x in givers.get(front.pop(), ()):
                if x not in found:
                    found.add(x)
                    front.append(x)
        return found

    def keeps(self, m, name):
        """Fields that keep the object of a parameter and whose content is changed through the field."""
        values, parameter = self.project.values[m], ("local", name)

        def is_parameter(holder):
            if holder[0] != "call":
                return holder == parameter
            return holder[1] in values.calls and parameter in values.calls[holder[1]].arg_holders and not self.targets.of(m, holder[1])
        places = [self.types.place(m, ("field", owner, field)) for owner, field, holders in values.kept if any(map(is_parameter, holders))]
        return [p for p in places if isinstance(p, FieldPlace) and any(c.is_content for c in self.of_place.get(p, ()))]
