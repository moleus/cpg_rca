"""Constructs of Java 8-21 that gen.py did not write. Ranked by their number in Kafka, Flink, Spring and Hive (positions of the tree-sitter grammar that occur
there and never in 1500 generated programs), and by the four defects that the first check did not find (programs 668, 669, 671, 672).

A class whose name starts with Decoy is called for nothing: it has no way to the log line, so a slice with one of its methods is too large by a rule of Java."""

import re

import gen
from gen import Class, Context, production, scalar, wrapper


def unit(g, kind="class", package=None, name=None):
    """A type in a file of its own. It is not in g.classes, so no other construct adds a method to it."""
    t = Class(name or "%s%d" % (g.r.choice(gen.CLASSES), g.number()), kind, None, package or g.r.choice(g.packages))
    g.extra.append(t)
    return t


def quiet(t):
    """A place without variables; its lambdas take no name of the parameters around."""
    return Context(t, True, [], None, ["x", "a", "b", "c", "first", "args"], False)


def value(g, T):
    return g.mark(g.literal(T), T)


def method(g, t, name, params, ret, static, body, mods="public "):
    g.count += 1
    m = gen.Method(mods + ("static " if static else "") + (g.tn(ret) if ret is not None else "void") + " " + name + "(" + params + ")", g.number())
    m.lines += body if isinstance(body, list) else [body]
    t.members.append(m)


def ctor(g, t, params, body, mods="public "):
    first = body[0] + "\n" if body and body[0].startswith(("this(", "super(")) else ""
    t.members.append("%s%s(%s) { %szz.P.enter(%d);\n%s\n}" % (mods, t.name, params, first, g.number(), "\n".join(body[bool(first):])))


def decoy(g, k, T, names, field=None, ways=1):
    """A class with methods and a field of the same names as the real ones; it is made and called in k."""
    n = g.number()
    u = unit(g, name="Decoy%d" % n)
    word = g.tn(T)
    if field:
        u.members.append("public %s %s;" % (word, field))
    for x in names:
        method(g, u, x, "", T, False, ["%s%s;" % ("return " if not field else "%s = %s;\nreturn " % (field, value(g, T)), field or value(g, T))])
    if k.out is not None:
        for x in g.r.sample(names, min(ways, len(names))):
            k.out.append("new %s().%s();" % (u.name, x))


def called(g, c, T, d, body):
    """body(k) writes a new static method; the value of the construct is its call."""
    if not scalar(T) or g.full():
        return None
    return g.static_call(c, T, d, body)


# ---------- variables of patterns (668) ----------
@production(1.5)
def pattern_place(g, c, T, d):
    def body(k):
        B = unit(g)
        B.members.append("public final %s own;" % g.tn(T))
        ctor(g, B, "%s x" % g.tn(T), ["own = %s;" % g.mark(g.combine(T, "x", value(g, T)), T)])
        method(g, B, "owned", "", T, False, ["return own;"])
        record = g.chance(0.25)
        if record:
            R = unit(g, "record")
            R.params = "(%s part, %s kept)" % (g.tn(T), B.name)
        decoy(g, k, T, ["owned"], "own")
        a = g.name(k)
        k.out.append("Object %s = new %s(%s);" % (a, B.name, g.gen(k, T, d)))
        b = g.name(k)
        other = value(g, T)
        read = g.r.choice(["%s.own", "%s.own", "%s.owned()"]) % b
        test = "%s instanceof %s %s" % (a, B.name, b)
        if record:
            w = g.name(k)
            k.out.append("Object %s = new %s(%s, (%s) %s);" % (w, R.name, g.gen(k, T, d), B.name, a))
            v, b2 = g.name(k), g.name(k)
            test, read = g.r.choice([("%s instanceof %s(var %s, var %s)" % (w, R.name, v, b2), "%s.own" % b2),
                                     ("%s instanceof %s(var %s, %s %s)" % (w, R.name, v, B.name, b2), g.combine(T, v, "%s.own" % b2))])
        pick = "%s ? %s : %s" % (test, read, other)
        h = unit(g)
        method(g, h, "take", "%s x" % g.tn(T), T, True, ["return %s;" % g.mark("x", T)])
        ctor(g, h, "", [])
        h.members.append("public %s kept;" % g.tn(T))
        ctor(g, h, "%s x" % g.tn(T), ["kept = x;"])
        way = g.r.choice(["argument", "argument", "constructor", "lambda", "local", "guard", "negated", "concat", "array", "switch", "nested", "assign", "field"])
        r = g.name(k)
        if way == "argument":
            return "%s.take(%s)" % (h.name, pick)
        if way == "constructor":
            return "new %s(%s).kept" % (h.name, pick)
        if way == "lambda":
            k.out.append("Supplier<%s> %s = () -> %s;" % (g.tn(T, True), r, pick))
            return r + ".get()"
        if way == "local":
            k.out.append("%s %s = %s;" % (g.tn(T), r, pick))
            return r
        if way == "guard":
            k.out.append("if (%s && %s) {\nreturn %s;\n}" % (test, g.leaf(k, "boolean"), read))
            return other
        if way == "negated":
            k.out.append("if (!(%s)) {\nreturn %s;\n}" % (test, other))
            return read
        if way == "concat":
            return pick if T != "String" else '"" + (%s)' % pick
        if way == "array":
            k.out.append("%s[] %s = {%s, %s};" % (g.tn(T), r, pick, value(g, T)))
            return r + "[0]"
        if way == "switch":
            k.out.append("%s %s = switch (%s) {\ncase 1000 -> %s;\ndefault -> %s;\n};" % (g.tn(T), r, value(g, "int"), value(g, T), pick))
            return r
        if way == "nested":
            return "%s.take(%s.take(%s))" % (h.name, h.name, pick)
        if way == "assign":
            k.out.append("%s %s;\n%s = %s;" % (g.tn(T), r, r, pick))
            return r
        x = g.name(k)
        k.out.append("%s %s = new %s();\n%s.kept = %s;" % (h.name, x, h.name, x, pick))
        return x + ".kept"
    return called(g, c, T, d, body)


