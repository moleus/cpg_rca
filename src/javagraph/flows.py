"""Where objects go: from a variable, a field or a call to the next place that holds the same object. Two things are followed along these flows:
project objects that a library object got (the library can call them later), and functions (a call on the object runs the function).

A place is a FieldPlace, a VariablePlace, a call (method, index) or the result ("result", method). Sets are bits of a number.
"""

from collections import defaultdict

from .expressions import THIS
from .java import CHANGES_RECEIVER, FINAL, RUNS_NO_FUNCTION, WIDER
from .jdk import simple
from .types import FieldPlace, VariablePlace
from .values import METHOD_REFERENCE

CONTAINERS = {"Collection", "Map", "Iterable", "Iterator", "Optional", "Stream"}


class Flows:
    def __init__(self, types, targets):
        self.types, self.targets, self.project = types, targets, types.project
        self.next = defaultdict(set)            # place -> places that hold the same object after it
        for m, values in enumerate(self.project.values):
            for i, call in values.calls.items():
                self._read_call(m, i, call)
            self._read_assignments(m, values)

    def place(self, m, holder):
        """None for `this`: no flow of a library object goes through it."""
        return (m, holder[1]) if holder[0] == "call" else None if holder == THIS else self.types.place(m, holder)

    def places_of(self, m, holders):
        return [place for place in (self.place(m, holder) for holder in holders if holder) if place]

    def parameter(self, m, k):
        params = self.project.values[m].params
        return VariablePlace(m, params[min(k, len(params) - 1)]) if params else None

    def _read_call(self, m, i, call):
        if self.targets.is_library(m, i):
            for place in self.places_of(m, (*call.arg_holders, call.receiver_holder)):
                self.next[place].add((m, i))
            if call.receiver_holder and (call.is_statement or call.name.startswith(CHANGES_RECEIVER)):
                self.next[m, i].update(self.places_of(m, [call.receiver_holder]))
            return
        targets = self.targets.of(m, i)
        for t in targets:
            self.next["result", t].add((m, i))
        for k, holder in enumerate(call.arg_holders):
            for place in self.places_of(m, [holder]):
                self.next[place].update(filter(None, (self.parameter(t, k) for t in targets)))

    def _read_assignments(self, m, values):
        for place, sources in self.assigned(m, values):
            for origin in self.places_of(m, [s for s in sources if s[0] in ("call", "local", "field")]):
                self.next[origin].add(place)

    def assigned(self, m, values):
        """(place, sources of what is put there)"""
        for w in values.writes:
            place = self.types.place(m, ("field", w.owner, w.name))
            if place:
                yield place, w.sources
        for name, found in values.assignments.items():
            for a in found:
                yield VariablePlace(m, name), a.sources
        for a in values.returns:
            yield ("result", m), a.sources

    def spread(self, bits, fits=None):
        """Carry the sets from place to place, only to the places that fit. Places that reach one another have one set, and every flow is followed once."""
        checked = {}

        def following(place):
            for to in self.next.get(place, ()):
                if fits and to not in checked:
                    checked[to] = fits(to)
                if not fits or checked[to]:
                    yield to
        for group in reversed(connected_groups(list(bits), following)):         # a group comes before the groups that it flows into
            total = 0
            for place in group:
                total |= bits.get(place, 0)
            for place in group if total else ():
                bits[place] = total
                for to in following(place):
                    if total & ~bits[to]:
                        bits[to] |= total

    def can_hold_library_object(self, place):
        project, names, m = self.project, self.types.names, -1
        if isinstance(place, FieldPlace):
            field = project.types[place.owner].fields.get(place.name)
            name, scope = field.name if field else "", place.owner
        elif isinstance(place, VariablePlace):
            m = place.method
            name, _, scope = self.types.type_of(m, ("local", place.name))
        elif place[0] == "result":
            m = place[1]
            name, scope = project.methods[m].returns.name, project.method_type[m]
        else:
            return True
        return name not in WIDER and name not in FINAL and name != "void" and (not name or names.class_named(name, scope, m) < 0)


def connected_groups(starts, following):
    """Groups of nodes that reach one another, every group after the groups that it reaches (Tarjan)."""
    order, low, stack, on_stack, groups = {}, {}, [], set(), []

    def enter(node):
        order[node] = low[node] = len(order)
        stack.append(node)
        on_stack.add(node)
        path.append((node, following(node)))
    for start in starts:
        path = []
        if start not in order:
            enter(start)
        while path:
            node, rest = path[-1]
            to = next(rest, None)
            if to is None:
                path.pop()
                if path:
                    low[path[-1][0]] = min(low[path[-1][0]], low[node])
                if low[node] == order[node]:            # the first node of its group
                    group = [stack.pop()]
                    while group[-1] != node:
                        group.append(stack.pop())
                    on_stack.difference_update(group)
                    groups.append(group)
            elif to not in order:
                enter(to)
            elif to in on_stack:
                low[node] = min(low[node], order[to])
    return groups


def held_by_library_objects(flows, classes_handed):
    """place -> project classes whose objects the library object there got and can call. classes_handed(m, shape): classes of an argument."""
    bits, bits_of, project = defaultdict(int), {}, flows.project
    for m, values in enumerate(project.values):
        for i, call in values.calls.items():
            for shape in call.arg_shapes if flows.targets.is_library(m, i) else ():
                handed = classes_handed(m, shape)
                if handed:
                    if id(handed) not in bits_of:           # the same list is given for many arguments
                        bits_of[id(handed)] = handed, sum(1 << t for t in set(handed))
                    bits[m, i] |= bits_of[id(handed)][1]
    flows.spread(bits, flows.can_hold_library_object)
    lists = {b: members(b) for b in set(bits.values())}
    return {place: lists[b] for place, b in bits.items() if b}


