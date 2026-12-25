"""Remove from the call graph what cannot have run, given the log lines that are present and absent.

A method that writes a log line on every run and whose line is absent did not run. A method that can be entered only through such methods did not run.
Everything else stays: a method is removed only with a proof. The proof needs a complete call graph and a complete log of the request.
"""


def callees(graph, mid):
    """Everything a method can enter: calls, constructors, calls made by the library or the language."""
    out = set()
    for ts in graph.s.targets_of.get(mid, ()):
        out.update(ts)
    out.update(graph.implicit.get(mid, ()))
    out.update(graph.hidden.get(mid, ()))
    for i in graph.facts(mid).calls:
        out.update(graph.lib.get((mid, i), ()))
    return out


def loading(graph):
    """What runs when a class is loaded, and the classes whose fields a method reads: {class: methods}, {method: classes}."""
    s = graph.s
    first = {}
    for t, ms in enumerate(s.type_methods):
        run = ms.get("<clinit>", []) + (ms.get("<init>", []) if s.type_facts(t)[1] == "enum" else [])
        if run:
            first[t] = run
    owner = {i: f[0] for f, i in s.field_ids.items()}
    reads = {}
    for m, f in s.reads.tolist():
        reads.setdefault(m, set()).add(owner[f])
    return first, reads


def possible(graph, roots, absent, seen=()):
    """Methods that may have run. roots: where the request enters. absent: methods whose log line is missing. seen: methods known to have run.

    A stronger rule, "a method that has to call an absent one did not run", is wrong: an exception can end it before that call. On 177 bugs it lost 7 causes."""
    first, reads = loading(graph)
    dead, kept, front, classes = set(absent) - set(seen), set(), list(roots) + list(seen), set()
    made = set()
    while front:
        m = front.pop()
        if m in kept or m in dead:
            continue
        kept.add(m)
        front += callees(graph, m) - kept
        for t in graph.made_in(m):
            if t not in made:
                made.add(t)
                front += graph.entries(t)  # the library can call what a new object overrides
        new = {graph.s.m_type[m]} | reads.get(m, set())
        while new:
            t = new.pop()
            if t not in classes:
                classes.add(t)
                front += first.get(t, [])
                new.update(graph.s._supers(t))
    return kept