# ---------- files without methods (671) and data with fields only ----------
@production(1.5)
def data_file(g, c, T, d):
    def body(k):
        item = unit(g)
        item.members.append("public %s part;" % g.tn(T))
        ctor(g, item, "%s part" % g.tn(T), ["this.part = %s;" % g.mark("part", T)])
        method(g, item, "weigh", "", T, False, ["return %s;" % g.mark(g.combine(T, "part", value(g, T)), T)])
        box = unit(g, "record" if g.chance(0.2) else "interface" if g.chance(0.1) else "class")
        I = item.name
        fields = [("List<%s>" % I, "items", "new ArrayList<>()"), ("Map<String, %s>" % I, "byKey", "new HashMap<>()"), ("%s[]" % I, "slots", "new %s[2]" % I),
                  ("Deque<%s>" % I, "queue", "new ArrayDeque<>()"), ("AtomicReference<%s>" % I, "one", "new AtomicReference<>()"), ("List<List<%s>>" % I, "rows", "new ArrayList<>()")]
        f = g.r.choice(fields)
        x = g.name(k)
        if box.kind == "record":
            box.params = "(%s %s)" % (f[0], f[1])
            k.out.append("%s %s = new %s(%s);" % (box.name, x, box.name, f[2]))
            way = "%s.%s()" % (x, f[1])
        elif box.kind == "interface":
            box.members.append("%s %s = %s;" % (f[0], f[1].upper(), f[2]))
            way = "%s.%s" % (box.name, f[1].upper())
        else:
            static = g.chance(0.3)
            box.members.append("public %s%s %s;" % ("static " if static else "", f[0], f[1]))
            if not static:
                k.out.append("%s %s = new %s();" % (box.name, x, box.name))
            way = "%s.%s" % (box.name if static else x, f[1])
            k.out.append("%s = %s;" % (way, f[2]))
        decoy(g, k, T, ["weigh"], "part")
        new = "new %s(%s)" % (I, g.gen(k, T, d))
        name = f[1]
        if name == "items":
            k.out.append("%s.add(%s);" % (way, new))
            got = "%s.get(0)" % way
        elif name == "byKey":
            k.out.append('%s.put("a", %s);' % (way, new))
            got = '%s.get("a")' % way
        elif name == "slots":
            k.out.append("%s[0] = %s;" % (way, new))
            got = "%s[0]" % way
        elif name == "queue":
            k.out.append("%s.add(%s);" % (way, new))
            got = "%s.peek()" % way
        elif name == "one":
            k.out.append("%s.set(%s);" % (way, new))
            got = "%s.get()" % way
        else:
            k.out.append("%s.add(new ArrayList<>());\n%s.get(0).add(%s);" % (way, way, new))
            got = "%s.get(0).get(0)" % way
        how = g.r.choice(["call", "call", "var", "loop", "stream", "lambda"])
        if how == "call":
            return "%s.weigh()" % got
        r, e = g.name(k), g.name(k)
        if how == "var":
            k.out.append("var %s = %s;" % (r, got))
            return r + ".weigh()"
        all_ = {"items": way, "queue": way, "byKey": way + ".values()", "slots": "Arrays.asList(%s)" % way, "rows": way + ".get(0)", "one": "List.of(%s.get())" % way}[name]
        if how == "stream":
            return "%s.stream().filter(%s -> %s != null).map(%s).findFirst().get()" % (all_, e, e, g.r.choice(["%s::weigh" % I, "%s -> %s.weigh()" % (e, e)]))
        k.out.append("%s %s = %s;" % (g.tn(T), r, value(g, T)))
        if how == "loop":
            k.out.append("for (var %s : %s) {\nif (%s != null) {\n%s = %s.weigh();\n}\n}" % (e, all_, e, r, e))
            return r
        a = g.name(k)
        k.out.append("List<%s> %s = new ArrayList<>();\n%s.forEach(%s -> {\nif (%s != null) {\n%s.add(%s.weigh());\n}\n});" % (g.tn(T, True), a, all_, e, e, a, e))
        return "%s.get(0)" % a
    return called(g, c, T, d, body)


@production(0.7)
def constant_file(g, c, T, d):
    """Constants of an interface or a class without methods: by the name of the type, by inheritance, by import static."""
    def body(k):
        K = unit(g, g.r.choice(["interface", "class"]))
        m = unit(g)
        method(g, m, "load", "", T, True, ["return %s;" % g.gen(quiet(m), T, 1)])
        K.members.append("%s%s LIMIT = %s.load();" % ("" if K.kind == "interface" else "public static final ", g.tn(T), m.name))
        K.members.append("%s%s OTHER = %s;" % ("" if K.kind == "interface" else "public static ", g.tn(T), value(g, T)))
        user = unit(g)
        if K.kind == "interface" and g.chance(0.6):
            user.impls.append(K.name)
        elif K.kind == "class" and g.chance(0.5):
            user.sup = K.name
        inherited = bool(user.impls or user.sup)
        name = "LIMIT" if inherited else K.name + ".LIMIT"
        method(g, user, "read", "", T, g.chance(0.5) and True, ["return %s;" % name])
        static = user.members[-1].head.startswith("public static")
        return "%s.read()" % (user.name if static else "new %s()" % user.name)
    return called(g, c, T, d, body)


# ---------- guards, null, lazy fields ----------
@production(1.5)
def guards(g, c, T, d):
    def body(k):
        word = g.tn(T, True)
        t = unit(g)
        way = g.r.choice(["lazy", "clauses", "null_local", "null_argument", "chain", "while"])
        if way == "lazy":
            static = g.chance(0.5)
            t.members.append("private %s%s cache;" % ("static " if static else "", word))
            method(g, t, "load", "", T, static, ["return %s;" % g.gen(quiet(t), T, 1)])
            method(g, t, "cached", "", T, static, ["if (cache == null) cache = load();", "return cache;"])
            x = g.name(k)
            if not static:
                k.out.append("%s %s = new %s();" % (t.name, x, t.name))
            on = t.name if static else x
            if g.chance(0.5):
                k.out.append("%s.cached();" % on)
            return "%s.cached()" % on
        if way == "clauses":
            flag = unit(g)
            method(g, flag, "on", "", "boolean", True, ["return %s;" % value(g, "boolean")])
            method(g, t, "pick", "%s a, %s b" % (word, word), T, True,
                   ["if (a == null) return b;", "if (!%s.on()) return a;\nelse if (b != null && %s.on()) return b;" % (flag.name, flag.name),
                    "else if (a.equals(b)) throw new IllegalStateException(\"same\");", "return a;"])
            return "%s.pick(%s, %s)" % (t.name, g.gen(k, T, d), g.gen(k, T, d))
        if way == "null_local":
            x = g.name(k)
            k.out.append("%s %s = null;" % (word, x))
            k.out.append("if (%s) %s = %s;" % (g.cond(k, d), x, g.gen(k, T, d)))
            return g.r.choice(["%s == null ? %s : %s" % (x, value(g, T), x), "%s != null ? %s : %s" % (x, x, value(g, T)),
                               "Objects.requireNonNullElse(%s, %s)" % (x, value(g, T)), "Optional.ofNullable(%s).orElse(%s)" % (x, value(g, T))])
        if way == "null_argument":
            method(g, t, "or", "%s a, %s b" % (word, word), T, True, ["return a == null ? b : a;"])
            return "%s.or(%s ? null : %s, %s)" % (t.name, g.atom(g.cond(k, d)), g.atom(g.gen(k, T, d)), g.gen(k, T, d))
        more = "below%d" % g.number()
        method(g, t, more, "int n", "boolean", True, ["return n < %s;" % g.mark("2", "int")])
        x, i = g.name(k), g.name(k)
        k.out.append("%s %s = %s;\nint %s = 0;" % (word, x, value(g, T), i))
        if way == "chain":
            k.out.append("if (%s.%s(%s)) %s = %s;\nelse if (%s) %s = %s;\nelse throw new IllegalStateException();" % (
                t.name, more, i, x, g.gen(k, T, d), g.cond(k, d), x, g.gen(k, T, d)))
        else:
            k.out.append("while (%s.%s(%s++)) %s = %s;" % (t.name, more, i, x, g.combine(T, x, g.gen(k, T, d))))
        return x
    return called(g, c, T, d, body)


