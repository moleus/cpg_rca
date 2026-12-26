"""Who changes the content of a variable or a field, and which variables and fields hold the same object."""

from collections import Counter, defaultdict
from functools import cached_property
from typing import NamedTuple

from .expressions import SUPER, THIS
from .java import CALLS_NOTHING, CHANGES_RECEIVER, FILLS_ARGUMENT, FINAL, IMMUTABLE, WIDER
from .flows import connected_groups
from .jdk import simple
from .syntax import CONSTRUCTOR
from .types import INHERITED_CONTENT, FieldPlace, VariablePlace


WRITTEN, CHANGED = "written", "changed"     # another object is put into the field; the content of the object is changed
MAY_CHANGE = "may change"                   # code without a source gets the object; nothing says that it changes it
NOTHING_RETURNED = frozenset(), frozenset()
union = frozenset().union


class Change(NamedTuple):
    """A place in the code where the value of a variable or a field is changed."""
    method: int
    sources: tuple
    conditions: tuple
    line: int
    effect: str


class Uses:
    """What the project does with the object that a set of places holds. A field can be in thousands of such sets, one for every variable that got the object
    from it, so a set is kept as its own places and the narrower sets that it includes, and a place leads to its set and from there to the wider ones."""
    __slots__ = ("number", "own", "parts", "wider", "changes", "passed", "called_on", "is_changed", "is_passed", "is_called")

    def __init__(self, number, own, parts):
        self.number, self.own, self.parts, self.wider = number, own, parts, []
        self.changes = []           # numbers of the changes of the content of the object
        self.passed = []            # [(method, call, argument)]: the object is an argument there
        self.called_on = []         # [(method, call)] on the object
        self.is_changed = self.is_passed = self.is_called = False       # by this set or by a wider one

    def is_of_one_place(self):
        return not self.wider and not self.parts and len(self.own) == 1


