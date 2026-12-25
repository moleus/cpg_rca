"""Backward data and control dependence over a whole project: which methods could have influenced a line, and how far they are.

Nodes: ('L', method, variable, up)  value of a local variable or parameter      ('F', field)   content of a field, one per declaration
       ('R', method)  returned value     ('C', method, call, up)  result of a call     ('M', method, k)  what the method puts into parameter k
       ('X', method)  exceptions that leave the method                              ('E', method)  why the method runs at all
`up` is False inside a method entered through its result: its parameters then lead back only to the call it was entered from.
"""

import heapq
import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scale"))

import flowfacts
from javafacts import M_NAME, M_PARAMS, M_RET

MUTATORS = ("add", "put", "set", "remove", "append", "push", "offer", "poll", "pop", "clear", "insert", "write", "incr", "decr", "compareAnd",
            "getAnd", "accumulate", "update", "delete", "compute", "merge", "complete", "replace", "retain", "mark", "reset", "increment", "submit",
            "register", "accept", "enqueue")
FILL = {"arraycopy", "read", "readFully", "addAll", "sort", "fill", "shuffle", "reverse", "copy", "drainTo", "getChars", "readFields", "mergeFrom",
        "putAll", "copyInto", "decode", "populate"}
STEP = {"call": 1.0, "caller": 1.0, "field": 1.0, "ctrl": 0.5, "raise": 1.5, "run": 1.0, "before": 2.0, "text": 1.0, "out": 1.0}


