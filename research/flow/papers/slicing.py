"""Backward slices with the order of a reader who goes from the failing line outward, over the dependences of FlowGraph.

full    M. Weiser, Program Slicing, IEEE TSE 10(4), 1984, https://doi.org/10.1109/TSE.1984.5010248: every statement that can influence the failing line through data or control.
thin    M. Sridharan, S. J. Fink, R. Bodik, Thin Slicing, PLDI 2007, https://doi.org/10.1145/1250734.1250748: only the statements that compute or copy the value (section 3), no uses of
        base pointers, no control dependences. When no value comes to the failing line from another method, the reader goes on from the conditions that directly control this line
        (section 4.2, figure 4).
wider   the same paper, section 4: explanations are added level by level, "in the limit yielding the traditional slice". First the thin slice, then what one explanation adds, and so on.

Order: breadth-first over the dependence graph, all statements of one distance together (the k-dependency sphere of M. Renieris, S. P. Reiss, Fault Localization With Nearest
Neighbor Queries, ASE 2003, https://doi.org/10.1109/ASE.2003.1240292, the measure that thin slicing uses in its section 6.1). A method has the distance of its nearest statement.

Differences:
- The dependences come from source text and FlowGraph (a field is one place for all objects), in the papers from bytecode with a points-to analysis that separates containers.
- The result is a list of methods and not of statements.
- Library code has no text. A call of it counts as one step, a method of the project that it calls back is one step more. What a library call returns is made of its receiver and its
  arguments, so the thin slice goes on through name.substring(1), where the one of the paper ends at the new object; the index or key of a lookup in a container is not a producer
  (section 4.1).
- A base pointer that the same statement also uses as a value is taken as a base pointer. The index of an array is taken as a value. An array and its elements are one place.
- full goes back from a called method only to the call that it came from (S. Horwitz, T. Reps, D. Binkley, 1990), as FlowGraph does; thin is context-insensitive (section 5.2).
- full has the dependences on what could have ended with an exception before (calls, operators, class initializers), thin does not.
- full follows every dependence that the walk of FlowGraph follows, each as one step. What only may happen (a library may change what it is given) is an explanation in thin.
- In section 6.1 the authors chose by hand which control dependences a reader follows. Nobody can do this for 818 bugs, thin and wider stand in for it.
"""

import heapq
import itertools

from flowgraph import ENDLESS, QUIET, THIS
from javafacts import F_CLINIT, M_FLAGS, M_NAME, M_PARAMS

LEVEL = 10 ** 6                       # one explanation is more than any number of steps
LOOKUP = {"get", "elementAt", "charAt", "remove", "getOrDefault", "getProperty"}


def base(shape):
    """Atoms that only say in which object a field is."""
    kind, rest = shape[:1], shape[1:]
    if kind == "=":
        return {("v", rest)}
    if kind == "?":
        return {("f", "", rest)}
    if kind == "#":
        return {("c", int(rest))}
    if kind == "[":
        return base(rest)
    if kind == ".":
        name, inner = rest.split("|", 1)
        return {("f", inner, name)} | base(inner)
    return set()