class Changes:
    def __init__(self, types, targets):
        self.types, self.targets, self.project = types, targets, types.project
        self.every = []                             # number -> Change
        self.writes = defaultdict(list)             # field -> numbers of its assignments
        self.uses = []                              # number -> Uses
        self.uses_of = defaultdict(list)            # place -> Uses of the narrowest sets with it
        self.content_changes = Counter()            # place -> number of changes of the content of its object
        self.calls_on = Counter()                   # place -> number of calls on its object
        self.constants_elsewhere = defaultdict(list)    # field -> changes with a literal in the static initializer of another class
        self._holders, self._made_of, self._uses_of_set = {}, {}, {}
        self._returned, self._returned_by_targets, self._filled_by = {}, {}, {}
        self._unsolved = None                       # while answers in _returned are not final: whose answer -> who used it
        self._put = defaultdict(list)               # field -> [(method, holders of the object that is put there)]
        for m, values in enumerate(self.project.values):
            for owner, name, holders in values.kept:
                place = self.types.place(m, ("field", owner, name))
                if isinstance(place, FieldPlace):
                    self._put[place].append((m, holders))
        for m, values in enumerate(self.project.values):
            self._read_method(m, values)
        self._count_uses()
        for memo in (self._holders, self._made_of, self._uses_of_set, self._returned_by_targets):       # large, and rarely needed again
            memo.clear()

    def is_changed(self, place):
        return place in self.writes or any(uses.is_changed or uses.is_passed for uses in self.uses_of.get(place, ()))

    def constant_class(self, number):
        """The class whose static initializer writes a literal, -1 for other changes. Whenever the class is loaded, its field has the same value."""
        change = self.every[number]
        decl = self.project.methods[change.method]
        is_constant = decl.is_initializer and decl.is_static and not change.sources and not change.conditions
        return self.project.method_type[change.method] if is_constant else -1

    def _count_uses(self):
        for places, uses in sorted(self._uses_of_set.items(), key=lambda x: -len(x[0])):        # wider sets first
            for place in places if uses.changes else ():
                self.content_changes[place] += len(uses.changes)
            for place in places if uses.called_on else ():
                self.calls_on[place] += len(uses.called_on)
            for number in uses.changes:
                t = self.constant_class(number)
                for place in places if t >= 0 else ():
                    if isinstance(place, FieldPlace) and place.owner != t:
                        self.constants_elsewhere[place].append(number)
            uses.is_changed = bool(uses.changes) or any(x.is_changed for x in uses.wider)
            uses.is_passed = bool(uses.passed) or any(x.is_passed for x in uses.wider)
            uses.is_called = bool(uses.called_on) or any(x.is_called for x in uses.wider)

    # ---------- changes ----------
    def _add(self, changed, *change):
        """changed: lists that get the number of the new change."""
        for numbers in changed:
            numbers.append(len(self.every))
        if changed:
            self.every.append(Change(*change))

    def _uses(self, places):
        """Uses of a set of places."""
        waiting = [places]
        while waiting:
            found = waiting[-1]
            _, own, parts = self._made_of.get(found, (found, found, ()))
            missing = [part for part in parts if part not in self._uses_of_set]
            if missing:
                waiting += missing
                continue
            waiting.pop()
            if found not in self._uses_of_set:
                uses = self._uses_of_set[found] = Uses(len(self.uses), own, [self._uses_of_set[part] for part in parts])
                self.uses.append(uses)
                for place in own:
                    self.uses_of[place].append(uses)
                for part in uses.parts:
                    part.wider.append(uses)
        return self._uses_of_set[places]

    def _read_method(self, m, values):
        for w in values.writes:
            self._add([self.writes[place] for place in self.types.places(m, ("field", w.owner, w.name))], m, w.sources, w.conditions, w.line, WRITTEN)
        for s in values.stores:
            self._add([self._uses(self.holders(m, s.holder)).changes], m, s.sources, s.conditions, s.line, CHANGED)
            if s.holder[0] == "local" and s.holder[1] not in values.params:
                self.content_changes[VariablePlace(m, s.holder[1])] -= 1        # a local variable has the store as an assignment, once is enough
        for i, call in values.calls.items():
            self._read_call(m, i, call)

    def _read_call(self, m, i, call):
        receiver = self._uses(self.holders(m, call.receiver_holder)) if call.receiver_holder else None
        arguments = [(k, self._uses(self.holders(m, holder))) for k, holder in enumerate(call.arg_holders) if holder]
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
            add([self._uses(self._set_of([FieldPlace(self.project.method_type[m], INHERITED_CONTENT)]))], sum(call.args, ()), CHANGED)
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
        if self._unsolved is not None:
            return self._find_holders((m, holder))          # the answer is not final
        known, steps = self._holders, {}

        def following(name):
            steps[name] = self._step(*name)
            return iter([x for x in steps[name][1] if x not in known])
        for group in connected_groups([(m, holder)], following) if (m, holder) not in known else ():
            own, parts = set(), {}
            for name in group:
                places, others = steps[name]
                if len(places) > 1:                         # all that a call can return
                    parts[self._set_of(places)] = None
                else:
                    own.update(places)
                parts.update((known[x], None) for x in others if x in known)
            known.update(dict.fromkeys(group, self._set_of(own, parts)))
        return known[m, holder]

    def _set_of(self, own, parts=()):
        """The set of the places and of the narrower sets; equal sets are one object."""
        found = frozenset(own).union(*parts) if parts else frozenset(own)
        if found not in self._made_of:
            is_wider = all(len(part) < len(found) for part in parts)
            self._made_of[found] = (found, frozenset(own).difference(*parts), list(parts)) if is_wider else (found, found, ())
        return self._made_of[found][0]

    def _find_holders(self, name):
        out, seen, front = set(), {name}, [name]
        while front:
            places, more = self._step(*front.pop())
            out.update(places)
            for x in more:
                if x in self._holders:
                    out |= self._holders[x]
                elif x not in seen:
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
        if self._unsolved is not None:
            return self._returned_by(targets)
        if targets not in self._returned_by_targets:
            every = [self._returned_by(t) for t in targets]
            self._returned_by_targets[targets] = self._set_of((), dict.fromkeys(fields for fields, _ in every)), union(*(parameters for _, parameters in every))
        return self._returned_by_targets[targets]

    def _returned_by(self, called):
        """(fields, numbers of parameters) whose object can be returned by the method, or by one of a tuple of methods."""
        if called not in self._returned:
            if self._unsolved is None:
                self._solve(called)
            else:
                self._add_unsolved(called)
        if self._unsolved is not None and called in self._unsolved:
            self._unsolved[called].add(self._solving)
        return self._returned[called]

    def _add_unsolved(self, called):
        self._returned[called], self._unsolved[called], self._front[called] = NOTHING_RETURNED, set(), None

    def _solve(self, called):
        """Methods that call one another are solved together: an answer that grows is given again to all who used it."""
        self._unsolved, self._front = {}, {}
        self._add_unsolved(called)
        while self._front:
            front, self._front = self._front, {}
            for self._solving in front:
                self._front.pop(self._solving, None)        # it sees what has grown in this round already
                found = self._find_returned(self._solving)
                if found != self._returned[self._solving]:
                    self._returned[self._solving] = found
                    self._front.update(dict.fromkeys(self._unsolved[self._solving]))
        self._unsolved = None

    def _find_returned(self, called):
        if isinstance(called, tuple):
            every = [self._returned_by(t) for t in called]
            return union(*(fields for fields, _ in every)), union(*(parameters for _, parameters in every))
        m, places, values = called, set(), self.project.values[called]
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
            sets = list(givers.get(front.pop(), ()))
            while sets:
                uses = sets.pop()
                if uses.number not in done:
                    done.add(uses.number)
                    sets += uses.parts
                    new = {(p.method, p.name) for p in uses.own if isinstance(p, VariablePlace) and p.name in self.project.values[p.method].params} - found
                    found |= new
                    front += new
        return found

    def _is_filled_here(self, m, name):
        place = VariablePlace(m, name)
        return place in self.writes or place in self.content_changes or bool(self.keeps(m, name))

    def keeps(self, m, name):
        """Fields that keep the object of a parameter and whose content is changed through the field."""
        values, parameter = self.project.values[m], ("local", name)

        def is_parameter(holder):
            if holder[0] != "call":
                return holder == parameter
            return holder[1] in values.calls and parameter in values.calls[holder[1]].arg_holders and not self.targets.of(m, holder[1])
        places = [self.types.place(m, ("field", owner, field)) for owner, field, holders in values.kept if any(map(is_parameter, holders))]
        return [p for p in places if isinstance(p, FieldPlace) and p in self.content_changes]