# ---------- work in constructors and initializers ----------
@production(1.2)
def ctor_work(g, c, T, d):
    def body(k):
        word = g.tn(T)
        h = unit(g)
        method(g, h, "scale", "%s x" % word, T, True, ["return %s;" % g.mark(g.combine(T, "x", value(g, T)), T)])
        method(g, h, "log", "List<%s> to, %s x" % (g.tn(T, True), word), None, True, ["to.add(x);"])
        t = unit(g)
        t.members.append("public final List<%s> seen = new ArrayList<>();" % g.tn(T, True))
        t.members.append("public %s got;" % word)
        if g.chance(0.5):
            t.members.append("{ zz.P.enter(%d);\n%s.log(seen, %s);\n}" % (g.number(), h.name, value(g, T)))
        lines = ["%s first = %s.scale(x);" % (word, h.name)]
        way = g.r.choice(["if", "loop", "call", "try", "stream"])
        if way == "if":
            lines.append("if (%s) got = first;\nelse got = %s;" % (g.gen(quiet(t), "boolean", 1), value(g, T)))
        elif way == "loop":
            lines.append("for (%s y : new %s[] {first, x}) {\n%s.log(seen, y);\n}\ngot = seen.get(seen.size() - 2);" % (word, word, h.name))
        elif way == "call":
            lines.append("%s.log(seen, first);\ngot = seen.get(seen.size() - 1);" % h.name)
        elif way == "try":
            lines.append('try {\nif (%s) throw new IllegalStateException("no");\ngot = first;\n} catch (IllegalStateException e) {\ngot = %s;\n}' % (
                g.gen(quiet(t), "boolean", 1), value(g, T)))
        else:
            lines.append("got = Stream.of(first).map(%s::scale).findFirst().get();" % h.name)
        ctor(g, t, "%s x" % word, lines)
        chain = g.r.choice(["plain", "this", "super", "anonymous"])
        if chain == "this":
            ctor(g, t, "", ["this(%s);" % g.r.choice(["%s.scale(%s)" % (h.name, value(g, T)), "%s.scale(%s) " % (h.name, value(g, T)), value(g, T)])])
            return "new %s().got" % t.name
        if chain == "super":
            s = unit(g)
            s.sup = t.name
            s.members.append("public static final %s BASE = %s.scale(%s);" % (word, h.name, value(g, T)))
            ctor(g, s, "%s x" % word, ["super(%s ? %s.scale(x) : BASE);" % (g.gen(quiet(s), "boolean", 1), h.name)])
            return "new %s(%s).got" % (s.name, g.gen(k, T, d))
        if chain == "anonymous":
            x = g.name(k)
            k.out.append("%s %s = new %s(%s) {\n{\ngot = %s.scale(got);\n}\n};" % (t.name, x, t.name, g.gen(k, T, d), h.name))
            return x + ".got"
        return "new %s(%s).got" % (t.name, g.gen(k, T, d))
    return called(g, c, T, d, body)


# ---------- the same simple name for different classes ----------
@production(1.2)
def namesake(g, c, T, d):
    def body(k):
        word = g.tn(T)
        A, B = unit(g), unit(g)
        name = g.r.choice(["Builder", "Config", "Key", "Result", "Slot", "Info"])
        for o, real in ((A, True), (B, False)):
            inner = Class(name if real else name, g.r.choice(["class", "class", "record"]), o, o.package)
            if inner.kind == "record":
                inner.params = "()"
            method(g, inner, "size", "", T, False, ["return %s;" % value(g, T)])
            method(g, inner, "of", "%s x" % word, T, True, ["return %s;" % g.mark(g.combine(T, "x", value(g, T)), T)])
            o.members.append(inner)
        ask = "ask%d" % g.number()
        method(g, A, ask, "%s x" % word, T, True, ["return %s;" % g.r.choice(["%s.of(x)" % name, "new %s().size()" % name])])
        method(g, B, ask, "%s x" % word, T, True, ["return %s.of(x);" % name])
        k.out.append("%s.%s(%s);" % (B.name, ask, value(g, T)))
        way = g.r.choice(["qualified", "inside", "inherited", "variable"])
        if way == "qualified":
            return g.r.choice(["new %s.%s().size()" % (A.name, name), "%s.%s.of(%s)" % (A.name, name, g.gen(k, T, d))])
        if way == "inside":
            return "%s.%s(%s)" % (A.name, ask, g.gen(k, T, d))
        s = unit(g)
        if way == "inherited":
            s.sup = A.name
            method(g, s, "use", "%s x" % word, T, True, ["%s it = new %s();" % (name, name), "return %s;" % g.combine(T, "it.size()", "x")])
            return "%s.use(%s)" % (s.name, g.gen(k, T, d))
        method(g, s, "use", "%s %s" % (word, A.name.lower()), T, True, ["var it = new %s.%s();" % (A.name, name), "return %s;" % g.combine(T, "it.size()", A.name.lower())])
        return "%s.use(%s)" % (s.name, g.gen(k, T, d))
    return called(g, c, T, d, body)


# ---------- generics with bounds ----------
@production(1.2)
def bounded_types(g, c, T, d):
    def body(k):
        word, boxed = g.tn(T), g.tn(T, True)
        S = unit(g, g.r.choice(["interface", "class"]))
        if S.kind == "interface":
            S.members.append("%s area();" % word)
        else:
            S.abstract = True
            S.members.append("public abstract %s area();" % word)
        P = unit(g)
        if S.kind == "interface":
            P.impls.append(S.name)
        else:
            P.sup = S.name
        P.members.append("private final %s side;" % word)
        ctor(g, P, "%s side" % word, ["this.side = side;"])
        method(g, P, "area", "", T, False, ["return %s;" % g.mark(g.combine(T, "side", value(g, T)), T)])
        decoy(g, k, T, ["area"])
        h = unit(g)
        way = g.r.choice(["method", "wildcard", "class", "nested", "witness"])
        x = g.name(k)
        k.out.append("List<%s> %s = new ArrayList<>();\n%s.add(new %s(%s));" % (P.name, x, x, P.name, g.gen(k, T, d)))
        if way == "method":
            method(g, h, "total", "List<E> xs", T, False, ["%s got = %s;" % (word, value(g, T)), "for (E one : xs) {\ngot = one.area();\n}", "return got;"],
                   mods="public static <E extends %s> " % S.name)
            return "%s.total(%s)" % (h.name, x)
        if way == "wildcard":
            method(g, h, "total", "List<? extends %s> xs" % S.name, T, True, ["return xs.get(0).area();"])
            return "%s.total(%s)" % (h.name, x)
        if way == "class":
            h.params = "<V extends %s>" % S.name
            h.members.append("private V kept;")
            method(g, h, "keep", "V v", None, False, ["kept = v;"])
            method(g, h, "measure", "", T, False, ["return kept.area();"])
            y = g.name(k)
            k.out.append("%s<%s> %s = new %s<>();\n%s.keep(%s.get(0));" % (h.name, P.name, y, h.name, y, x))
            return y + ".measure()"
        if way == "nested":
            y = g.name(k)
            k.out.append('Map<String, List<%s>> %s = new HashMap<>();\n%s.computeIfAbsent("a", key -> new ArrayList<>()).addAll(%s);' % (S.name, y, y, x))
            return '%s.get("a").get(0).area()' % y
        h.members.append("public static <E> E same(E e) { zz.P.enter(%d);\nreturn e;\n}" % g.number())
        return "%s.<%s>same(%s.get(0)).area()" % (h.name, S.name, x)
    return called(g, c, T, d, body)