def members(bits):
    """Numbers of the bits that are set."""
    digits, out = bin(bits)[:1:-1], []
    k = digits.find("1")
    while k >= 0:
        out.append(k)
        k = digits.find("1", k + 1)
    return out


class Numbers(dict):
    """thing -> its number; a new one gets the next number."""

    def __init__(self):
        super().__init__()
        self.listed = []            # number -> thing

    def __missing__(self, thing):
        n = self[thing] = len(self.listed)
        self.listed.append(thing)
        return n


class Functions:
    """Functions in variables, fields and collections. A call on an object that holds a function runs it with the arguments of the call.
    Thousands of functions share the calls that run them, so the calls are kept once for every set of functions, and the sets that hold a lambda, a family,
    once for all lambdas that are in the same sets."""

    def __init__(self, flows):
        self.flows, self.types, self.targets, self.project = flows, flows.types, flows.targets, flows.project
        self.parameters = {}                    # (method, name) -> (lambda, k): the variable is parameter k of the lambda
        for m, values in enumerate(self.project.values):
            for f, names in enumerate(values.functions):
                self.parameters.update({(m, name): (f, k) for k, name in enumerate(names)})
        self.calls = []                         # set -> [(method, call)] that can run its functions
        self.walked = []                        # set -> [(method, call)] of a library that walks over the receiver and gives its elements to the functions
        self._sets, self._sets_of = {}, defaultdict(list)       # functions as bits -> (set, project methods among them); lambda (method, number) -> sets
        self._number, self._bits = {}, defaultdict(int)         # function -> its bit; place -> functions as bits
        for m, values in enumerate(self.project.values):
            for place, function in self._put(m, values):
                self._bits[place] |= 1 << self._number.setdefault(function, len(self._number))
        self._functions = list(self._number)
        self._run_by_call = {}                  # (set, targets of a call) -> methods that the call enters
        if self._functions:
            flows.spread(self._bits)
            for m, values in enumerate(self.project.values):
                for i, call in values.calls.items():
                    if call.name not in RUNS_NO_FUNCTION and call.name[0] != "<":
                        self._read_call(m, i, call)
        families = {}
        self.family_of = {f: families.setdefault(tuple(sets), len(families)) for f, sets in self._sets_of.items()}      # lambda -> family
        self.families = [(sum(len(self.calls[x]) for x in sets), sets) for sets in families]    # family -> (number of calls, sets)
        del self._bits, self._number, self._functions, self._sets, self._sets_of, self._run_by_call, self.flows

    def _put(self, m, values):
        """(place, function) for every place that the method puts a function into. A function is a lambda (method, number) or a tuple of methods."""
        references = {i: ("methods", tuple(self.targets.of(m, i))) for i, c in values.calls.items() if c.name == METHOD_REFERENCE and self.targets.of(m, i)}
        for i, function in references.items():
            yield (m, i), function
        lambdas = lambda sources: [(m, s[1]) for s in sources if s[0] == "function"]
        for place, sources in self.flows.assigned(m, values):
            for function in lambdas(sources):
                yield place, function
        for i, call in values.calls.items():
            for k, (sources, shape) in enumerate(zip(call.args, call.arg_shapes)):
                given = lambdas(sources)
                if shape[0] == "call" and shape[1] in references:
                    given.append(references[shape[1]])
                for function in given:
                    for place in self._given_to(m, i, k, call):
                        yield place, function

    def _given_to(self, m, i, k, call):
        """Places that get argument k of the call."""
        out = [place for place in (self.flows.parameter(t, k) for t in self.targets.of(m, i)) if place]
        if self.targets.is_library(m, i):
            out.append((m, i))
            if call.receiver_holder and call.name.startswith(CHANGES_RECEIVER):
                out += self.flows.places_of(m, [call.receiver_holder])
        return out

    def _read_call(self, m, i, call):
        targets, is_library = self.targets.of(m, i), self.targets.is_library(m, i)
        can_run = is_library or any(self.project.methods[t].is_abstract for t in targets)
        if call.receiver_holder and can_run and not self._is_container(self.types.type_of(m, call.receiver).name):
            held = self._held(m, [call.receiver_holder])
            if held:
                number, run = self._add_call(held, m, i)
                if run:                         # thousands of calls get the same thousands of methods, they share the list
                    key = number, tuple(targets)
                    if key not in self._run_by_call:
                        self._run_by_call[key] = list(dict.fromkeys([*targets, *run]))
                    self.targets.of_method[m][i] = self._run_by_call[key]
        if is_library:                          # list.forEach(show): the library runs the lambda with what it walks over
            held = self._held(m, call.arg_holders)
            if held:
                number, _ = self._add_call(held, m, i)
                self.walked[number].append((m, i))

    def _held(self, m, holders):
        held = 0
        for place in self.flows.places_of(m, holders):
            held |= self._bits.get(place, 0)
        return held

    def _add_call(self, held, m, i):
        """(number of the set, project methods among the functions)"""
        if held not in self._sets:
            functions = [self._functions[k] for k in members(held)]
            for f in functions:
                if f[0] != "methods":
                    self._sets_of[f].append(len(self.calls))
            self._sets[held] = len(self.calls), list(dict.fromkeys(t for f in functions if f[0] == "methods" for t in f[1]))
            self.calls.append([])
            self.walked.append([])
        self.calls[self._sets[held][0]].append((m, i))
        return self._sets[held]

    def _is_container(self, name):
        """A library type that keeps objects: a call on it is not a call of a function that it keeps."""
        name = simple(name)
        return name.endswith("[]") or bool({name, *(self.types.names.jdk.usual_supers(name) or ())} & CONTAINERS)
