"""Temporary: what the original and the new code read from every file. python cmp_files.py OLD_RESEARCH_DIR LIMIT PACKS.zip ..."""
import collections, os, sys, time, zipfile
sys.path[:0] = [os.getcwd(), sys.argv[1] + "/flow", sys.argv[1] + "/scale"]
sys.setrecursionlimit(20000)
import flowfacts, javafacts
from javafacts import *
from src.javagraph import syntax, values
flag = lambda f, b: bool(f & b)
own = lambda r: "!" if r[:1] == "#" else r

def shape(x, F):
    if x == "": return ("this",)
    c, r = x[0], x[1:]
    if x == "!": return ("unknown",)
    if x == "0": return ("null",)
    if c == "^": return ("super", r)
    if c == "T": return ("type", r[1:], ())
    if c == "$": n, a = F.written[int(r)]; return ("type", n, a)
    if c == "?": return ("field", ("this",), r)
    if c == "=": return ("local", r)
    if c == ".": n, o = r.split("|", 1); return ("field", shape(o, F), n)
    if c == "[": return ("element", shape(r, F))
    if c == "@": return ("class", int(r))
    if c == "N": n, o = r[1:].split("|", 1); return ("inner", n, shape(o, F))
    if c == "#": return ("call", int(r))
    if c == "\\": return ("lambda", shape(r, F))
    if c == "%": n, r = r.split(":", 1); return ("arithmetic", shape(r[:int(n)], F), shape(r[int(n):], F))
    if c == "|": return ("choice", tuple(shape(y, F) for y in F.choices[int(r)]))
    if c == "p": n, r = r.split("|", 1); return ("component", int(n), shape(r, F))
    if c == "L": return ("lambda parameter", *map(int, r.split(":")))
    raise ValueError(x)

def atom(a, F):
    k = a[0]
    return {"v": lambda: ("local", a[1]), "f": lambda: ("field", shape(a[1], F), a[2]), "c": lambda: ("call", a[1]), "x": lambda: ("thrown", a[1]), "s": lambda: ("text", shape(a[1], F)),
            "t": lambda: ("this",), "i": lambda: ("elements", shape(a[1], F)), "l": lambda: ("runs", a[1], a[2]), "n": lambda: ("function", a[1]), "d": lambda: ("inside", a[1])}[k]()

def old_values(F):
    at = lambda s: frozenset(atom(a, F) for a in s)
    ro = lambda r: atom(r, F) if r else None
    ds = lambda x: [(at(d.atoms), d.ctrl, d.line) for d in x]
    hs = lambda x: {atom(r, F) for r in x}
    return dict(params=F.params, locals={k: (v, F.args.get(k, ())) for k, v in F.types.items()}, assignments={k: ds(v) for k, v in F.defs.items()},
      writes=[(shape(w.recv, F), w.name, at(w.atoms), w.ctrl, w.line) for w in F.writes],
      calls={i: (c.name, shape(c.where, F), at(c.recv), tuple(at(a) for a in c.args), c.ctrl, ro(c.root), tuple(ro(r) for r in c.roots), tuple(shape(x, F) for x in c.shapes), bool(c.bare), c.line, c.witness) for i, c in F.calls.items()},
      returns=ds(F.returns), throws=ds(F.throws), conditions=[at(c) for c in F.conds], statements=[(s.start, s.end, at(s.atoms), s.ctrl) for s in F.spots],
      stores=[(ro(r), at(a), c, l) for r, a, c, l in F.stores], captured=F.scopes, aliases={k: hs(v) for k, v in F.aliases.items() if v},
      kept=[(shape(o, F), n, hs(r)) for o, n, r in F.kept if r], returned=hs(F.returned), value_shapes={k: shape(v, F) for k, v in F.hints.items()}, functions=list(F.functions),
      class_uses=[(shape(s, F), c) for s, c in F.loads], selectors=[shape(s, F) for s in F.switches], loops=F.loops, can_throw=ds(F.risky), swallowed_calls=F.swallowed[0], swallowed_throws=F.swallowed[1])

def new_values(V):
    fs = frozenset
    ds = lambda x: [(fs(d.sources), d.conditions, d.line) for d in x]
    return dict(params=V.params, locals={k: tuple(v) for k, v in V.locals.items()}, assignments={k: ds(v) for k, v in V.assignments.items()},
      writes=[(w[0], w[1], fs(w[2]), *w[3:]) for w in V.writes], calls={i: (c[0], c[1], fs(c[2]), tuple(map(fs, c[3])), *c[4:]) for i, c in V.calls.items()},
      returns=ds(V.returns), throws=ds(V.throws), conditions=[fs(c) for c in V.conditions], statements=[(s[0], s[1], fs(s[2]), s[3]) for s in V.statements],
      stores=[(s[0], fs(s[1]), *s[2:]) for s in V.stores], captured=V.captured, aliases={k: set(v) for k, v in V.aliases.items()}, kept=[(o, n, set(r)) for o, n, r in V.kept],
      returned=set(V.returned), value_shapes=V.value_shapes, functions=list(V.functions), class_uses=list(V.class_uses), selectors=list(V.selectors), loops=list(V.loops),
      can_throw=ds(V.can_throw), swallowed_calls=set(V.swallowed_calls), swallowed_throws=set(V.swallowed_throws))