# ---------- inheritance across files ----------
@production(1.5)
def family_files(g, c, T, d):
    def body(k):
        word = g.tn(T)
        base = unit(g)
        sub = unit(g, package=base.package if g.chance(0.5) else None)
        base.abstract = g.chance(0.5)
        base.members.append("protected %s held = %s;" % (word, value(g, T)))
        base.members.append("protected static %s shared;" % word)
        method(g, base, "hook", "", T, False, ["return %s;" % g.combine(T, "held", value(g, T))], mods="protected ")
        method(g, base, "template", "", T, False, ["return hook();"])
        method(g, base, "put", "%s x" % word, None, False, ["held = %s;" % g.mark("x", T)])
        method(g, base, "share", "%s x" % word, None, True, ["shared = x;"])
        sub.sup = base.name
        way = g.r.choice(["override", "super", "hiding", "static", "anonymous", "reference", "braces", "cast"])
        sub.package = base.package if way == "hiding" else sub.package         # held is protected
        x = g.name(k)
        new = "%s %s = new %s();" % (base.name, x, sub.name)
        if way == "override":
            method(g, sub, "hook", "", T, False, ["return %s;" % g.combine(T, "super.hook()", value(g, T))], mods="@Override\nprotected ")
            k.out.append("%s\n%s.put(%s);" % (new, x, g.gen(k, T, d)))
            return x + ".template()"
        if way == "super":
            method(g, sub, "both", "%s x" % word, T, False, ["super.put(x);", "return %s;" % g.combine(T, "super.held", "this.template()")])
            return "new %s().both(%s)" % (sub.name, g.gen(k, T, d))
        if way == "hiding":
            sub.members.append("protected %s held = %s;" % (word, value(g, T)))
            method(g, sub, "read", "", T, False, ["return %s;" % g.combine(T, "held", "((%s) this).held" % base.name)])
            k.out.append("%s %s = new %s();\n%s.put(%s);" % (sub.name, x, sub.name, x, g.gen(k, T, d)))
            return x + ".read()"
        if way == "static":
            method(g, sub, "read", "", T, True, ["return %s;" % g.r.choice(["shared", "%s.shared" % base.name])])
            k.out.append("%s.share(%s);" % (sub.name, g.gen(k, T, d)))
            return sub.name + ".read()"
        base.abstract = False
        if way == "anonymous":
            k.out.append("%s %s = new %s() {\n@Override\nprotected %s hook() {\nzz.P.step();\nreturn %s;\n}\n};" % (
                base.name, x, base.name, word, g.mark(g.combine(T, "held", value(g, T)), T)))
            k.out.append("%s.put(%s);" % (x, g.gen(k, T, d)))
            return x + ".template()"
        if way == "reference":
            method(g, sub, "hook", "", T, False, ["return %s;" % value(g, T)], mods="@Override\nprotected ")
            method(g, sub, "both", "", T, False, ["Supplier<%s> up = super::hook;" % g.tn(T, True), "Supplier<%s> own = this::hook;" % g.tn(T, True),
                                                  "return %s;" % g.combine(T, "up.get()", "own.get()")])
            return "new %s().both()" % sub.name
        if way == "braces":
            y = g.name(k)
            k.out.append("List<%s> %s = new ArrayList<>() {{\nadd(%s);\n}};" % (g.tn(T, True), y, g.gen(k, T, d)))
            return y + ".get(0)"
        method(g, sub, "more", "", T, False, ["return %s;" % g.combine(T, "held", value(g, T))])
        k.out.append("Object %s = new %s();\n((%s) %s).put(%s);" % (x, sub.name, base.name, x, g.gen(k, T, d)))
        return "((%s) %s).more()" % (sub.name, x)
    return called(g, c, T, d, body)


# ---------- callbacks through the JDK ----------
@production(1.5)
def jdk_callbacks(g, c, T, d):
    def body(k):
        word, boxed = g.tn(T), g.tn(T, True)
        h = unit(g)
        method(g, h, "make", "%s x" % word, T, True, ["return %s;" % g.mark(g.combine(T, "x", value(g, T)), T)])
        method(g, h, "keep", "List<%s> to, %s x" % (boxed, word), None, True, ["to.add(%s.make(x));" % h.name])
        v = g.name(k)                        # a lambda can name only a variable that does not change
        k.out.append("%s %s = %s;" % (word, v, g.gen(k, T, d)))
        x, got = g.name(k), g.name(k)
        k.out.append("List<%s> %s = new ArrayList<>();" % (boxed, got))
        way = g.r.choice(["map_each", "remove_if", "compare", "queue", "collect", "group", "absent", "optional", "stages", "compose", "executor", "thread", "flat",
                          "iterate", "array_ref", "iterable"])
        a, b = g.name(k), g.name(k)
        if way == "map_each":
            k.out.append('Map<String, %s> %s = new TreeMap<>();\n%s.put("a", %s);\n%s.forEach((%s, %s) -> %s.keep(%s, %s));' % (boxed, x, x, v, x, a, b, h.name, got, b))
        elif way == "remove_if":
            k.out.append("List<%s> %s = new ArrayList<>(List.of(%s));\n%s.removeIf(%s -> {\n%s.keep(%s, %s);\nreturn false;\n});" % (boxed, x, v, x, a, h.name, got, a))
        elif way == "compare":
            k.out.append("List<%s> %s = new ArrayList<>(List.of(%s, %s));\n%s.sort((%s, %s) -> {\nif (%s.isEmpty()) {\n%s.keep(%s, %s);\n}\nreturn 0;\n});" % (
                boxed, x, v, value(g, T), x, a, b, got, h.name, got, v if re.fullmatch(r"\w+", v) else value(g, T)))
        elif way == "queue":
            k.out.append("PriorityQueue<%s> %s = new PriorityQueue<>((%s, %s) -> ((%s) %s.make(%s)).compareTo(%s.make(%s)));\n%s.add(%s);\n%s.add(%s);\n%s.add(%s.peek());" % (
                boxed, x, a, b, boxed, h.name, a, h.name, b, x, v, x, value(g, T), got, x))
        elif way == "collect":
            k.out.append('%s.addAll(Stream.of(%s).collect(Collectors.toMap(%s -> "k", %s::make)).values());' % (got, v, a, "%s -> %s.make(%s)" % (b, h.name, b) if g.chance(0.5) else h.name) if False else
                         '%s.addAll(Stream.of(%s).collect(Collectors.toMap(%s -> "k", %s -> %s.make(%s))).values());' % (got, v, a, b, h.name, b))
        elif way == "group":
            k.out.append('%s.addAll(Stream.of(%s).map(%s::make).collect(Collectors.groupingBy(%s -> "k")).get("k"));' % (got, v, h.name, a))
        elif way == "absent":
            k.out.append('Map<%s, %s> %s = new HashMap<>();\n%s.add(%s.computeIfAbsent(%s, %s::make));' % (boxed, boxed, x, got, x, v, h.name))
        elif way == "optional":
            k.out.append("Optional.of(%s).ifPresentOrElse(%s -> %s.keep(%s, %s), () -> %s.keep(%s, %s));" % (v, a, h.name, got, a, h.name, got, value(g, T)))
        elif way == "stages":
            k.out.append("CompletableFuture.supplyAsync(() -> %s, Runnable::run).thenApply(%s::make).thenAccept(%s -> %s.add(%s)).join();" % (v, h.name, a, got, a))
        elif way == "compose":
            k.out.append("CompletableFuture.completedFuture(%s).thenCompose(%s -> CompletableFuture.completedFuture(%s.make(%s))).whenComplete((%s, error) -> %s.add(%s)).join();" % (
                v, a, h.name, a, b, got, b))
        elif way == "executor":
            k.out.append("var %s = java.util.concurrent.Executors.newSingleThreadExecutor();\ntry {\n%s.add(%s.submit(() -> %s.make(%s)).get());\n} catch (Exception e) {\n"
                         "throw new IllegalStateException(e);\n} finally {\n%s.shutdown();\n}" % (x, got, x, h.name, v, x))
        elif way == "thread":
            k.out.append("Thread %s = new Thread(() -> %s.keep(%s, %s));\n%s.start();\ntry {\n%s.join();\n} catch (InterruptedException e) {\nthrow new IllegalStateException(e);\n}" % (
                x, h.name, got, v, x, x))
        elif way == "flat":
            k.out.append("Stream.of(List.of(%s)).flatMap(List::stream).map(%s::make).forEachOrdered(%s::add);" % (v, h.name, got))
        elif way == "iterate":
            k.out.append("Stream.%s.limit(2).forEach(%s -> %s.keep(%s, %s));" % (g.r.choice(["iterate(%s, %s -> %s.make(%s))" % (v, b, h.name, b), "generate(() -> %s.make(%s))" % (h.name, v)]), a, h.name, got, a))
        elif way == "array_ref":
            k.out.append("%s[] %s = Stream.of(%s).map(%s::make).toArray(%s[]::new);\n%s.add(%s[0]);" % (boxed, x, v, h.name, boxed, got, x))
        else:
            it = unit(g)
            it.impls.append("Iterable<%s>" % boxed)
            it.members.append("private final %s one;" % word)
            ctor(g, it, "%s one" % word, ["this.one = one;"])
            method(g, it, "iterator", "", None, False, [], mods="@Override\npublic ")
            it.members[-1].head = "@Override\npublic Iterator<%s> iterator()" % boxed
            it.members[-1].lines.append("return List.of(%s.make(one)).iterator();" % h.name)
            if g.chance(0.5):
                k.out.append("new %s(%s).forEach(%s -> %s.keep(%s, %s));" % (it.name, v, a, h.name, got, a))
            else:
                k.out.append("for (%s %s : new %s(%s)) {\n%s.keep(%s, %s);\n}" % (word, a, it.name, v, h.name, got, a))
        return "%s.get(0)" % got
    return called(g, c, T, d, body)