class FlowGraph:
    def __init__(self, snap, parsed):
        """parsed: per file of the snapshot the result of flowfacts.parse."""
        self.s, self.parsed = snap, parsed
        self.encl = {}
        first = 0
        for fi, (facts, enclosing) in enumerate(parsed):
            for ti, slot in enclosing.items():
                self.encl[snap.first_type[fi] + ti] = first + slot
            first += len(facts)
        self.callers = defaultdict(list)
        self.writers, self.changed, self.passed = defaultdict(list), defaultdict(list), defaultdict(list)
        self.getters, self.type_memo, self.change_memo = {}, {}, {}
        for mid, targets in snap.targets_of.items():
            for i, ts in enumerate(targets):
                for t in ts:
                    self.callers[t].append((mid, i))
        for mid in range(snap.n):
            self.index(mid)

    def facts(self, mid):
        return self.parsed[self.s.m_file[mid]][0][self.s.m_local[mid]]

    def targets(self, mid, i):
        ts = self.s.targets_of.get(mid)
        return ts[i] if ts and i < len(ts) else ()

    # ---------- names ----------
    def own_field(self, tid, name):
        seen, queue = {tid}, [tid]
        while queue:
            t = queue.pop(0)
            if name in self.s.type_facts(t)[5]:
                return t
            for s in self.s._supers(t):
                if s not in seen:
                    seen.add(s)
                    queue.append(s)
        return -1

    def place(self, mid, recv, name):
        """('F', (type, name)) or ('L', method, name) for a name that is not a local of the method."""
        tid = self.s.m_type[mid]
        if recv != "":
            t = self.type_of(mid, recv)
            t = self.own_field(t, name) if t >= 0 else -1
            return ("F", (t, name)) if t >= 0 else None
        while tid >= 0:
            t = self.own_field(tid, name)
            if t >= 0:
                return ("F", (t, name))
            m = self.encl.get(tid)
            if m is not None and name in self.facts(m).types:
                return ("L", m, name)
            tid = self.s.outer(tid)
        return None

    def type_of(self, mid, recv):
        s, tid = self.s, self.s.m_type[mid]
        if recv[:1] == "#":
            i = int(recv[1:])
            if i < 0:
                return -1
            ts = self.targets(mid, i)
            if not ts:
                return -1
            d = s.m(ts[0])
            return s.resolve_type(d[M_RET], s.m_type[ts[0]]) if d[M_NAME] != "<init>" else s.m_type[ts[0]]
        if recv[:1] == "?":
            p = self.place(mid, "", recv[1:])
            if p and p[0] == "L":
                return s.resolve_type(self.facts(p[1]).types[p[2]], s.m_type[p[1]])
        return s.receiver(tid, recv, ())

    # ---------- who changes what ----------
    def index(self, mid):
        F = self.facts(mid)
        for w in F.writes:
            p = self.place(mid, w.recv, w.name)
            if p:
                self.note(p, (mid, w.atoms, w.ctrl))
        for i, c in F.calls.items():
            ts = self.targets(mid, i)
            if ts:
                for k, r in enumerate(c.roots):
                    if r:
                        for p in self.holders(mid, r):
                            self.passed[p].append((mid, i, k))
                continue
            content = frozenset().union(*c.args)
            if c.root and (c.bare or c.name.startswith(MUTATORS)):
                for p in self.holders(mid, c.root):
                    self.note(p, (mid, content, c.ctrl))
            if c.name in FILL:
                for k, r in enumerate(c.roots):
                    if r:
                        for p in self.holders(mid, r):
                            self.note(p, (mid, content | c.recv, c.ctrl))

    def note(self, place, change):
        if place[0] == "F":
            self.writers[place[1]].append(change)
        else:
            self.changed[place[1:]].append(change)

    def holders(self, mid, root, depth=0):
        """Variables and fields that hold the object named by root, followed through local aliases, getters and containers."""
        if depth > 4:
            return set()
        out = set()
        if root[0] == "f":
            p = self.place(mid, root[1], root[2])
            return {p} if p else out
        F = self.facts(mid)
        if root[0] == "v":
            out.add(("L", mid, root[1]))
            for d in F.defs.get(root[1], ()):
                if len(d.atoms) == 1:
                    (a,) = d.atoms
                    if a[0] in "vfc" and a != root:
                        out |= self.holders(mid, a, depth + 1)
            return out
        c = F.calls.get(root[1])
        ts = self.targets(mid, root[1])
        for t in ts[:8]:
            out |= self.getter(t)
        if not ts and c is not None and c.root:
            out |= self.holders(mid, c.root, depth + 1)
        return out

    def getter(self, t):
        if t not in self.getters:
            self.getters[t] = set()
            out = set()
            for d in self.facts(t).returns:
                for a in d.atoms:
                    if len(d.atoms) <= 2 and a[0] == "f":
                        p = self.place(t, a[1], a[2])
                        if p and p[0] == "F":
                            out.add(p)
                    elif len(d.atoms) == 1 and a[0] in "vc":
                        out |= {p for p in self.holders(t, a, 2) if p[0] == "F"}
            self.getters[t] = out
        return self.getters[t]

    def fills(self, t, k):
        """Does the method put something into the object passed as parameter k?"""
        key = (t, k)
        if key not in self.change_memo:
            self.change_memo[key] = False
            ps = self.facts(t).params
            if ps:
                p = (t, ps[min(k, len(ps) - 1)])
                self.change_memo[key] = p in self.changed or any(
                    self.fills(u, j) for m, i, j in self.passed.get(("L",) + p, ()) for u in self.targets(m, i))
        return self.change_memo[key]

    # ---------- the walk ----------
    def slice(self, starts, known=None, limit=12.0, budget=150000):
        """starts: [(method, line, whole line or only its conditions, cost)]. known: {method: (caller, line, callee name)} from a stack.
        Returns {method: cost}, cost 0 is the observed place itself."""
        self.cost, self.best, self.heap, self.known = {}, {}, [], known or {}
        self.link = {}
        self.at = None
        for mid, line, whole, cost in starts:
            self.start(mid, line, whole, cost)
        while self.heap and budget:
            cost, _, node = heapq.heappop(self.heap)
            if cost > self.best.get(node, 1e9):
                continue
            if cost > limit:
                break
            budget -= 1
            self.at = node
            getattr(self, "go_" + node[0])(cost, *node[1:])
        self.exhausted = not budget
        return self.cost

    def push(self, node, cost):
        if cost < self.best.get(node, 1e9):
            self.best[node] = cost
            self.link[node] = self.at
            heapq.heappush(self.heap, (cost, len(self.best), node))

    def touch(self, mid, cost):
        if cost < self.cost.get(mid, 1e9):
            self.cost[mid] = cost

    def start(self, mid, line, whole, cost):
        F = self.facts(mid)
        self.touch(mid, cost)
        spots = [s for s in F.spots if s.start <= line <= s.end]
        if spots:
            size = min(s.end - s.start for s in spots)
            spots = [s for s in spots if s.end - s.start == size]
        elif not line:
            spots, cost = F.spots, cost + 1
        for s in spots:
            if whole:
                self.atoms(mid, s.atoms, cost, True)
            self.conditions(mid, s.ctrl, cost, True)
        for i, c in F.calls.items():
            if not line or c.line < line:
                for t in self.targets(mid, i):
                    self.push(("X", t), cost + STEP["before"])
        self.push(("E", mid), cost)

    def atoms(self, mid, atoms, cost, up):
        for a in atoms:
            k = a[0]
            if k == "v":
                self.push(("L", mid, a[1], up), cost)
            elif k == "f":
                p = self.place(mid, a[1], a[2])
                if p:
                    self.push(("F", p[1]) if p[0] == "F" else ("L", p[1], p[2], True), cost + (STEP["field"] if p[0] == "F" else 0))
            elif k == "c":
                self.push(("C", mid, a[1], up), cost)
            elif k == "x":
                for i in a[1]:
                    for t in self.targets(mid, i):
                        self.push(("X", t), cost + STEP["raise"])
            elif k == "s":
                t = self.type_of(mid, a[1])
                if t >= 0:
                    for m in self.s.targets(t, "toString", 0):
                        self.push(("R", m), cost + STEP["text"])

    def conditions(self, mid, ctrl, cost, up):
        F = self.facts(mid)
        for k in ctrl:
            self.atoms(mid, F.conds[k], cost + STEP["ctrl"], up)

    def go_C(self, cost, mid, i, up):
        c = self.facts(mid).calls.get(i)
        if c is None:
            return
        self.atoms(mid, c.recv.union(*c.args), cost, up)
        ts = self.targets(mid, i)
        for t in ts:
            self.push(("R", t), cost + STEP["call"] + 0.5 * math.log2(len(ts)))

    def go_R(self, cost, mid):
        F = self.facts(mid)
        self.touch(mid, cost)
        for d in F.returns:
            self.atoms(mid, d.atoms, cost, False)
            self.conditions(mid, d.ctrl, cost, False)

    def go_X(self, cost, mid):
        F = self.facts(mid)
        if F.throws:
            self.touch(mid, cost)
        for d in F.throws:
            self.atoms(mid, d.atoms, cost, False)
            self.conditions(mid, d.ctrl, cost, False)
        for i in F.calls:
            for t in self.targets(mid, i):
                self.push(("X", t), cost + STEP["raise"])

    def go_L(self, cost, mid, name, up):
        F = self.facts(mid)
        for d in F.defs.get(name, ()):
            self.touch(mid, cost)
            self.atoms(mid, d.atoms, cost, up)
            self.conditions(mid, d.ctrl, cost, up)
        self.changes(("L", mid, name), self.changed.get((mid, name), ()), cost, up)
        if up and name in F.params:
            k = F.params.index(name)
            sites = self.sites(mid)
            for c, i in sites:
                args = self.facts(c).calls[i].args if i in self.facts(c).calls else ()
                if args:
                    step = cost + STEP["caller"] + 0.5 * math.log2(len(sites))
                    self.touch(c, step)
                    self.atoms(c, args[min(k, len(args) - 1)], step, True)

    def go_F(self, cost, field):
        self.changes(("F", field), self.writers.get(field, ()), cost, True)

    def changes(self, place, direct, cost, up):
        extra = 0.25 * math.log2(1 + len(direct))
        for m, atoms, ctrl in direct:
            self.touch(m, cost + extra)
            self.atoms(m, atoms, cost + extra, up if place[0] == "L" else True)
            self.conditions(m, ctrl, cost + extra, up if place[0] == "L" else True)
            if place[0] == "F":
                self.push(("E", m), cost + extra + STEP["run"])
        for m, i, k in self.passed.get(place, ()):
            for t in self.targets(m, i):
                if self.fills(t, k):
                    self.push(("M", t, k), cost + STEP["out"])
                    c = self.facts(m).calls[i]
                    self.touch(m, cost + extra)
                    self.atoms(m, frozenset().union(*c.args), cost + STEP["out"], up if place[0] == "L" else True)
                    self.conditions(m, c.ctrl, cost + STEP["out"], up if place[0] == "L" else True)

    def go_M(self, cost, mid, k):
        ps = self.facts(mid).params
        self.touch(mid, cost)
        if ps:
            p = ps[min(k, len(ps) - 1)]
            self.changes(("L", mid, p), self.changed.get((mid, p), ()), cost, False)

    def go_E(self, cost, mid):
        sites = self.sites(mid)
        for c, i in sites:
            step = cost + STEP["run"] + 0.5 * math.log2(len(sites))
            self.touch(c, step)
            call = self.facts(c).calls.get(i)
            if call:
                self.conditions(c, call.ctrl, step, True)
            self.push(("E", c), step)

    def sites(self, mid):
        """Calls that can enter the method; only the one in the stack when the stack names it."""
        all_sites = self.callers.get(mid, [])
        if mid in self.known:
            caller, line, name = self.known[mid]
            mine = [(c, i) for c, i in all_sites if c == caller]
            if not mine:
                mine = [(caller, i) for i, c in self.facts(caller).calls.items() if c.name == name]
            if mine:
                near = min(abs(self.facts(c).calls[i].line - line) if i in self.facts(c).calls else 999 for c, i in mine)
                return [(c, i) for c, i in mine if i in self.facts(c).calls and abs(self.facts(c).calls[i].line - line) == near] or mine
        return all_sites

    def why(self, node):
        """The chain of nodes from the start to this node."""
        out = []
        while node is not None and len(out) < 60:
            out.append(node)
            node = self.link.get(node)
        return out[::-1]
