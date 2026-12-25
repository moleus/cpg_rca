"""Remove from the call graph what cannot have run, given the log lines that are present and absent.

Three proofs that a method did not run:
1. it writes a log line on every run and the line is absent;
2. every way to enter it goes through methods that did not run;
3. it is a method of an object, and no method that may have run creates an object of its class or of a subclass.
Everything else stays. The proofs need a complete call graph and a complete log of the request.
"""

from collections import defaultdict

from javafacts import F_STATIC, M_CALLS, M_FLAGS, M_NAME, M_PARAMS


def callees(graph, mid):
    """What a method can enter: (calls and constructors, groups of methods that the library or the language can call)."""
    memo = graph.__dict__.setdefault("callee_memo", {})
    if mid not in memo:
        out = set()
        for ts, call in zip(graph.s.targets_of.get(mid, ()), graph.s.m(mid)[M_CALLS]):
            if call[3][:1] != "@":                    # an anonymous class is created here, its methods run when somebody calls them
                out.update(ts)
        out.update(graph.implicit.get(mid, ()))
        groups = set(graph.hidden.get(mid, ()))
        for i in graph.facts(mid).calls:
            groups.update(graph.lib.get((mid, i), ()))
        memo[mid] = out, groups
    return memo[mid]


class Loading:
    """What runs when a class is loaded and when its object is thrown away, which classes a method loads."""

    def __init__(self, graph):
        s = graph.s
        self.first = {}
        for t, ms in enumerate(s.type_methods):
            run = graph.initializers(t)
            if run:
                self.first[t] = run
        self.tables, self.top = defaultdict(set), {}      # javac keeps one table class for the switches over enums of one top class:
        for m in range(s.n):                              # the first of them initializes all these enums
            for shape in graph.facts(m).switches:
                t = graph.type_of(m, shape)
                if t >= 0 and s.type_facts(t)[1] == "enum":
                    top = s.m_type[m]
                    while s.outer(top) >= 0:
                        top = s.outer(top)
                    self.tables[top].add(t)
                    self.top[m] = top
        owner = {i: f[0] for f, i in s.field_ids.items()}
        self.reads = defaultdict(set)
        for table in (s.reads, s.writes):
            for m, f in table.tolist():
                self.reads[m].add(owner[f])
        self.last = {t: [m for m in ms["finalize"] if not s.m(m)[M_PARAMS]] for t, ms in enumerate(s.type_methods) if "finalize" in ms}
        self.free = [bool(s.m(m)[M_FLAGS] & F_STATIC) or s.m(m)[M_NAME][0] == "<" or s.type_facts(s.m_type[m])[1] in ("interface", "annotation", "enum")
                     for m in range(s.n)]


def possible(graph, roots, absent, seen=()):
    """Methods that may have run. roots: where the request enters. absent: methods whose log line is missing. seen: methods known to have run.

    A stronger rule, "a method that has to call an absent one did not run", is wrong: an exception can end it before that call. On 177 bugs it lost 7 causes."""
    if "loading" not in graph.__dict__:
        graph.loading = Loading(graph)
    s, load = graph.s, graph.loading
    dead, kept, classes, made, files, called = set(absent) - set(seen), set(), set(), set(), set(), set()
    waiting = defaultdict(list)                       # class -> its methods that somebody calls, while no object of the class exists
    front = list(roots) + list(seen)
    halted = set()
    sure = set(front)

    def create(t):
        for u in graph.line(t):
            if u not in made:
                made.add(u)
                front.extend(waiting.pop(u, ()))
                front.extend(load.last.get(u, ()))    # the machine runs finalize

    for m in sure:
        create(s.m_type[m])
    while front:
        m = front.pop()
        if m in kept:
            continue
        if m in dead:
            if s.m(m)[M_NAME] == "<init>" and m not in halted:      # super(..) and this(..) run before anything that a constructor logs
                halted.add(m)
                front += graph.implicit.get(m, [])
                front += [t for i, (name, *_) in enumerate(s.m(m)[M_CALLS]) if name == "<init>" and graph.facts(m).calls[i].where in ("", "^") for t in graph.targets(m, i)]
            continue
        home = s.m_type[m]
        if not load.free[m] and home not in made:
            waiting[home].append(m)
            continue
        kept.add(m)
        direct, groups = callees(graph, m)
        front += direct - kept
        for g in groups - called:
            called.add(g)
            front += graph.groups[g]
        if s.m(m)[M_NAME] == "<init>":
            create(home)
        new = {home} | load.reads.get(m, set()) | graph.made_in(m) | {t for t, _ in graph.loads_of(m)}
        if m in load.top:
            new |= load.tables[load.top[m]]
        for t in graph.made_in(m):
            create(t)
            front += graph.entries(t)                 # the library can call what a new object overrides
        fi = s.m_file[m]
        if fi not in files:                           # a class named by a literal can be created by reflection or replaced by a stub
            files.add(fi)
            new |= graph.reflected_in[fi]
            for t in graph.reflected_in[fi]:
                for u in graph.tree(t):
                    create(u)
        if m in graph.revives:                        # objects read from a stream are made without a constructor
            for t in graph.serial:
                create(t)
        while new:
            t = new.pop()
            if t not in classes:
                classes.add(t)
                front += load.first.get(t, [])
                if s.type_facts(t)[1] == "enum":      # its constants may be classes of their own
                    for u in graph.tree(t):
                        create(u)
                new.update(s._supers(t))
    return kept