# ---------- statements ----------
@production(1.2)
def statements(g, c, T, d):
    def body(k):
        word = g.tn(T)
        t = unit(g)
        way = g.r.choice(["switch_return", "switch_string", "yield_old", "compound", "resources", "own_error", "finally_wins", "synchronized"])
        v = g.gen(k, T, d)
        if way in ("switch_return", "switch_string", "yield_old"):
            string = way == "switch_string"
            method(g, t, "kind", "", "String" if string else "int", True, ["return %s;" % (g.mark('"a"', "String") if string else g.mark("1", "int"))])
            labels = ['"a"', '"b"'] if string else ["1", "2"]
            if way == "yield_old":
                method(g, t, "pick", "%s a, %s b" % (word, word), T, True, ["%s got = switch (kind()) {\ncase %s: yield a;\ncase %s: yield b;\ndefault: throw new IllegalStateException();\n};" % (
                    word, labels[0], labels[1]), "return got;"])
            else:
                method(g, t, "pick", "%s a, %s b" % (word, word), T, True, ["switch (kind()) {\ncase %s:\nreturn a;\ncase %s:\nreturn b;\ndefault:\nthrow new IllegalStateException();\n}" % (labels[0], labels[1])])
            return "%s.pick(%s, %s)" % (t.name, v, g.gen(k, T, d))
        x = g.name(k)
        if way == "compound":
            y = g.name(k)
            k.out.append("int %s = %s;\nint %s = %s;" % (x, value(g, "int"), y, value(g, "int")))
            k.out.append("%s %s %s;" % (x, g.r.choice(["-=", "*=", "^=", "|=", "&=", "<<=", ">>=", ">>>=", "%=", "/="]), y))
            return g.convert(k, x, "int", T) or k.out.append("int[] slots = {0};\nslots[0] ^= %s;" % x) or g.combine(T, v, '"" + slots[0]' if T == "String" else v)
        if way == "resources":
            r = unit(g)
            r.impls.append("AutoCloseable")
            r.members.append("public final List<%s> done = new ArrayList<>();" % g.tn(T, True))
            r.members.append("private final %s one;" % word)
            ctor(g, r, "%s one" % word, ["this.one = one;"])
            method(g, r, "close", "", None, False, ["done.add(one);"], mods="@Override\npublic ")
            y = g.name(k)
            k.out.append("%s %s = new %s(%s);" % (r.name, x, r.name, v))
            if g.chance(0.5):
                k.out.append("try (%s) {\nzz.P.step();\n}" % x)
            else:
                k.out.append("try (%s; %s %s = new %s(%s)) {\n%s.done.add(%s);\n} catch (Exception e) {\nthrow new IllegalStateException(e);\n}" % (
                    x, r.name, y, r.name, value(g, T), x, value(g, T)))
            return x + ".done.get(0)"
        if way == "own_error":
            base, sub = unit(g), unit(g)
            base.sup = "RuntimeException"
            base.members.append("public final %s seen;" % word)
            ctor(g, base, "%s seen" % word, ['super("bad " + seen);', "this.seen = seen;"])
            sub.sup = base.name
            ctor(g, sub, "%s seen" % word, ["super(%s);" % g.mark(g.combine(T, "seen", value(g, T)), T)])
            method(g, t, "fail", "%s a" % word, None, True, ["if (a.equals(a)) throw new %s(a);" % sub.name] if T not in ("int", "boolean", "long", "char", "double") else ["throw new %s(a);" % sub.name])
            y = g.name(k)
            caught = g.r.choice(["%s %s" % (base.name, y), "final %s %s" % (base.name, y), "%s | ArithmeticException %s" % (sub.name, y)])
            read = "((%s) %s).seen" % (base.name, y) if "|" in caught else y + ".seen"
            k.out.append("%s %s = %s;\ntry {\n%s.fail(%s);\n} catch (%s) {\n%s = %s;\n}" % (word, x, value(g, T), t.name, v, caught, x, read))
            return x
        if way == "finally_wins":
            method(g, t, "pick", "%s a, %s b" % (word, word), T, True, ["try {\nreturn a;\n} finally {\nif (%s) return b;\n}" % g.gen(quiet(t), "boolean", 1)])
            return "%s.pick(%s, %s)" % (t.name, v, g.gen(k, T, d))
        t.members.append("private %s%s%s kept;" % (g.r.choice(["static ", "volatile static ", "static transient "]), "", word))
        method(g, t, "set", "final %s a" % word, None, True, ["kept = a;"], mods="public synchronized ")
        method(g, t, "get", "", T, True, ["synchronized (%s.class) {\nreturn kept;\n}" % t.name], mods=g.r.choice(["public ", "public synchronized "]))
        k.out.append("%s.set(%s);" % (t.name, v))
        return t.name + ".get()"
    return called(g, c, T, d, body)