class Slice:
    def __init__(self, graph, kind="full", only=None, barred=()):
        """only: methods that may have run, None for all. barred: methods that the walk does not enter from below, the other tests."""
        self.g, self.thin, self.only, self.barred = graph, kind != "full", only, barred
        self.other = {"full": 1, "thin": None, "wider": LEVEL + 1}[kind]
        self.best, self.heap, self.cost, self.order, self.left = {}, [], {}, {}, {}
        self.number, self.done, self.callers, self.before = itertools.count(), {}, {}, {}
        self.some_raise = {}                           # shared list of targets -> can one of them end with an exception
        self.read = {}                                 # shared list -> the smallest distance at which it was read to the end

    def run(self, starts, known=None, budget=float("inf")):
        """starts, known: as in FlowGraph.slice, (method, line, whole line or only its conditions, ...) and the caller of a method that a stack names. Every start has distance 0.
        budget: the search stops after so many nodes. Returns {method: distance}."""
        self.g.known, self.g.barred, self.g.real, self.budget = known or {}, self.barred, None, budget
        for mid, line, *rest in starts:
            self.seed(mid, line, not rest or rest[0])
            s = self.g.s
            for other in s.type_methods[s.m_type[mid]].get(s.m(mid)[M_NAME], ()) if not line else ():      # it may be another method with this name
                if other != mid and not s.m(other)[M_FLAGS] & F_CLINIT:
                    self.seed(other, 0)
        self.search()
        if self.thin and not self.other and len(self.cost) <= 1:              # no value comes from another method: go on from the conditions of the failing line
            for mid, line, *_ in starts:
                for s in self.spots(mid, line):
                    for k in s.ctrl:
                        self.push(("Q", mid, k, True), 1)
            self.search()
        return self.cost

    def search(self):
        while self.heap and self.budget > 0:
            d, _, node = heapq.heappop(self.heap)
            if d == self.best[node]:
                self.budget -= 1
                getattr(self, "go_" + node[0])(d, *node[1:])

    def queue(self):
        """The same methods one after another, in the order in which the search meets them."""
        return {m: i for i, m in enumerate(sorted(self.cost, key=lambda m: (self.cost[m], self.order[m])))}

    def push(self, node, d):
        if (self.only is None or node[0] in "FGHKPVW" or node[1] in self.only) and d < self.best.get(node, float("inf")):
            self.best[node] = d
            heapq.heappush(self.heap, (d, next(self.number), node))

    def again(self, *what):
        """The same part of a statement was already read at this distance or nearer. The last item is the distance."""
        if self.done.get(what[:-1], float("inf")) <= what[-1]:
            return True
        self.done[what[:-1]] = what[-1]
        return False

    def each(self, kind, ts, d):
        """The items of a list that many statements share, nothing when it was already read to the end at this distance or nearer: a second time changes nothing."""
        if self.read.get((kind, id(ts)), float("inf")) > d:
            yield from ts
            self.read[kind, id(ts)] = d

    def group_sites(self, g):
        """Calls that can run a method of the group."""
        if self.only is None and not self.barred:
            return self.g.group_callers[g]                      # no second list of the calls of a large project
        if g not in self.callers:
            self.callers[g] = [x for x in self.g.group_callers[g] if x[0] not in self.barred and (self.only is None or x[0] in self.only)]
        return self.callers[g]

    def touch(self, mid, d):
        if (self.only is None or mid in self.only) and d < self.cost.get(mid, float("inf")):
            self.cost[mid], self.order[mid] = d, len(self.order)

    def spots(self, mid, line):
        """The smallest statements that hold the line; all statements of the method when the line is not known."""
        spots = [s for s in self.g.facts(mid).spots if s.start <= line <= s.end or not line]
        size = min((s.end - s.start for s in spots), default=0)
        return [s for s in spots if not line or s.end - s.start == size]

    def seed(self, mid, line, whole=True):
        self.touch(mid, 0)
        for s in self.spots(mid, line):
            if whole:
                self.use(mid, s.atoms, 0, True)
            self.control(mid, s.ctrl, 0, True)
        self.preceding(mid, line or ENDLESS, 0, True)
        if self.other:
            self.push(("E", mid), 0)

    def preceding(self, mid, line, d, up):
        """The statement at distance d runs only when nothing before it in the method, or in a loop around it, ends with an exception."""
        if not self.other or self.only is not None and mid not in self.only:
            return
        F, d = self.g.facts(mid), d + self.other - 1
        line = max([line] + [last + 1 for first, last in F.loops if first <= line <= last])
        seen = self.before.setdefault(mid, [])
        done = max((x for x, at in seen if at <= d), default=0)
        if line <= done:
            return
        seen[:] = [(x, at) for x, at in seen if x > line or at < d] + [(line, d)]
        for i, c in F.calls.items():
            if done <= c.line < line:
                self.raised(mid, i, d, up)
                if c.name != "<init>":
                    self.use(mid, c.recv, d, up)
        for x in F.risky:
            if done <= x.line < line:
                self.use(mid, x.atoms, d, up)
                self.control(mid, x.ctrl, d + 1 - self.other, up)

    # ---------- one statement ----------
    def use(self, mid, atoms, d, up, left=()):
        """The statement at distance d is made of these atoms."""
        if self.only is not None and mid not in self.only:
            return
        g = self.g
        bases = set(left).union(*[base(a[1]) for a in atoms if a[0] == "f"]) if self.thin else ()
        for a in atoms:
            step = self.other if a in bases else 1
            if step is None:
                continue
            if a[0] == "v":
                self.push(("L", mid, a[1], up), d + step)
            elif a[0] == "f":
                for p in g.places(mid, a[1], a[2]):
                    self.push(("F", p[1]) if p[0] == "F" else ("L", p[1], p[2], True), d + step)
            elif a[0] == "c":
                self.call(mid, a[1], d + step - 1, up)
            elif a[0] == "x":
                for i in a[1]:
                    self.raised(mid, i, d + step - 1, up)
                    c = g.facts(mid).calls.get(i)
                    if c and self.thin and (not g.targets(mid, i) or (mid, i) in g.open):
                        self.call(mid, i, d + step - 1, up)
                    if c and self.other:                                        # an exception can start anywhere below, in an operator or in a library
                        self.use(mid, c.recv.union(*c.args), d + self.other - 1, up)
                        self.control(mid, c.ctrl, d, up)
                        for t in self.each("Z", g.targets(mid, i), d):
                            if g.can_fail(t):
                                self.push(("Z", t), d + self.other)
                        for k in self.each("V", g.lib.get((mid, i), ()), d):
                            self.push(("V", k), d + self.other)
            elif a[0] in "si":
                k = g.implied(mid, a)
                if a[0] == "s":
                    self.components(mid, a[1], d + step)
                if k >= 0:
                    self.push(("G", k), d + step + (a[0] == "s"))              # text is made by the library, elements by the loop itself
            elif a[0] == "l" and self.other:
                for t in g.targets(mid, a[1]):
                    self.push(("U", t, a[2]), d + self.other)
            elif a[0] == "d" and self.other:                                    # the code of a lambda runs when somebody calls it
                self.entered_from(g.invocations.get((mid, a[1]), ()), d)

    def components(self, mid, shape, d):
        """The library reads every field of a record and of the records in it."""
        g = self.g
        name, args, at = g.typed(mid, shape)
        todo = [u for n in [name] + [a[0] for a in args] if n and at >= 0 for t in [g.named(n, at, mid)] if t >= 0 for u in g.tree(t)]
        seen = set()
        while todo:
            u = todo.pop()
            if u not in seen and g.s.type_facts(u)[1] == "record":
                for field, written in g.s.type_facts(u)[5].items():
                    self.push(("F", (u, field)), d + 1)
                    t = g.named(written, u) if written else -1
                    todo += g.tree(t) if t >= 0 else []
            seen.add(u)

    def kept_by_parent(self, mid, i, c, d):
        """A new object, or a library method called on this, gives what inherited library methods put into the object."""
        g = self.g
        if c.name == "<init>":
            tid = g.type_of(mid, c.where) if c.where not in ("", "^") else -1
        else:
            tid = g.s.m_type[mid] if g.on_this(mid, i, c) else -1
        for u in g.line(tid) if tid >= 0 else ():
            if (u, THIS) in g.writers or ("F", (u, THIS)) in g.passed:
                self.push(("F", (u, THIS)), d + 1)

    def control(self, mid, ctrl, d, up):
        if self.other:
            for k in ctrl:
                self.push(("Q", mid, k, up), d + self.other)

    def call(self, mid, i, d, up):
        """The statement at distance d uses the result of call i."""
        if self.again("call", mid, i, up, d):
            return
        g = self.g
        c = g.facts(mid).calls.get(i)
        if c is None:
            return
        ts = g.targets(mid, i)
        self.kept_by_parent(mid, i, c, d)
        if c.name not in QUIET and (not ts or (mid, i) in g.open):
            for x in c.shapes + (c.where,):
                self.components(mid, x, d)
        if not self.thin:
            self.use(mid, c.recv.union(*c.args), d, up)
        else:
            if not ts or (mid, i) in g.open:
                self.use(mid, c.recv, d, up)
                if not (c.name in LOOKUP and c.recv):
                    self.use(mid, frozenset().union(*c.args), d, up)
                elif self.other:
                    self.use(mid, frozenset().union(*c.args), d + self.other, up)
            elif any(("t",) in x.atoms for t in ts for x in g.facts(t).returns):
                self.use(mid, c.recv, d, up)                                    # the method returns the object it was called on
            elif self.other:
                self.use(mid, c.recv, d + self.other, up)                       # which method runs depends on the object
        for t in self.each("R", ts, d):
            self.push(("R", t), d + 1)
        for k in self.each("G", g.lib.get((mid, i), ()), d):
            self.push(("G", k), d + 2)
        if (mid, i) in g.enters:
            self.push(("H", g.enters[mid, i]), d + 2)

    def raised(self, mid, i, d, up):
        """The call may have ended with an exception."""
        if self.again("raised", mid, i, up, d):
            return
        g = self.g
        ts, c = g.targets(mid, i), g.facts(mid).calls.get(i)
        if id(ts) not in self.some_raise:
            self.some_raise[id(ts)] = any(g.raises(t) for t in ts)
        groups = g.run_raising(mid, i)
        found = self.some_raise[id(ts)] or groups
        for t in self.each("X", ts, d) if self.some_raise[id(ts)] else ():
            if g.raises(t):
                self.push(("X", t), d + 1)
        for k in self.each("W", groups, d):
            self.push(("W", k), d + 1)
        if not self.other:
            return
        for t in self.each(g.s.m_type[mid], ts, d):
            if g.s.m_type[t] != g.s.m_type[mid]:
                self.initializers(g.s.m_type[t], d)
        if self.thin:
            d += self.other
        if c and (not ts or (mid, i) in g.open):                                # code without a source can always throw: what it is given decides
            self.call(mid, i, d, up)
        if c and (found or not ts or (mid, i) in g.open):
            self.use(mid, c.recv.union(*c.args), d, up)
            self.control(mid, c.ctrl, d, up)

    def initializers(self, tid, d):
        """A class whose initialization throws is never usable."""
        if self.again("class", tid, d):
            return
        for u in self.g.line(tid):
            for m in self.g.initializers(u):
                if self.g.raises(m):
                    self.push(("X", m), d + self.other)

    # ---------- statements at distance d ----------
    def go_L(self, d, mid, name, up):
        """Definitions of a variable; for a parameter the arguments of the calls."""
        g, F = self.g, self.g.facts(mid)
        for x in F.defs.get(name, ()):
            self.preceding(mid, x.line, d, up)
            self.touch(mid, d)
            self.use(mid, x.atoms, d, up)
            self.control(mid, x.ctrl, d, up)
        self.changes(("L", mid, name), self.g.changed.get((mid, name), ()), d, up)
        if (mid, name) in g.lambda_params:
            f, k = g.lambda_params[mid, name]
            self.given(g.invocations.get((mid, f), ()), k, False, d)
            for m, atoms in g.walked.get((mid, f), ()):                         # the library gives the lambda what it walks over
                self.touch(m, d + 1)
                self.use(m, atoms, d + 1, True)
        if (up or self.thin) and name in F.params:
            k = F.params.index(name)
            last = k == len(F.params) - 1 and g.s.m(mid)[M_PARAMS][k].endswith("[]")
            sites, groups = g.find_sites(mid)
            self.given(sites, k, last, d)
            for group in groups:
                self.push(("P", group, k, last), d)

    def given(self, sites, k, last, d):
        """What these calls pass as parameter k. last: the parameter takes all arguments that follow."""
        for m, i in sites:
            if self.again("argument", m, i, k, last, d):
                continue
            c = self.g.facts(m).calls.get(i)
            if c and c.args:
                self.touch(m, d)
                for a in c.args[k:] if last and k < len(c.args) else c.args[min(k, len(c.args) - 1):][:1]:
                    self.use(m, a, d, True)

    def go_P(self, d, g, k, last):
        for m, i in self.group_sites(g):
            if self.g.targets(m, i) and (m, i) not in self.g.open:
                self.given([(m, i)], k, last, d)
            elif not self.again("through", m, i, d) and i in self.g.facts(m).calls:       # a library calls back with something of what it got
                c = self.g.facts(m).calls[i]
                self.touch(m, d)
                self.use(m, c.recv.union(*c.args), d, True)

    def go_F(self, d, field):
        """Statements that write a field, or change the object in it."""
        self.changes(("F", field), self.g.writers.get(field, ()), d, True)

    def changes(self, place, direct, d, up):
        g = self.g
        heap = place[0] == "F"
        for change in direct:
            m, atoms, ctrl, inside, line, *weak = change
            if weak and self.thin and not self.other:
                continue
            step, part = d + self.other if weak and self.thin else d, ("change", id(change), up or heap)
            if self.read.get(part, float("inf")) > d:                           # one change can belong to thousands of fields
                self.touch(m, step)
                self.use(m, atoms, step, up or heap, () if inside or not self.thin else self.object_of(m, atoms))
                self.control(m, ctrl, step, up or heap)
                self.preceding(m, line, step, up or heap)
                self.read[part] = d
            if heap and self.other and not g.constant_of_own_class(m, place[1][0], atoms, ctrl):
                self.push(("E", m), step)
        for m, i, k in g.passed.get(place, ()):
            if self.only is not None and m not in self.only:
                continue
            part = "fills", m, i, k, up or heap
            if self.read.get(part, float("inf")) <= d:
                continue
            ts = g.targets(m, i)
            fillers = [t for t in ts if g.fills(t, k)]
            for t in fillers:
                self.push(("M", t, k), d if self.thin else d + 1)
            if fillers and not (self.thin and not self.other):
                c, step = g.facts(m).calls[i], d + self.other if self.thin else d
                self.touch(m, step)
                self.use(m, (c.recv if len(ts) > 1 else frozenset()).union(*c.args), step, up or heap)
                self.control(m, c.ctrl, step, up or heap)
            self.read[part] = d

    def object_of(self, mid, atoms):
        """Base pointers on the left side of the writes a.b = c that have these atoms."""
        if mid not in self.left:
            self.left[mid] = {}
            for w in self.g.facts(mid).writes:
                self.left[mid].setdefault(id(w.atoms), set()).update(base(w.recv))
        return self.left[mid].get(id(atoms), ())

    def go_M(self, d, mid, k):
        """Statements that put something into the object passed as parameter k."""
        g, ps = self.g, self.g.facts(mid).params
        if not self.thin:
            self.touch(mid, d)
        if ps:
            p = ps[min(k, len(ps) - 1)]
            self.changes(("L", mid, p), g.changed.get((mid, p), ()), d, False)
            for f in g.kept(mid, p):
                if self.thin and self.other:
                    self.touch(mid, d + self.other)                             # the method keeps the object in a field
                if self.read.get(("inside", f), float("inf")) > d:
                    self.changes(("F", f), [w for w in g.writers[f] if w[3]], d + 1, True)
                    self.read["inside", f] = d

    def go_R(self, d, mid):
        """The return statements of a method."""
        g = self.g
        for x in g.facts(mid).returns:
            if x.atoms != frozenset([("t",)]) or x.ctrl:
                self.touch(mid, d)
            self.preceding(mid, x.line, d, False)
            self.use(mid, x.atoms, d, False)
            self.control(mid, x.ctrl, d, False)
            if g.outside(g.s.m_type[mid]):                                     # the library gets the object and calls it
                for a in x.atoms:
                    t = g.type_of(mid, "#%d" % a[1] if a[0] == "c" else "?" + a[2] if a[0] == "f" and a[1] == "" else "=" + a[1] if a[0] == "v" else "!")
                    for m in g.entries(t) if t >= 0 else ():
                        self.push(("R", m), d + 2)
                        self.push(("X", m), d + 2)

    def go_X(self, d, mid):
        """The throw statements of a method and the calls that pass an exception on."""
        F = self.g.facts(mid)
        self.touch(mid, d)
        for x in F.throws:
            self.use(mid, x.atoms, d, False)
            self.control(mid, x.ctrl, d, False)
        for i in F.calls:
            self.raised(mid, i, d, False)
        for t in self.g.implicit.get(mid, ()):                                 # field initializers and the constructor of the superclass
            if self.g.raises(t):
                self.push(("X", t), d + 1)

    def go_W(self, d, g):
        """Methods that a library runs and that end with an exception. A group is one node: thousands of calls can share thousands of methods."""
        for m in self.g.groups[g]:
            if self.g.raises(m):
                self.push(("X", m), d)

    def go_V(self, d, g):
        for m in self.g.groups[g]:
            if self.g.can_fail(m):
                self.push(("Z", m), d)

    def go_Z(self, d, mid):
        """Inside a try: what a library or an operator anywhere below throws comes to the catch."""
        self.go_X(d, mid)
        F = self.g.facts(mid)
        for x in F.risky:
            self.use(mid, x.atoms, d, False)
            self.control(mid, x.ctrl, d, False)
        for i in F.calls:
            for t in self.each("inner Z", self.g.targets(mid, i), d) if i not in F.swallowed[0] else ():
                if self.g.can_fail(t):
                    self.push(("Z", t), d + 1)

    def go_G(self, d, g):
        for m in self.g.groups[g]:
            self.push(("R", m), d)
            self.push(("X", m), d)

    def go_H(self, d, home):
        for m in self.g.inner[home]:
            self.push(("R", m), d)

    def go_Q(self, d, mid, k, up):
        self.use(mid, self.g.facts(mid).conds[k], d, up)

    def go_E(self, d, mid):
        """The method runs because somebody calls it. d is the distance of its own statement."""
        g = self.g
        if not g.s.m(mid)[M_FLAGS] & F_CLINIT:
            self.initializers(g.s.m_type[mid], d)
        sites, groups = g.find_sites(mid)
        if not sites and not groups and mid in g.entered:
            sites = [x for x in g.outer_calls[g.entered[mid]] if x[0] not in self.barred]
        self.entered_from(sites, d)
        for k in groups:
            self.push(("K", k), d)
        for m, ctrl in g.loaders.get(mid, ()):                                 # the first use of a class runs its initializer
            if m not in self.barred:
                self.touch(m, d + self.other)
                self.control(m, ctrl, d + self.other, True)
                self.push(("E", m), d + self.other)

    def go_K(self, d, g):
        self.entered_from(self.group_sites(g), d)

    def entered_from(self, sites, d):
        for m, i in sites:
            if self.again("site", m, i, d):
                continue
            c, step = self.g.facts(m).calls.get(i), d + self.other
            self.touch(m, step)
            if c:
                self.control(m, c.ctrl, step, True)
                self.preceding(m, c.line, step, True)
                if len(self.g.targets(m, i)) > 1:                              # the class of the object chooses the method
                    self.use(m, c.recv, step, True)
            elif i < 0 and m in self.g.hidden_at:                              # a call that the language makes
                ctrl, line = self.g.hidden_at[m]
                self.control(m, ctrl, step, True)
                self.preceding(m, line, step, True)
            self.push(("E", m), step)

    def go_U(self, d, mid, k):
        """The object passed as parameter k is code: who runs it."""
        g, F = self.g, self.g.facts(mid)
        self.touch(mid, d)
        self.push(("E", mid), d)
        if not F.params:
            return
        p = ("v", F.params[min(k, len(F.params) - 1)])
        for i, c in F.calls.items():
            if c.root == p:
                self.control(mid, c.ctrl, d, True)
            for j, r in enumerate(c.roots):
                if r == p:
                    for t in self.each(("U", j), g.targets(mid, i), d):
                        self.push(("U", t, j), d + self.other)
        kept = {g.place(mid, w.recv, w.name) for w in F.writes if p in w.atoms}
        for i, c in F.calls.items():
            if p in c.roots and c.root and (not g.targets(mid, i) or (mid, i) in g.open):
                kept |= g.holders(mid, c.root)
        for f in kept:
            if f and f[0] == "F":
                self.push(("F", f[1]), d + 1)
                for m, i in self.each("invoked", g.invoked.get(f[1], ()), d):
                    self.touch(m, d + self.other)
                    self.control(m, g.facts(m).calls[i].ctrl, d + self.other, True)
                    self.push(("E", m), d + self.other)
