"""Who changes the content of a variable or a field, and which variables and fields hold the same object."""

from collections import Counter, defaultdict
from functools import cached_property, reduce
from operator import or_
from typing import NamedTuple

from .expressions import SUPER, THIS
from .java import CALLS_NOTHING, CHANGES_RECEIVER, FILLS_ARGUMENT, FINAL, IMMUTABLE, WIDER
from .flows import Numbers, connected_groups, members
from .jdk import simple
from .syntax import CONSTRUCTOR
from .types import INHERITED_CONTENT, FieldPlace, VariablePlace


WRITTEN, CHANGED = "written", "changed"     # another object is put into the field; the content of the object is changed
MAY_CHANGE = "may change"                   # code without a source gets the object; nothing says that it changes it


class Places(NamedTuple):
    """Fields and variables that hold one object. There are thousands of sets with thousands of fields, so the fields are bits of a number."""
    fields: int
    variables: frozenset = frozenset()


class Returned(NamedTuple):
    """What a method can return: objects of fields and of its parameters, both as bits."""
    fields: int
    parameters: int


NOTHING = Returned(0, 0)


def all_places(sets):
    return sets[0] if len(sets) == 1 else Places(reduce(or_, [x.fields for x in sets], 0), frozenset().union(*[x.variables for x in sets if x.variables]))