# ---------- a value in different positions ----------
@production(2)
def placed(g, c, T, d):
    def body(k):
        word, boxed = g.tn(T), g.tn(T, True)
        e = g.name(k)
        k.out.append("%s %s = %s;" % (word, e, g.gen(k, T, d)))
        x = g.name(k)
        way = g.r.choice(["record", "array", "cast", "lambda_cast", "enum", "static_field", "static_block", "ternary_ref", "if_return", "two_dim", "null_check"])
        if way == "record":
            R = unit(g, "record")
            R.params = "(%s first, %s second)" % (word, word)
            return "new %s(%s, %s).first()" % (R.name, e, value(g, T))
        if way == "array":
            k.out.append("%s[] %s = new %s[] {%s, %s};" % (word, x, word, e, value(g, T)))
            return x + "[0]"
        if way == "two_dim":
            k.out.append("%s[][] %s = {{%s}, {%s}};" % (word, x, e, value(g, T)))
            return x + "[0][0]"
        if way == "cast":
            k.out.append("Object %s = %s;" % (x, e))
            return "(%s) %s" % (boxed, x)
        if way == "lambda_cast":
            return "((Supplier<%s>) () -> %s).get()" % (boxed, e)
        h = unit(g, "enum" if way == "enum" else "class")
        method(g, h, "make", "%s x" % word, T, True, ["return %s;" % g.mark("x", T)])
        if way == "enum":
            h.constants = ["ONE(%s.make(%s))" % (h.name, g.gen(quiet(h), T, 1)), "TWO(%s)" % value(g, T)]
            h.members.append("public final %s held;" % word)
            ctor(g, h, "%s held" % word, ["this.held = held;"], mods="")
            k.out.append("%s.make(%s);" % (h.name, e))
            return "%s.ONE.held" % h.name
        if way == "static_field":
            h.members.append("public static %s kept = %s.make(%s);" % (word, h.name, g.gen(quiet(h), T, 1)))
            k.out.append("if (%s) {\n%s.kept = %s;\n}" % (g.cond(k, d), h.name, e))
            return h.name + ".kept"
        if way == "static_block":
            h.members.append("public static %s kept;" % word)
            h.members.append("static { zz.P.enter(%d);\nif (%s) kept = %s.make(%s);\nelse kept = %s;\n}" % (
                g.number(), g.gen(quiet(h), "boolean", 1), h.name, g.gen(quiet(h), T, 1), value(g, T)))
            return h.name + ".kept"
        if way == "ternary_ref":
            y = g.name(k)
            k.out.append("Function<%s, %s> %s = %s ? %s::make : %s -> %s;" % (boxed, boxed, x, g.cond(k, d), h.name, y, y))
            return "%s.apply(%s)" % (x, e)
        if way == "if_return":
            method(g, h, "first", "%s a, boolean c" % word, T, True, ["if (c) return %s.make(a);" % h.name, "return %s;" % value(g, T)])
            return "%s.first(%s, %s)" % (h.name, e, g.cond(k, d))
        method(g, h, "maybe", "%s a" % boxed, T, True, ["return a == null || !a.equals(a) ? %s : a;" % value(g, T)])
        return "%s.maybe(%s)" % (h.name, e)
    return called(g, c, T, d, body)


# ---------- functions kept in constants: tables of strategies ----------
@production(1.5)
def strategies(g, c, T, d):
    def body(k):
        word, boxed = g.tn(T), g.tn(T, True)
        h = unit(g)
        fn = "Function<%s, %s>" % (boxed, boxed)
        for x in ("left", "right"):
            method(g, h, x, "%s x" % word, T, True, ["return %s;" % g.mark(g.combine(T, "x", value(g, T)), T)])
        decoy(g, k, T, ["apply"])
        v = g.name(k)
        k.out.append("%s %s = %s;" % (word, v, g.gen(k, T, d)))
        way = g.r.choice(["field_map", "enum", "constructors", "composed", "field_lambda", "inner", "switch_function", "listeners", "nested"])
        t = unit(g, "enum" if way == "enum" else "class")
        pick = g.r.choice(["a", "b"])
        if way == "field_map":
            t.members.append('public static final Map<String, %s> TABLE = Map.of("a", %s::left, "b", x -> %s.right(x));' % (fn, h.name, h.name))
            return '%s.TABLE.get("%s").apply(%s)' % (t.name, pick, v)
        if way == "enum":
            t.constants = ["ONE(%s::left)" % h.name, "TWO(x -> %s.right(x))" % h.name]
            t.members.append("private final %s code;" % fn)
            ctor(g, t, "%s code" % fn, ["this.code = code;"], mods="")
            method(g, t, "run", "%s x" % word, T, False, ["return code.apply(x);"])
            x = g.name(k)
            k.out.append("%s %s = %s ? %s.ONE : %s.TWO;" % (t.name, x, g.cond(k, d), t.name, t.name))
            return "%s.run(%s)" % (x, v)
        if way == "constructors":
            base = unit(g, "interface")
            base.members.append("%s apply();" % word)
            for o in (t, unit(g)):
                o.impls.append(base.name)
                o.members.append("private final %s part = %s;" % (word, value(g, T)))
                method(g, o, "apply", "", T, False, ["return part;"], mods="@Override\npublic ")
            x = g.name(k)
            k.out.append('Map<String, Supplier<%s>> %s = new HashMap<>();\n%s.put("a", %s::new);\n%s.put("b", () -> new %s());' % (
                base.name, x, x, t.name, x, g.extra[-1].name))
            return '%s.get("%s").get().apply()' % (x, pick)
        if way == "composed":
            x = g.name(k)
            a = "((%s) %s::left)" % (fn, h.name)
            k.out.append("%s %s = %s.%s(%s::right);" % (fn, x, a, g.r.choice(["andThen", "compose"]), h.name))
            return "%s.apply(%s)" % (x, v)
        if way == "field_lambda":
            t.members.append("private final %s code = x -> {\nzz.P.step();\nreturn %s.left(x);\n};" % (fn, h.name))
            method(g, t, "run", "%s x" % word, T, False, ["return code.apply(x);"])
            return "new %s().run(%s)" % (t.name, v)
        if way == "inner":
            t.members.append("private %s total = %s;" % (word, value(g, T)))
            t.members.append("class Step implements Runnable {\npublic void run() { zz.P.enter(%d);\ntotal = %s.left(total);\n}\n}" % (g.number(), h.name))
            method(g, t, "drive", "%s x" % word, T, False, ["total = x;", "Runnable step = new Step();", "step.run();", "return total;"])
            return "new %s().drive(%s)" % (t.name, v)
        if way == "switch_function":
            method(g, t, "choose", "int which", None, True, ['return switch (which) {\ncase 0 -> %s::left;\ndefault -> x -> %s.right(x);\n};' % (h.name, h.name)])
            t.members[-1].head = "public static %s choose(int which)" % fn
            return "%s.choose(%s).apply(%s)" % (t.name, value(g, "int"), v)
        if way == "listeners":
            t.members.append("private final List<Consumer<List<%s>>> listeners = new ArrayList<>();" % boxed)
            method(g, t, "add", "Consumer<List<%s>> one" % boxed, None, False, ["listeners.add(one);"])
            method(g, t, "fire", "List<%s> to" % boxed, None, False, ["for (var one : listeners) {\none.accept(to);\n}"])
            x, got = g.name(k), g.name(k)
            k.out.append("%s %s = new %s();\nList<%s> %s = new ArrayList<>();" % (t.name, x, t.name, boxed, got))
            k.out.append("%s.add(to -> to.add(%s.left(%s)));\n%s.add(to -> {\nif (to.size() > 5) {\nreturn;\n}\nto.add(%s.right(%s));\n});\n%s.fire(%s);" % (
                x, h.name, v, x, h.name, v, x, got))
            return "%s.get(%s)" % (got, g.r.choice("01"))
        x, got = g.name(k), g.name(k)
        k.out.append("%s[] %s = {%s};" % (boxed, got, value(g, T)))
        k.out.append("Runnable %s = () -> {\nRunnable inner = () -> {\nif (%s) {\nreturn;\n}\n%s[0] = %s.left(%s);\n};\ninner.run();\n};\n%s.run();" % (
            x, g.mark("false", "boolean"), got, h.name, v, x))
        return "%s[0]" % got
    return called(g, c, T, d, body)