def declarations(old, rest, new):
    facts, enclosing, fields, results, limits, over, named, parents, marks, extending, private = rest
    n = len(new.types)
    yield "types", [t[:5] + (t[5], t[6]) for t in old[2]], [(t.name, t.kind, t.supers, t.start, t.end, {k: v.name for k, v in t.fields.items()}, t.outer) for t in new.types]
    yield "head", (old[0], [tuple(x) for x in old[1]]), (new.package, [tuple(x) for x in new.imports])
    yield "enclosing", enclosing, {i: t.method for i, t in enumerate(new.types) if t.method >= 0}
    yield "fields", {k: v for k, v in fields.items() if k[0] >= 0}, {(i, k): v.args for i, t in enumerate(new.types) for k, v in t.fields.items() if v.args}
    lim = {(i, k): v for i, t in enumerate(new.types) for k, v in t.type_params.items()} | {(None, i, k): v for i, m in enumerate(new.methods) for k, v in m.type_params.items()}
    lim |= {("args", i, None, k): tuple(v) for i, t in enumerate(new.types) for k, v in t.bound_args.items()} | {("args", None, i, k): tuple(v) for i, m in enumerate(new.methods) for k, v in m.bound_args.items()}
    yield "limits", {k: v for k, v in limits.items() if not (k[0] == -1 or k[0] == "args" and k[1] == -1)}, lim
    yield "results", results, {i: m.returns.args for i, m in enumerate(new.methods) if m.returns.args}
    yield "override", over, {i for i, m in enumerate(new.methods) if m.is_override and not m.is_constructor}
    yield "named", named, new.named_classes | {"#" + x for x in new.named_methods} | ({"?lookup"} if new.looks_up_methods else set())
    yield "parents", {i: parents.get(i, []) for i in range(n)}, {i: t.super_args for i, t in enumerate(new.types)}
    yield "marks", marks, new.annotation_classes
    yield "extending", {i for i in extending if i >= 0}, {i for i, t in enumerate(new.types) if t.extends_class}
    yield "private", {k for k in private if k[0] >= 0}, {(i, k) for i, t in enumerate(new.types) for k in t.private_fields}
    yield "count", len(old[3]), len(new.methods)
    for x, y in zip(old[3], new.methods):
        f = x[M_FLAGS]
        plain = not y.is_constructor and not y.is_initializer
        yield "method " + x[1], (x[0], x[1], x[2], x[3], x[4], x[5], *[flag(f, b) for b in (F_CTOR, F_STATIC, F_ABSTRACT, F_PUBLIC, F_CLINIT, F_NULLRET, F_FIELD, F_VARARGS)],
               plain and not y.is_field and [flag(f, b) for b in (F_PRIVATE, F_PACKAGE, F_ANNOTATED)],
               tuple((c[0], c[1], c[2], int(c[3][1:]) if c[3][:1] == "@" else {"": "this", "^": "super"}.get(c[3]) if c[0] == "<init>" else None) for c in x[M_CALLS]),
               tuple((own(r[0]), r[1]) for r in x[M_READS]), tuple((own(r[0]), r[1]) for r in x[M_WRITES]), tuple(l[:3] for l in x[M_LOGS]), len(x[M_THROWS]), tuple(x[M_TOKENS])), \
              (y.owner, y.name, y.params, y.returns.name, y.start, y.end, y.is_constructor, y.is_static, y.is_abstract, y.is_public, y.is_initializer, y.returns_null, y.is_field, y.is_varargs,
               plain and not y.is_field and [y.is_private, y.is_package, y.is_annotated],
               tuple(map(tuple, y.calls)), y.reads, y.writes, tuple(tuple(l[:3]) for l in y.logs), y.throws, y.words)

def main():
    limit, zips, seen = int(sys.argv[2]), sys.argv[3:], set()
    bad, spent_old, spent_new, n = collections.Counter(), 0, 0, 0
    for z in map(zipfile.ZipFile, zips):
        for name in z.namelist():
            if not name.startswith("blobs/") or name in seen or n >= limit: continue
            seen.add(name); src = z.read(name); n += 1
            t = time.process_time()
            try: f = javafacts.parse_file(src); old = (f.package, f.imports, f.types, f.methods)
            except Exception as e: old = None
            rest = flowfacts.safe(src, len(old[3]) or 1, f) if old else None
            spent_old += time.process_time() - t; t = time.process_time()
            try: tree = syntax.SyntaxTree(src); new = tree.source_file()
            except Exception as e: new = None
            if (old is None) != (new is None): bad["broken"] += 1; print("BROKEN", name, old is None, new is None); continue
            if old is None: continue
            try: got = values.read_values(tree)
            except (RecursionError, AttributeError, IndexError, TypeError) as e: got = None; error = e
            spent_new += time.process_time() - t
            for what, a, b in declarations(old, rest, new):
                if a != b:
                    bad[what.split()[0]] += 1
                    if bad[what.split()[0]] <= 3:
                        if isinstance(a, tuple) and isinstance(b, tuple) and len(a) == len(b): a, b = zip(*[(p, q) for p, q in zip(a, b) if p != q])
                        print(name, what, "\n   OLD", str(a)[:700], "\n   NEW", str(b)[:700])
            if got is None:
                if any(F is not flowfacts.EMPTY_FACTS for F in rest[0]): bad["broken values"] += 1; print("BROKEN VALUES", name, repr(error))
                continue
            for i, (F, V) in enumerate(zip(rest[0], got)):
                a, b = old_values(F), new_values(V)
                if a != b:
                    for k in a:
                        if a[k] != b[k]:
                            bad[k] += 1
                            if bad[k] <= 2: print(name, old[3][i][1], old[3][i][4], k, "\n   OLD", str(a[k])[:900], "\n   NEW", str(b[k])[:900])
    print(n, "files; different:", dict(bad) or "none", "; seconds old %.1f new %.1f" % (spent_old, spent_new))
    sys.exit(bool(bad))
main()