def all_returned(answers):
    return answers[0] if len(answers) == 1 else Returned(reduce(or_, [x.fields for x in answers], 0), reduce(or_, [x.parameters for x in answers], 0))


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
    def __init__(self, types, targets, groups, target_group):
        self.types, self.targets, self.project, self.groups, self.target_group = types, targets, types.project, groups, target_group
        self.every = []                             # number -> Change
        self.writes = defaultdict(list)             # field -> numbers of its assignments
        self.uses = []                              # number -> Uses
        self.uses_of = defaultdict(list)            # place -> Uses of the narrowest sets with it
        self.content_changes = Counter()            # place -> number of changes of the content of its object
        self.calls_on = Counter()                   # place -> number of calls on its object
        self.constants_elsewhere = defaultdict(list)    # field -> changes with a literal in the static initializer of another class
        self._fields = Numbers()
        self._holders, self._made_of, self._uses_of_set = {}, {}, {}
        self._returned = {}                         # method, or ~g for group g -> Returned
        self._users = None                          # while answers in _returned are not final: method or ~g -> methods that used its answer
        self._fields_of_group, self._filled_by, self._fillers = {}, {}, {}
        self._put = defaultdict(list)               # field -> [(method, holders of the object that is put there)]
        for m, values in enumerate(self.project.values):
            for owner, name, holders in values.kept:
                place = self.types.place(m, ("field", owner, name))
                if isinstance(place, FieldPlace):
                    self._put[place].append((m, holders))
        for m, values in enumerate(self.project.values):
            self._read_method(m, values)
        self._count_uses()
        for memo in (self._holders, self._made_of, self._uses_of_set, self._fields_of_group):       # large, and rarely needed again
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
        size = lambda places: places.fields.bit_count() + len(places.variables)
        changed, called = Counter(), Counter()                  # fields as bits -> count: thousands of sets differ only in their variables
        for places, uses in sorted(self._uses_of_set.items(), key=lambda x: -size(x[0])):       # wider sets first
            for found, of_fields, counts in ((uses.changes, changed, self.content_changes), (uses.called_on, called, self.calls_on)):
                if found:
                    of_fields[places.fields] += len(found)
                    counts.update(dict.fromkeys(places.variables, len(found)))
            for number in uses.changes:
                t = self.constant_class(number)
                for place in self.listed(places) if t >= 0 else ():
                    if isinstance(place, FieldPlace) and place.owner != t:
                        self.constants_elsewhere[place].append(number)
            uses.is_changed = bool(uses.changes) or any(x.is_changed for x in uses.wider)
            uses.is_passed = bool(uses.passed) or any(x.is_passed for x in uses.wider)
            uses.is_called = bool(uses.called_on) or any(x.is_called for x in uses.wider)
        for of_fields, counts in ((changed, self.content_changes), (called, self.calls_on)):
            for fields, count in of_fields.items():
                for k in members(fields):
                    counts[self._fields.listed[k]] += count

    # ---------- changes ----------
    def _add(self, changed, *change):
        """changed: lists that get the number of the new change."""
        for numbers in changed:
            numbers.append(len(self.every))
        if changed:
            self.every.append(Change(*change))

    def _uses(self, places):
        """Uses of a set of places."""
        waiting = [places] if places not in self._uses_of_set else ()
        while waiting:
            found = waiting[-1]
            _, own, parts = self._made_of.get(found, (found, found, ()))
            missing = [part for part in parts if part not in self._uses_of_set]
            if missing:
                waiting += missing
                continue
            waiting.pop()
            if found not in self._uses_of_set:
                uses = self._uses_of_set[found] = Uses(len(self.uses), self.listed(own), [self._uses_of_set[part] for part in parts])
                self.uses.append(uses)
                for place in uses.own:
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
            add([self._uses(self._set_of(self._inherited_content(m)))], sum(call.args, ()), CHANGED)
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
    def listed(self, places):
        return [*map(self._fields.listed.__getitem__, members(places.fields)), *places.variables]

    def _bit(self, field):
        return 1 << self._fields[field]

    def _inherited_content(self, m):
        return Places(self._bit(FieldPlace(self.project.method_type[m], INHERITED_CONTENT)))

    def holders(self, m, holder):
        """Places that hold the object, followed through aliases, fields, getters and containers."""
        if self._users is not None:
            return self._find_holders((m, holder))          # the answer is not final
        known, steps = self._holders, {}

        def following(name):
            steps[name] = self._step(*name)
            return iter([x for x in steps[name][1] if x not in known])
        for group in connected_groups([(m, holder)], following) if (m, holder) not in known else ():
            own, parts = [], {}
            for name in group:
                places, others = steps[name]
                if places.fields & places.fields - 1:       # more than one field: all that a call can return
                    parts[self._set_of(places)] = None
                else:
                    own.append(places)
                parts.update((known[x], None) for x in others if x in known)
            known.update(dict.fromkeys(group, self._set_of(all_places(own), parts)))
        return known[m, holder]

    def _set_of(self, own, parts=()):
        """The places and those of the narrower sets; equal sets are one object."""
        if not parts:
            return self._made_of.setdefault(own, (own, own, ()))[0]
        narrower = all_places(list(parts))
        found = all_places((own, narrower))
        if found not in self._made_of:
            is_wider = all(part != found for part in parts)
            rest = Places(own.fields & ~narrower.fields, own.variables - narrower.variables)
            self._made_of[found] = (found, rest, list(parts)) if is_wider else (found, found, ())
        return self._made_of[found][0]

    def _find_holders(self, name):
        found, seen, front = [], {name}, [name]
        while front:
            places, more = self._step(*front.pop())
            found.append(places)
            for x in more:
                if x in self._holders:
                    found.append(self._holders[x])
                elif x not in seen:
                    front.append(x)
                seen.add(x)
        return all_places(found)

    def _step(self, m, holder):
        """(places that hold the object itself, [(method, holder)] of other names of the object)"""
        kind = holder[0]
        if kind == "field":
            place = self.types.place(m, holder)
            held = Places(self._bit(place)) if isinstance(place, FieldPlace) else Places(0, frozenset((place,) if place else ()))
            return held, [(x, h) for x, holders in self._put.get(place, ()) for h in holders]
        if kind == "this":                                  # what its library parent keeps
            return self._inherited_content(m), ()
        values = self.project.values[m]
        if kind == "local":
            return Places(0, frozenset((VariablePlace(m, holder[1]),))), [(m, h) for h in values.aliases.get(holder[1], ())]
        call = values.calls.get(holder[1])
        return self._step_of_result(m, holder[1], call) if call is not None else (Places(self._returned_by_call(m, holder[1]).fields), ())

    def _step_of_result(self, m, i, call):
        if call.name == CONSTRUCTOR:                        # a library wrapper: new BufferedWriter(writer)
            return Places(0), () if self.targets.of(m, i) else [(m, h) for h in call.arg_holders if h]
        fields, parameters = self._returned_by_call(m, i)   # a parameter that is returned: a second name of the argument
        more = [call.arg_holders[min(k, len(call.arg_holders) - 1)] for k in members(parameters)] if call.arg_holders else []
        if self.targets.is_library(m, i):                   # a library call can return a part of its receiver or an argument
            more += [call.receiver_holder, *call.arg_holders]
        return Places(fields), [(m, h) for h in more if h]

    def _returned_by_call(self, m, i):
        """What one of the called methods can return."""
        group = self.target_group.get((m, i))
        if group is None:
            return all_returned([self._returned_by(t) for t in self.targets.of(m, i)])
        if self._users is None and group not in self._fields_of_group:          # the set of the group is wider than the sets of its methods
            every = dict.fromkeys(self._returned_by(t).fields for t in self.groups.methods[group])
            self._fields_of_group[group] = self._set_of(Places(0), [self._set_of(Places(fields)) for fields in every if fields])
        return self._returned_by(~group)

    def _returned_by(self, called):
        """Returned for a method, or for all methods of group g when it is ~g."""
        if self._users is not None:
            self._add_unsolved(called)
            if called in self._users:
                self._users[called].add(self._solving)
        elif called not in self._returned:
            self._solve(called)
        return self._returned[called]

    def _add_unsolved(self, called):
        if called not in self._returned:
            self._returned[called], self._users[called], self._front[called] = NOTHING, set(), None

    def _solve(self, called):
        """Methods that call one another are solved together: an answer that grows is given again to all who used it."""
        self._users, self._front = {}, {}
        self._add_unsolved(called)
        while self._front:
            front, self._front = self._front, {}
            for self._solving in front:
                self._front.pop(self._solving, None)        # it sees what has grown in this round already
                found = self._find_returned(self._solving)
                if found != self._returned[self._solving]:
                    self._returned[self._solving] = found
                    self._front.update(dict.fromkeys(self._users[self._solving]))
                    self._front.update(dict.fromkeys(~g for g in self.groups.of_method.get(self._solving, ()) if ~g in self._users))
        self._users = None

    def _find_returned(self, called):
        if called < 0:                                      # many calls enter the same thousands of methods
            methods = self.groups.methods[~called]
            for t in methods:
                self._add_unsolved(t)
            return all_returned([self._returned[t] for t in methods])
        m, values = called, self.project.values[called]
        held = all_places([self.holders(m, holder) for holder in values.returned])          # the arm of ?: that is returned, whatever decides it
        fields = held.fields
        parameters = {values.params.index(p.name) for p in held.variables if p.method == m and p.name in values.params}
        for value in values.returns:
            for source in value.sources:
                if source[0] == "field":
                    place = self.types.place(m, source)
                    fields |= self._bit(place) if isinstance(place, FieldPlace) else 0
                elif source[0] in ("local", "call") and len(value.sources) == 1:
                    fields |= self.holders(m, source).fields
        return Returned(fields, sum(1 << k for k in parameters))

    # ---------- what a method does to its arguments ----------
    def parameter(self, m, k):
        """Name of parameter k, the last one takes all further arguments; None when the method has none."""
        params = self.project.values[m].params
        return params[min(k, len(params) - 1)] if params else None

    def filled_by(self, uses):
        """[(method, call, k)]: calls that get the object as argument k and put something into it."""
        if uses.number not in self._filled_by:
            self._filled_by[uses.number] = [(m, i, k) for m, i, k in uses.passed if self.fillers(self.targets.of(m, i), k, self.target_group.get((m, i)))]
        return self._filled_by[uses.number]

    def fillers(self, methods, k, group=None):
        """Those of the methods that put something into their parameter k. The answer for a group is kept."""
        if (group, k) in self._fillers:
            return self._fillers[group, k]
        found = [t for t in methods if (t, self.parameter(t, k)) in self._filled]
        if group is not None:
            self._fillers[group, k] = found
        return found

    @cached_property
    def _filled(self):
        """(method, parameter) that put something into the object, themselves or through a method that they pass it to."""
        found, given = set(), defaultdict(lambda: defaultdict(list))        # method or ~g for group g -> {k: Uses of the objects that it gets as argument k}
        for m, values in enumerate(self.project.values):
            found.update((m, name) for name in values.params if self._is_filled_here(m, name))
        for uses in self.uses:
            for m, i, k in uses.passed:
                group = self.target_group.get((m, i))
                for called in self.targets.of(m, i) if group is None else (~group,):
                    given[called][k].append(uses)
        front, done = list(found), set()
        while front:
            sets = self._take_given(given, *front.pop())
            while sets:
                uses = sets.pop()
                if uses.number not in done:
                    done.add(uses.number)
                    sets += uses.parts
                    new = {(p.method, p.name) for p in uses.own if isinstance(p, VariablePlace) and p.name in self.project.values[p.method].params} - found
                    found |= new
                    front += new
        return found

    def _take_given(self, given, m, name):
        """Uses of the objects that a call gives to the parameter. They are taken out of `given`, once is enough."""
        params, out = self.project.values[m].params, []
        first = params.index(name)
        for called in (m, *(~g for g in self.groups.of_method.get(m, ()))):
            passed = given.get(called, ())
            for k in [k for k in passed if k == first or k > first == len(params) - 1]:
                out += passed.pop(k)
        return out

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