# ---------- code kept as an object and run by somebody else (669) ----------
@wrapper(2.5)
def w_stored(g, c, h, S, body, d):
    k = c.code()
    way = g.r.choice(["lambda", "lambda", "anonymous", "consumer", "reference"])
    t = unit(g)
    E = g.T()
    if way == "anonymous":
        u = Class("", "class", c.cls, "")
        u.local = True
        g.define(u, "run", [], None, False, lambda m: body(m, h), outer=c)
        made, iface = "new Runnable() {\n%s\n}" % u.members[0].text(), "Runnable"
    else:
        if way == "consumer":
            y = g.name(k)
            k.vars.append((y, E, True))
        body(k, h)
        code = "{\nzz.P.step();\n%s\n}" % "\n".join(k.out)
        made, iface = ("%s -> %s" % (y, code), "Consumer<%s>" % g.tn(E, True)) if way == "consumer" else ("() -> " + code, "Runnable")
    called = lambda: ".accept(%s)" % value(g, E) if way == "consumer" else ".run()"      # every call has a mark of its own
    if way == "reference":
        x = g.name(c)
        holder = unit(g)
        c.out.append("Runnable %s = %s;" % (x, made))
        made = "%s::run" % x
    store = g.r.choice(["assigned", "assigned", "direct", "direct", "late_local", "static", "constructor", "setter", "array", "list", "map", "record", "returned", "ternary", "switch", "chain"])
    guard = g.mark("true", "boolean")
    obj = g.name(c)
    none = "%s -> { }" % g.name(c) if way == "consumer" else "() -> { }"
    if store == "direct":                  # an assignment puts the code into the field, without a method that takes it
        static = g.chance(0.4)
        t.members.append("public %s%s step;" % ("static " if static else "", iface))
        if not static:
            c.out.append("%s %s = new %s();" % (t.name, obj, t.name))
        on = t.name if static else obj
        method(g, t, "go", "", None, static, ["if (%s) {\nstep%s;\n}" % (guard, called())])
        c.out.append("%s.step = %s;\n%s.go();" % (on, made, on))
        return
    if store == "late_local":
        c.out.append("%s %s;\n%s = %s;" % (iface, obj, obj, made))
        method(g, t, "go", "%s step" % iface, None, True, ["step%s;" % called()])
        c.out.append("%s.go(%s);" % (t.name, obj))
        return
    if store in ("assigned", "static", "chain"):
        static = store == "static"
        t.members.append("private %s%s step;" % ("static " if static else "", iface))
        t.members.append("private %s%s other;" % ("static " if static else "", iface))
        if not static:
            c.out.append("%s %s = new %s();" % (t.name, obj, t.name))
        on = t.name if static else obj
        method(g, t, "keep", "%s code" % iface, None, static, [g.r.choice(["step = code;", "%s = code;" % (t.name + ".step" if static else "this.step"), "step = other = code;"])])
        method(g, t, "go", "", None, static, ["if (%s) {\nstep%s;\n}" % (guard, called())])
        if store == "chain":
            method(g, t, "later", "", None, static, ["go();"])
        if g.chance(0.5):                  # the assignment stands in the method that has the code, or the code goes to it as an argument
            c.out.append("%s.keep(%s);" % (on, made))
            c.out.append("%s.%s();" % (on, "later" if store == "chain" else "go"))
        else:
            method(g, t, "prepare", "%s from" % iface, None, static, ["keep(from);"])
            c.out.append("%s.prepare(%s);\n%s.%s();" % (on, made, on, "later" if store == "chain" else "go"))
        return
    if store in ("constructor", "setter"):
        t.members.append("private %s step;" % iface)
        if store == "constructor":
            ctor(g, t, "%s step" % iface, ["this.step = step;"])
        else:
            method(g, t, "setStep", "%s step" % iface, t_ret(t), False, ["this.step = step;", "return this;"])
        method(g, t, "go", "", None, False, ["if (%s) {\nstep%s;\n}" % (guard, called())])
        c.out.append("%s %s = %s;" % (t.name, obj, "new %s(%s)" % (t.name, made) if store == "constructor" else "new %s().setStep(%s)" % (t.name, made)))
        c.out.append(obj + ".go();")
        return
    if store == "record":
        R = unit(g, "record")
        R.params = "(%s step)" % iface
        method(g, t, "go", "%s held" % R.name, None, True, ["if (%s) {\nheld.step()%s;\n}" % (guard, called())])
        c.out.append("%s.go(new %s(%s));" % (t.name, R.name, made))
        return
    if store == "array":
        c.out.append("Object[] %s = new Object[1];\n%s[0] = (%s) %s;" % (obj, obj, iface, made))
        got = "((%s) %s[0])" % (iface, obj)
    elif store == "list":
        c.out.append("List<%s> %s = new ArrayList<>();\n%s.add(%s);" % (iface, obj, obj, made))
        got = obj + ".get(0)"
    elif store == "map":
        c.out.append('Map<String, %s> %s = new HashMap<>();\n%s.put("a", %s);' % (iface, obj, obj, made))
        got = obj + '.get("a")'
    elif store == "returned":
        method(g, t, "give", "%s step" % iface, None, True, ["return step;"])
        t.members[-1].head = "public static %s give(%s step)" % (iface, iface)
        c.out.append("%s %s = %s.give(%s);" % (iface, obj, t.name, made))
        got = obj
    elif store == "ternary":
        c.out.append("%s %s = %s ? %s : %s;" % (iface, obj, guard, made, none))
        got = obj
    else:
        c.out.append("%s %s = switch (%s) {\ncase 0 -> %s;\ndefault -> %s;\n};" % (iface, obj, g.mark("0", "int"), made, none))
        got = obj
    method(g, t, "go", "%s step" % iface, None, True, ["step%s;" % called()])
    if g.chance(0.5):
        c.out.append("%s.go(%s);" % (t.name, got))
    else:
        c.out.append("%s%s;" % (got, called()))


def t_ret(t):
    """The type of a method that returns its object."""
    return ("o", t)


# ---------- the code stands where the language or the JDK runs it ----------
@wrapper(2)
def w_hidden(g, c, h, S, body, d):
    if g.full() or S is None or (not scalar(S) and S[0] == "o" and S[1].local):
        return body(c, h)
    t = unit(g)
    way = g.r.choice(["constructor", "static_block", "instance_block", "text", "equals", "compare", "close", "iterator", "lazy_holder"])
    lines = []
    k = Context(t, way == "static_block", [("target", S, True)] if way != "static_block" else [], lines, ["target", "other", "x", "y"], False)
    x = g.name(c)
    if way == "static_block":
        t.members.append("public static %s target;" % g.tn(S))
        body(k, t.name + ".target")
        lines[:0] = ["zz.P.enter(%d);" % g.number()]
        t.members.append("static {\n%s\n}" % "\n".join(lines))
        method(g, t, "touch", "", None, True, [])
        holder = unit(g)
        method(g, holder, "start", "%s from" % g.tn(S), None, True, ["%s.target = from;\n%s.touch();" % (t.name, t.name)])
        # the field must be written without loading the class: the value waits in another one
        t.members[0] = "public static %s target = %s.kept;" % (g.tn(S), holder.name)
        holder.members.insert(0, "public static %s kept;" % g.tn(S))
        holder.members.pop()
        c.out.append("%s.kept = %s;\n%s.touch();" % (holder.name, h, t.name))
        return
    t.members.append("private final %s target;" % g.tn(S))
    body(k, "target")
    text = "\n".join(lines)
    if way == "constructor":
        ctor(g, t, "%s target" % g.tn(S), ["this.target = target;"] + lines)
        c.out.append("%s %s = new %s(%s);" % (t.name, x, t.name, h))
        return
    ctor(g, t, "%s target" % g.tn(S), ["this.target = target;"])
    if way == "instance_block":
        sub = unit(g)
        sub.sup = t.name
        t.members.pop()
        t.members[0] = "protected %s target = %s.kept;" % (g.tn(S), sub.name)
        sub.members.append("public static %s kept;" % g.tn(S))
        t.members.append("{ zz.P.enter(%d);\n%s\n}" % (g.number(), text))
        c.out.append("%s.kept = %s;\nnew %s();" % (sub.name, h, t.name))
        return
    if way == "text":
        method(g, t, "toString", "", "String", False, lines + ['return "t";'], mods="@Override\npublic ")
        c.out.append('Object %s = new %s(%s);\nString %s = "" + %s;' % (x, t.name, h, g.name(c), x))
    elif way == "equals":
        method(g, t, "equals", "Object other", "boolean", False, lines + ["return other == this;"], mods="@Override\npublic ")
        method(g, t, "hashCode", "", "int", False, ["return 1;"], mods="@Override\npublic ")
        c.out.append("List<%s> %s = new ArrayList<>();\n%s.add(new %s(%s));\n%s.contains(%s.get(0));" % (t.name, x, x, t.name, h, x, x))
    elif way == "compare":
        t.impls.append("Comparable<%s>" % t.name)
        method(g, t, "compareTo", "%s other" % t.name, "int", False, lines + ["return 0;"], mods="@Override\npublic ")
        c.out.append("TreeSet<%s> %s = new TreeSet<>();\n%s.add(new %s(%s));" % (t.name, x, x, t.name, h))
    elif way == "close":
        t.impls.append("AutoCloseable")
        method(g, t, "close", "", None, False, lines, mods="@Override\npublic ")
        c.out.append("try (%s %s = new %s(%s)) {\nzz.P.step();\n}" % (t.name, x, t.name, h))
    elif way == "iterator":
        t.impls.append("Iterable<String>")
        method(g, t, "iterator", "", None, False, lines + ["return List.<String>of().iterator();"], mods="@Override\npublic ")
        t.members[-1].head = "@Override\npublic Iterator<String> iterator()"
        c.out.append("for (String %s : new %s(%s)) {\nzz.P.step();\n}" % (x, t.name, h))
    else:
        method(g, t, "show", "", None, False, lines)
        lazy = unit(g)
        lazy.members.append("public static %s kept;" % g.tn(S))
        lazy.members.append("static class Holder {\nstatic final %s ONE = new %s(%s.kept);\n}" % (t.name, t.name, lazy.name))
        method(g, lazy, "get", "", None, True, ["return Holder.ONE;"])
        lazy.members[-1].head = "public static %s get()" % t.name
        c.out.append("%s.kept = %s;\n%s.get().show();" % (lazy.name, h, lazy.name))


# ---------- a method that is called for its result and called again (672) ----------
@wrapper(2)
def w_rounds(g, c, h, S, body, d):
    if g.full() or S is None or (not scalar(S) and S[0] == "o" and S[1].local):
        return body(c, h)
    t, gate = unit(g), unit(g)
    gate.members.append("public final boolean ok;")
    ctor(g, gate, "boolean ok", ["this.ok = ok;"])
    t.members.append("public static int last;")
    method(g, gate, "check", "", None, False, ['if (!ok) {\nthrow new IllegalStateException("shut");\n}'])
    make = g.r.choice(["fresh", "fresh", "stored"])
    shut = unit(g)                  # another class of the gate: the class of the object decides, not a field of it
    shut.sup = gate.name
    ctor(g, shut, "", ["super(true);"])
    method(g, shut, "check", "", None, False, ['throw new IllegalStateException("shut");'], mods="@Override\npublic ")
    method(g, gate, "fresh", "", None, True, ["return %s ? new %s(%s) : new %s();" % (g.mark("true", "boolean"), gate.name, g.mark("true", "boolean"), shut.name)])
    gate.members[-1].head = "public static %s fresh()" % gate.name
    method(g, gate, "spare", "", None, True, ["return new %s(%s);" % (gate.name, g.mark("true", "boolean"))])
    gate.members[-1].head = "public static %s spare()" % gate.name
    depth = g.r.choice([0, 1, 3, 4, 5, 6])
    names = ["open"] + ["level%d" % i for i in range(depth)]
    for i, x in enumerate(names):
        lines = []
        if x == "open":
            lines.append(g.r.choice(['if (!door.ok) {\nthrow new IllegalStateException("shut");\n}', "door.check();", "%s.need(door.ok);" % gate.name]))
        if i < depth:
            lines.append("%s(target);" % names[i + 1])
        else:
            k = Context(t, True, [("target", S, True)], lines, ["target", "door"], False)
            # the line is read by the result of open, which is a shorter way to open than its callers
            lines.append("if (last > %s) {\nreturn%s;\n}" % (g.mark("50", "int"), " 0" if x == "open" else ""))
            body(k, "target")
            lines = k.out
        if x == "open":
            lines.append("return last + 1;")
            method(g, t, x, "%s door, %s target" % (gate.name, g.tn(S)), "int", True, lines)
        else:
            method(g, t, x, "%s target" % g.tn(S), None, True, lines)
    plain = g.chance(0.4)           # the check gets a flag that only the callers know, not an object with a field
    if plain:
        yes = "yes%d" % g.number()
        method(g, gate, yes, "", "boolean", True, ["return %s;" % g.mark("true", "boolean")])
        m = next(x for x in t.members if isinstance(x, gen.Method) and " open(" in x.head)
        m.head = m.head.replace("(%s door, " % gate.name, "(boolean door, ")
        m.lines[0] = 'if (!door) {\nthrow new IllegalStateException("shut");\n}' if g.chance(0.5) else "%s.need(door);" % gate.name
        method(g, gate, "need", "boolean flag", None, True, ['if (!flag) {\nthrow new IllegalStateException("shut");\n}'])
    else:
        method(g, gate, "need", "boolean flag", None, True, ['if (!flag) {\nthrow new IllegalStateException("shut");\n}'])
    method(g, t, "again", "%s target" % g.tn(S), None, True, ["open(%s.%s(), target);" % (gate.name, yes if plain else "fresh")])
    before = g.r.choice(["%s.fresh()", "new %s(true)", "%s.spare()"]) % gate.name
    if plain:
        before = g.r.choice(["true", "%s.%s()" % (gate.name, yes)])
    calls = ["%s.last = %s.open(%s, %s);" % (t.name, t.name, before, h),
             "try {\n%s.again(%s);\n} catch (IllegalStateException refused) {\nzz.P.step();\n}" % (t.name, h)]
    if g.chance(0.2):
        calls.reverse()
    c.out += calls


# ---------- other spellings of declarations ----------
def modifiers(g, body):
    """final parameters, annotations, if without braces."""
    r = g.r
    if not g.chance(0.5):
        return body
    out = []
    for line in body.split("\n"):
        m = re.match(r"((?:@Override\n)?(?:public |protected |private )?(?:static )?)([\w<>\[\], ?.]+ )(\w+)\(([^()]*)\) \{", line)
        if m and "// LOG" not in line and " main(" not in line and "record " not in line and not re.match(r"(if|for|while|switch|catch|synchronized)$", m.group(3)) and m.group(2).strip() not in ("new", "return", "else"):
            params = m.group(4)
            if params and g.chance(0.15):
                params = ", ".join("final " + p if not p.startswith(("final", "@")) else p for p in params.split(", ") if p) if "<" not in params else params
            head = m.group(1)
            line = head + m.group(2) + m.group(3) + "(" + params + ") {" + line[m.end():]
            if g.chance(0.06) and head:
                line = r.choice(["@Deprecated ", "@java.lang.Deprecated ", '@SuppressWarnings(value = {"unchecked", "rawtypes"}) ']) + line
        out.append(line)
    body = "\n".join(out)
    if g.chance(0.3):
        body = re.sub(r"(if \([^\n{}]*\)) \{\n[ \t]*(return [^\n{}]*;|throw [^\n{}]*;)\n[ \t]*\}(?![ \t\n]*else)", r"\1 \2", body)
    return body


gen.SPELLINGS.append(modifiers)
