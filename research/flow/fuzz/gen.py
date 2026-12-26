"""Random Java programs for the check of the graph. A program is defined by its seed and by the switched off constructs.

program(seed, off) returns {path: text} of the probed form. plain(text) gives the form that the graph reads: the same lines without probes.
  zz.P.i(k, E)              mark k: a value that the runner can change (j long, z boolean, s String, c char, d double, o object)
  if (zz.P.on(k)) S         mark k: a statement that the runner can delete
  zz.P.enter(k), init(k, E) the method or the initializer on this line runs            zz.P.step()  one more pass of a loop

Types of values: 'int', 'long', 'boolean', 'String', 'char', 'double', and ('list', T), ('arr', T), ('map', T), ('deque', T), ('opt', T), ('ref', T), ('sb',),
('sup', T), ('fun', A, T), ('o', class), ('box', class, T). Everything that carries a value works for every type, so the constructs combine freely:
make (a new object), mutate (change what it holds) inside wrap (what surrounds the change), use (take a value out).
"""

import random
import re

SCALARS = {"int": 5, "String": 4, "boolean": 2, "long": 1, "char": 0.3, "double": 0.3}
BOX = {"int": "Integer", "long": "Long", "boolean": "Boolean", "char": "Character", "double": "Double", "String": "String"}
PROBE = {"int": "i", "long": "j", "boolean": "z", "String": "s", "char": "c", "double": "d"}
CLASSES = """Order Account Node Task Entry Store Cache Event Plan Rule Step Item Part Unit Batch Worker Ledger Route Ticket Report Zone Agent Badge Cell Depot Engine
Folder Grid Holder Index Job Kernel Lane Meter Notice Owner Parcel Query Region Sensor Token Usage Vault Window Yard Broker Channel Driver Element Filter""".split()
LOCALS = "a b x y n value total item name count state data next left size key result tmp cur info".split()
FIELDS = "value count name state next data total items level flag size id".split()
METHODS = "get compute next value load read make find apply run accept add put set update build resolve process handle size state of step merge push convert".split()
WORDS = ["a", "bc", "x1", "key", "on", "off", "main", "value", "zed", "north", "42", "7", "low"]
JDK = {"java.util": """List ArrayList Map HashMap TreeMap LinkedHashMap Deque ArrayDeque Optional Arrays Collections Iterator Set HashSet TreeSet LinkedHashSet Comparator
LinkedList EnumMap Objects  PriorityQueue ListIterator Collection NoSuchElementException StringJoiner""".split(),
       "java.util.function": """Function Supplier Consumer BiFunction Predicate UnaryOperator BinaryOperator IntUnaryOperator IntBinaryOperator IntSupplier BiConsumer
ToIntFunction IntFunction BooleanSupplier IntPredicate ObjIntConsumer""".split(),
       "java.util.stream": ["Stream", "IntStream", "Collectors"], "java.util.concurrent": ["CompletableFuture", "Callable"],
       "java.util.concurrent.atomic": ["AtomicInteger", "AtomicReference"],
       "java.io": """Serializable Externalizable ObjectInput ObjectOutput ObjectInputStream ObjectOutputStream ByteArrayInputStream ByteArrayOutputStream IOException""".split()}
WHERE = {n: p for p, ns in JDK.items() for n in ns}
PRODUCTIONS, WRAPPERS, SPELLINGS = [], [], []


def production(weight=1.0, types=None, expr=False, tag=""):
    """types: what it can return (None: everything). expr: needs no statements around it. tag: known cause that it runs into."""
    def add(f):
        PRODUCTIONS.append((f.__name__, f, weight, types, expr, tag))
        return f
    return add


def wrapper(weight=1.0, local=False, tag=""):
    """local: the change stays in the body of the same method, so it can assign a local variable."""
    def add(f):
        WRAPPERS.append((f.__name__, f, weight, local, tag))
        return f
    return add


def scalar(T):
    return isinstance(T, str)


class Class:
    def __init__(self, name, kind="class", outer=None, package=""):
        self.name, self.kind, self.outer, self.package = name, kind, outer, package
        self.members, self.heads, self.sup, self.impls, self.permits = [], "", None, [], []
        self.private = set()        # fields that a subclass does not see
        self.fields = []            # (name, T, getter or None, setter or None, writable from outside)
        self.ctor, self.ops, self.impl, self.up = [], [], [], None
        self.abstract, self.done, self.local, self.names, self.params, self.constants = False, False, False, set(), "", []
        self.lam = False            # an interface with one abstract method

    @property
    def path(self):
        return self.name if self.outer is None or self.local else self.outer.path + "." + self.name

    @property
    def top(self):
        return self if self.outer is None else self.outer.top

    def line(self):
        t, out = self, []
        while t is not None:
            out.append(t)
            t = t.up
        return out

    def text(self):
        word = "sealed " if self.permits else ""
        mods = "" if self.local else "public " + ("static " if self.outer is not None and self.kind == "class" else "")
        head = mods + ("abstract " if self.abstract and self.kind == "class" else "") + word + self.kind + " " + self.name + self.params + self.heads
        if self.sup:
            head += (" extends " if self.kind == "class" else " implements ") + self.sup
        if self.impls:
            head += (" extends " if self.kind == "interface" else ", " if self.sup and self.kind != "class" else " implements ") + ", ".join(self.impls)
        body = [m if isinstance(m, str) else m.text() for m in self.members]
        if self.kind == "enum":
            body.insert(0, ",\n".join(self.constants) + ";")
        return head + " {\n" + "\n".join(body) + "\n}"


class Method:
    def __init__(self, head, number):
        self.head, self.number, self.lines, self.first = head, number, [], None

    def text(self):
        enter = "zz.P.enter(%d);" % self.number
        if self.first is not None:
            return self.head + " {\n" + self.first + "\n" + enter + "\n" + "\n".join(self.lines) + "\n}"
        return self.head + " { " + enter + "\n" + "\n".join(self.lines) + "\n}"


class Context:
    """Place where code is written: the class, the visible variables, the lines written so far (None: only an expression fits)."""

    def __init__(self, cls, static, variables, out, taken, this=True, loops=0, shared=False):
        self.cls, self.static, self.vars, self.out, self.this, self.loops = cls, static, list(variables), out, this, loops
        self.shared = shared
        self.taken = taken if shared else set(taken)           # a lambda stands inside an expression: its names cannot be used again around it

    def block(self):
        return Context(self.cls, self.static, self.vars, self.out, self.taken, self.this, self.loops, self.shared)

    def code(self, statements=True):
        """The body of a lambda: only variables that never change are visible."""
        return Context(self.cls, self.static, [v for v in self.vars if v[2]], [] if statements else None, self.taken, self.this, 0, True)


class Gen:
    def __init__(self, seed, off=()):
        self.r = r = random.Random(seed)
        self.off = set(off)
        self.k = 0
        self.classes, self.statics, self.count = [], [], 0
        self.names = CLASSES[:]
        r.shuffle(self.names)
        self.packages = r.choice([["app"], ["app"], ["app", "app.model"], ["app", "app.core", "lib"]])
        self.limit = r.randint(15, 60)
        self.most = r.randint(5, 15)
        self.style = {n: r.random() < 0.3 for n in JDK}                    # import a.b.* or every class
        self.share = r.choice([0.15, 0.3, 0.6])                            # how often an existing class or method is used again
        swarm = r.choice([0.35, 0.6, 1.0])                                 # part of the constructs that this program uses
        self.productions = [p for p in PRODUCTIONS if p[5] not in self.off and p[0] not in self.off and (r.random() < swarm or p[0] in ("arith", "call_static"))]
        self.productions = [p[:2] + (p[2] * r.choice([0.3, 1, 1, 3]),) + p[3:] for p in self.productions]
        for x in self.off:                                                 # "+name": the program uses this construct often
            if x[0] == "+":
                self.productions = [q for q in self.productions if q[0] != x[1:]] + [q[:2] + (q[2] * 12,) + q[3:] for q in PRODUCTIONS if q[0] == x[1:]]
        self.wrappers = [w for w in WRAPPERS if w[4] not in self.off and w[0] not in self.off and (r.random() < swarm or w[0] in ("w_plain", "w_if"))]
        self.wrappers = [w[:2] + (w[2] * r.choice([0.3, 1, 1, 3]),) + w[3:] for w in self.wrappers]
        for x in self.off:
            if x[0] == "+":
                self.wrappers = [q for q in self.wrappers if q[0] != x[1:]] + [q[:2] + (q[2] * 12,) + q[3:] for q in WRAPPERS if q[0] == x[1:]]
        self.nested = r.choice([0, 0, 0.2])
        self.used, self.extra, self.places = set(), [], {}

    # ---------- small helpers ----------
    def chance(self, p):
        return self.r.random() < p

    def pick(self, weighted):
        return self.r.choices([x for _, x in weighted], [w for w, _ in weighted])[0]

    def number(self):
        self.k += 1
        return self.k

    def full(self):
        return self.count >= self.limit

    def mark(self, e, T):
        return "zz.P.%s(%d, %s)" % (PROBE.get(T, "o") if scalar(T) else "o", self.number(), e)

    def atom(self, e):
        """The expression as an operand."""
        return e if re.fullmatch(r"[\w.]+|\"\w*\"|[\w.]+\((?:[^()\n]|\([^()\n]*\))*\)", e) and not e.startswith("new ") else "(" + e + ")"

    def T(self):
        return self.r.choices(list(SCALARS), list(SCALARS.values()))[0]

    def tn(self, T, boxed=False):
        if scalar(T):
            return BOX[T] if boxed else T
        k = T[0]
        if k == "arr":
            return self.tn(T[1]) + "[]"
        if k == "o":
            return T[1].path
        if k == "box":
            return T[1].path + "<" + self.tn(T[2], True) + ">"
        if k == "sb":
            return "StringBuilder"
        if k == "map":
            return "Map<String, " + self.tn(T[1], True) + ">"
        if k == "fun":
            return "Function<" + self.tn(T[1], True) + ", " + self.tn(T[2], True) + ">"
        return {"list": "List", "deque": "Deque", "opt": "Optional", "ref": "AtomicReference", "sup": "Supplier", "set": "Set"}[k] + "<" + self.tn(T[1], True) + ">"

    def name(self, c, pool=LOCALS, avoid=""):
        seen = c.taken | set(re.findall(r"\w+", avoid))
        x = self.r.choice(pool)
        while x in seen:
            x = self.r.choice(pool) + str(self.r.randint(2, 99))
        c.taken.add(x)
        return x

    def local(self, c, T, e, final=True, word=None):
        x = self.name(c, avoid=e)
        c.out.append("%s %s = %s;" % (word or self.tn(T), x, e))
        c.vars.append((x, T, final))
        return x

    def stmt(self, c, s, p=0.35):
        """An expression statement, sometimes one that can be deleted."""
        c.out.append(("if (zz.P.on(%d)) " % self.number() if self.chance(p) else "") + s + ";")

    # ---------- classes and methods ----------
    def new_class(self, c=None, kind="class", outer=None, base=None):
        if self.names:
            name = self.names.pop()
        else:
            name = self.r.choice(CLASSES) + str(len(self.classes))
        hosts = [x for x in self.classes if x.outer is None and x.kind in ("class", "interface")]
        if outer is None and hosts and (self.chance(self.nested + 0.25) or len([x for x in self.classes if x.outer is None]) >= self.most):
            outer = self.r.choice(hosts)
        t = Class(name, kind, outer, outer.top.package if outer else self.r.choice(self.packages))
        if outer is not None:
            outer.top.names.add(name)
            outer.members.append(t)
        self.classes.append(t)
        return t

    def host(self, c):
        """Class for a new static method."""
        named = [x for x in self.classes if not x.local and x.kind in ("class", "enum", "interface", "record") and not x.params]
        if c.cls in named and self.chance(0.45):
            return c.cls
        if named and self.chance(0.55) or len(self.classes) >= self.most:
            return self.r.choice(named)
        return self.new_class(c)

    def mname(self, t, pool=METHODS):
        """A name of a method that no class of the hierarchy uses."""
        seen = set().union(*[x.names for x in t.line()], *[x.names for x in t.impl])
        x = self.r.choice(pool)
        while x in seen or t.kind == "enum" and x in ("name", "values") or x in ("notify", "wait"):
            x = self.r.choice(pool) + str(self.r.randint(2, 99))
        t.names.add(x)
        return x

    def define(self, t, name, params, ret, static, body, mods="public ", throws="", outer=None):
        """A method of the class t. params: [(name, T)]; body(context) writes statements and returns the result or None."""
        self.count += 1
        word = mods + ("static " if static else "") + (self.tn(ret) if ret is not None else "void") + " "
        m = Method(word + name + "(" + ", ".join(self.tn(T) + " " + x for x, T in params) + ")" + throws, self.number())
        t.members.append(m)
        self.fill(m, t, static, params, ret, body, outer)
        return m

    def fill(self, m, t, static, params, ret, body, outer=None):
        scope = [(x, T, True) for x, T in params]
        if outer is not None:
            scope = [v for v in outer.vars if v[2] and v[0] not in [x for x, _ in params] and v[0] != "this"] + scope
        if not static and not t.params:
            scope.append(("this", ("o", t), True))
        c = Context(t, static, scope, m.lines, [x for x, _ in params] + ([v[0] for v in outer.vars] if outer else []))
        e = body(c)
        if ret is not None:
            self.finish(c, e if e is not None else self.leaf(c, ret), ret)
        if ret is None and not re.search(r"zz\.P\.(?!enter|step|init)", "\n".join(m.lines)):
            for i, s in enumerate(m.lines):
                if re.fullmatch(r"[\w.\[\]]+( = .*|\(.*\));", s):
                    m.lines[i] = "if (zz.P.on(%d)) %s" % (self.number(), s)

    def finish(self, c, e, T):
        """Give the result back in one of several ways."""
        if scalar(T) and (self.chance(0.6) or "zz.P." not in "\n".join(c.out)):
            e = self.mark(e, T)
        elif self.chance(0.1):
            e = self.mark(e, T)
        how = self.r.random()
        if how < 0.62:
            c.out.append("return %s;" % e)
        elif how < 0.8:
            c.out.append("return %s;" % self.local(c, T, e))
        elif how < 0.93:
            c.out.append("if (%s) {" % self.leaf(c, "boolean"))
            c.out.append("return %s;\n}" % e)
            c.out.append("return %s;" % self.leaf(c, T))
        else:
            c.out += ["%s {" % self.r.choice(["try", "synchronized (%s.class)" % c.cls.path if not c.cls.local and c.cls.name else "try"]), "return %s;" % e]
            c.out.append("} finally {\nzz.P.step();\n}" if c.out[-2] == "try {" else "}")

    def params_for(self, c, d, most=3):
        """Parameters of a new method with the arguments of its call."""
        names, args = [], []
        for _ in range(self.r.choice([0, 1, 1, 2, 2, 3][:most * 2])):
            seen = [v for v in c.vars if not scalar(v[1]) and v[0] != "this" and (v[1][0] != "o" or not v[1][1].local)]
            if seen and self.chance(0.35):
                v = self.r.choice(seen)
                T, e = v[1], v[0]
            else:
                T = self.T() if self.chance(0.8) else self.container(self.T())
                e = self.gen(c, T, d)
            x = self.r.choice(LOCALS)
            while x in [n for n, _ in names]:
                x = self.r.choice(LOCALS) + str(self.r.randint(2, 99))
            names.append((x, T))
            args.append(e)
        return names, args

    def static_call(self, c, T, d, body=None):
        """A new static method that returns T, and its call."""
        t = self.host(c)
        params, args = self.params_for(c, d)
        x = self.mname(t)
        self.define(t, x, params, T, True, body or (lambda k: self.gen(k, T, d)))
        self.statics.append((t, x, [p for _, p in params], T))
        near = t is c.cls and self.chance(0.7)
        return "%s%s(%s)" % ("" if near else t.path + ".", x, ", ".join(args))

    # ---------- values: leaf, make, use ----------
    def literal(self, T):
        r = self.r
        if T == "int":
            return str(r.choice([0, 1, 2, 3, 4, 5, 7, 9, 12, 20]))
        if T == "long":
            return str(r.randint(0, 30)) + "L"
        if T == "boolean":
            return r.choice(["true", "false"])
        if T == "char":
            return "'%s'" % r.choice("abkz")
        if T == "double":
            return r.choice(["0.5", "2.0", "7.25"])
        if r.random() < 0.03:
            return r.choice(['"a\\\\b"', '"x\\\"y"', '"\\u0041"', '"a\\tb"'])
        return '"%s"' % r.choice(WORDS)

    def leaf(self, c, T):
        found = self.paths(c, T)
        if found and self.chance(0.75):
            a, b = self.r.choice(found), self.r.choice(found)
            return self.combine(T, a, b) if a != b and T in ("int", "String") and self.chance(0.4) else a
        if T == "boolean" and self.chance(0.8):
            found = self.paths(c, "int")
            if found:
                return "%s %s %s" % (self.r.choice(found), self.r.choice(["<", ">", "!=", "<="]), self.mark(self.literal("int"), "int"))
        if scalar(T):
            return self.mark(self.literal(T), T) if self.chance(0.85) else self.literal(T)
        return self.make(c, T, 0)

    def paths(self, c, T):
        """Expressions of type T that take a value out of the visible variables."""
        out = []
        for x, S, _ in c.vars:
            if not (x == "this" and (c.static or not c.this)):
                out += self.take(x, S, T, 2, c)
        if len(out) > 12:
            out = self.r.sample(out, 12)
        return out

    def take(self, e, S, T, depth, c):
        if S == T:
            return [e] if e != "this" or T[1].done else []
        if depth == 0 or scalar(S):
            return []
        k, near = S[0], []
        if k == "arr":
            near = [(e + "[%d]" % self.r.randint(0, 1), S[1]), (e + ".length", "int")]
        elif k == "list":
            near = [(e + ".get(%d)" % self.r.randint(0, 1), S[1]), (e + ".size()", "int")]
        elif k == "map":
            near = [(e + '.get("%s")' % self.r.choice("ab"), S[1]), (e + ".size()", "int")]
        elif k == "deque":
            near = [(e + ".peekFirst()", S[1]), (e + ".getLast()", S[1]), (e + ".size()", "int")]
        elif k in ("opt", "ref", "sup"):
            near = [(e + ".get()", S[1])]
        elif k == "sb":
            near = [(e + ".toString()", "String"), (e + ".length()", "int")]
        elif k == "box":
            near = [(e + self.r.choice([".get()", ".value"]), S[2])]
        elif k == "o":
            for t, (x, F, get, put, free) in [(t, f) for t in S[1].line() for f in t.fields]:
                mine = c.cls is t or x not in t.private and t in c.cls.line()
                if get and (e != "this" or self.chance(0.5)):
                    near.append((("" if e == "this" and self.chance(0.6) and get not in ("",) else e + ".") + get + "()", F))
                elif free or e == "this" and mine:
                    near.append((x if e == "this" and x not in c.taken and self.chance(0.6) else e + "." + x, F))
            for op, params, R, done in [o for t in S[1].line() for o in t.ops]:
                if done and (e != "this" or S[1].done) and R is not None and (R == T or not scalar(R)) and all(map(scalar, params)):
                    near.append((e + "." + op + "(" + ", ".join(self.mark(self.literal(p), p) for p in params) + ")", R))
        out = []
        for x, R in near:
            if x != e:
                out += self.take(x, R, T, depth - 1, c)
        return out

    def convert(self, c, e, S, T):
        """A value of type T that depends on e of type S."""
        r = self.r
        if S == T:
            return e
        a = self.atom(e)
        if T == "String":
            if scalar(S) or S[0] in ("o", "sb", "list", "opt") and self.shows(S):
                return r.choice(['%s + ""' % a, "String.valueOf(%s)" % e, '"<" + %s' % a] if S != "String" else [e])
        if S == "String":
            if T == "int":
                return a + ".length()"
            if T == "boolean":
                return a + r.choice([".isEmpty()", '.contains("a")', '.startsWith("x")', '.equals(%s)' % self.mark(self.literal("String"), "String")])
            if T == "char":
                return '(%s + "k").charAt(0)' % a
        if S == "boolean" and T in ("int", "long", "double"):
            return "(%s ? %s : %s)" % (a, self.mark(self.literal(T), T), self.literal(T))
        if S in ("int", "long", "char", "double"):
            if T in ("int", "char"):
                return "(%s) %s" % (T, a)
            if T == "long" and S != "double" or T == "double":
                return "%s + %s" % (a, "0L" if T == "long" else "0.0")
            if T == "long":
                return "(long) " + a
            if T == "boolean":
                return "%s %s %s" % (a, r.choice(["<", ">", "==", ">="]), self.mark(self.literal("int"), "int"))
        if not scalar(S):
            found = self.take(e, S, T, 2, c) if re.fullmatch(r"[\w.]+", e) else []
            if found:
                return r.choice(found)
        return None

    def shows(self, S):
        """Does the text of the object not depend on its address?"""
        if scalar(S) or S[0] == "sb":
            return True
        if S[0] == "o":
            return S[1].kind == "enum" or S[1].kind == "record" and all(self.shows(p) for p in S[1].ctor) or any("toString" in t.names for t in S[1].line())
        return S[0] in ("list", "opt") and self.shows(S[1])

    def combine(self, T, a, b):
        r = self.r
        if T in ("int", "long"):
            return r.choice(["%s + %s", "%s ^ %s", "%s * 3 + %s", "Math.max(%s, %s)", "%s - %s"]) % (a if a.isidentifier() else self.atom(a), self.atom(b))
        if T == "double":
            return "%s + %s" % (a, self.atom(b))
        if T == "String":
            return "%s + %s" % (a, self.atom(b))
        if T == "boolean":
            return r.choice(["%s ^ %s", "%s && %s", "%s || %s", "%s == %s"]) % (self.atom(a), self.atom(b))
        return b

    def container(self, T, deep=0):
        """A type whose objects hold a value of type T."""
        options = [(2, ("arr", T)), (3, ("list", T)), (2, ("map", T)), (1, ("deque", T)), (0.7, ("opt", T)), (1, ("sup", T)), (1, ("fun", self.T(), T)), (0.7, ("ref", T)),
                   (1.2, ("box", self.box(), T))]
        if T == "String":
            options.append((2, ("sb",)))
        has = [t for t in self.classes if t.done and not t.local and not t.params and self.gives(t, T)]
        if has:
            options.append((5, ("o", self.r.choice(has))))
        if scalar(T) or T[0] != "o":
            options.append((5, "new"))
        S = self.pick(options)
        if S == "new":
            S = ("o", self.data_class(T)) if self.chance(0.6) else ("o", self.family(T))
        return self.container(S, deep + 1) if deep < 1 and self.chance(0.15) else S

    def gives(self, t, T):
        return any(f[1] == T and (f[2] or f[4]) for u in t.line() for f in u.fields) or any(o[2] == T and o[3] and all(map(scalar, o[1])) for u in t.line() for o in u.ops)

    generic = None

    def box(self):
        """class Box<X>: one for the program."""
        if self.generic is None:
            t = self.generic = self.new_class()
            t.params, t.names = "<X>", {"get", "set", "value", "map"}
            self.count += 4
            n = [self.number() for _ in range(9)]
            t.members += ["public X value;" if self.chance(0.7) else "public X value;\nprivate int changes;",
                          "public %s(X value) { zz.P.enter(%d);\nif (zz.P.on(%d)) this.value = value;\n}" % (t.name, n[0], n[1]),
                          "public X get() { zz.P.enter(%d);\nreturn zz.P.o(%d, value);\n}" % (n[2], n[3]),
                          "public void set(X value) { zz.P.enter(%d);\nif (zz.P.on(%d)) this.value = value;\n}" % (n[4], n[5]),
                          "public <Y> %s<Y> map(Function<X, Y> f) { zz.P.enter(%d);\nreturn new %s<>(zz.P.o(%d, f.apply(value)));\n}" % (t.name, n[6], t.name, n[7])]
            t.done = True
        return self.generic

    def generic_array(self, T):
        """Java cannot create an array of these."""
        return not scalar(T) and (T[0] not in ("arr", "o", "sb") or T[0] == "arr" and self.generic_array(T[1]))

    def make(self, c, T, d):
        """A new object of a container type."""
        k, r = T[0], self.r
        words = lambda: "<" + ("String, " if k == "map" else "") + self.tn(T[-1], True) + ">" if not scalar(T[-1]) or self.chance(0.2) else "<>"
        value = lambda S: self.gen(c, S, d - 1) if d > 0 else self.leaf(c, S)
        if k == "arr":
            if c.out is not None and self.chance(0.25) and not self.generic_array(T[1]):
                x = self.name(c)
                c.out.append("%s %s = new %s[%s]%s;" % (self.tn(T), x, self.tn(T[1]).split("[")[0], r.choice(["2", "3"]), "[]" * self.tn(T[1]).count("[]")))
                i = self.name(c)
                c.out.append("for (int %s = 0; %s < %s.length; %s++) {\nzz.P.step();" % (i, i, x, i))
                k = c.block()
                k.vars.append((i, "int", False))
                c.out += ["%s[%s] = %s;" % (x, i, self.gen(k, T[1], d - 1) if d > 0 else self.leaf(k, T[1])), "}"]
                c.vars.append((x, T, True))
                return x
            if self.generic_array(T[1]):
                self.used.add("generic array")
                return "%s.asArray(%s, %s)" % (self.arrays(), value(T[1]), value(T[1]))
            return "new %s {%s, %s}" % (self.tn(T), value(T[1]), value(T[1]))
        if k == "list":
            if c.out is not None and self.chance(0.4):
                x = self.name(c)
                c.out.append("%s %s = new %s<>();" % (self.tn(T), x, r.choice(["ArrayList", "ArrayList", "LinkedList"])))
                for _ in range(2):
                    self.stmt(c, "%s.add(%s)" % (x, value(T[1])))
                c.vars.append((x, T, True))
                return x
            return r.choice(["new ArrayList<>(List.of(%s, %s))", "new ArrayList<>(Arrays.asList(%s, %s))", "Stream.of(%s, %s).collect(Collectors.toList())"][:3 if scalar(T[1]) else 2]).replace(
                "<>", words()) % (value(T[1]), value(T[1]))
        if k == "map":
            if c.out is not None and self.chance(0.4):
                x = self.name(c)
                c.out.append("%s %s = new %s<>();" % (self.tn(T), x, r.choice(["HashMap", "TreeMap", "LinkedHashMap"])))
                for y in "ab":
                    self.stmt(c, '%s.put("%s", %s)' % (x, y, value(T[1])))
                c.vars.append((x, T, True))
                return x
            return 'new HashMap%s(Map.of("a", %s, "b", %s))' % (words(), value(T[1]), value(T[1]))
        if k == "deque":
            return "new ArrayDeque%s(List.of(%s, %s))" % (words(), value(T[1]), value(T[1]))
        if k == "opt":
            return "Optional.of(%s)" % value(T[1])
        if k == "ref":
            return "new AtomicReference%s(%s)" % (words(), value(T[1]))
        if k == "sb":
            return "new StringBuilder(%s)" % value("String")
        if k == "box":
            return "new %s%s(%s)" % (T[1].path, words(), value(T[2]))
        if k in ("sup", "fun"):
            return self.lambda_of(c, [T[1]] if k == "fun" else [], T[-1], d)
        return self.object(c, T[1], d)

    def arrays(self):
        """static <X> X[] asArray(X... xs)"""
        if not hasattr(self, "array_class"):
            t = self.array_class = self.new_class()
            self.count += 1
            t.done = True
            t.names.add("asArray")
            t.members.append("@SafeVarargs\npublic static <X> X[] asArray(X... items) { zz.P.enter(%d);\nreturn zz.P.o(%d, items);\n}" % (self.number(), self.number()))
        return self.array_class.path

    def copier(self):
        """static Object copy(Object from): writes the object to a stream and reads it back."""
        if not hasattr(self, "copy_class"):
            t = self.copy_class = self.new_class()
            self.count += 1
            t.done = True
            t.names.add("copy")
            t.members.append("public static Object copy(Object from) { zz.P.enter(%d);\ntry {\nByteArrayOutputStream bytes = new ByteArrayOutputStream();\n"
                             "ObjectOutputStream out = new ObjectOutputStream(bytes);\nout.writeObject(from);\nout.close();\n"
                             "return new ObjectInputStream(new ByteArrayInputStream(bytes.toByteArray())).readObject();\n"
                             "} catch (IOException | ClassNotFoundException e) {\nthrow new IllegalStateException(e);\n}\n}" % self.number())
        return self.copy_class.path

    def lambda_of(self, c, params, R, d):
        """x -> value"""
        k = c.code(self.chance(0.5) and d > 0)
        names = [self.name(k) for _ in params]
        k.vars += [(x, T, True) for x, T in zip(names, params)]
        e = self.gen(k, R, d - 1) if d > 0 else self.leaf(k, R)
        head = "()" if not names else names[0] if len(names) == 1 and self.chance(0.6) else "(" + ", ".join(names) + ")"
        if k.out:
            return "%s -> {\nzz.P.step();\n%s\nreturn %s;\n}" % (head, "\n".join(k.out), e)
        return "%s -> %s" % (head, e)

    def object(self, c, t, d):
        """An object of the class or of one of its subclasses."""
        if t.kind == "enum":
            return "%s.%s" % (t.path, self.r.choice(t.constants_names))
        value = lambda S: self.gen(c, S, d - 1) if d > 0 else self.leaf(c, S)
        if t.impl or t.abstract or t.kind == "interface":
            made = [x for x in t.impl if x.done and not x.local]
            if t.lam and self.chance(0.4 if made else 1) and c.this is not None:
                op = t.ops[0]
                return self.lambda_of(c, op[1], op[2], d)
            if not made or d > 0 and self.chance(0.25) and not self.full():
                if self.chance(0.4) and d > 0 and "anonymous" not in self.off:
                    return self.anonymous(c, t, d)
                made = [self.implement(t, d)]
            if made:
                t = self.r.choice(made)
        if t.kind == "enum":
            return "%s.%s" % (t.path, self.r.choice(t.constants_names))
        return "new %s(%s)" % (t.path, ", ".join(map(value, t.ctor)))

    # ---------- kinds of classes ----------
    def data_class(self, T):
        """A class or a record with fields, one of them of type T."""
        types = [T] + [self.T() for _ in range(self.r.randint(0, 2))]
        self.r.shuffle(types)
        if self.chance(0.25):
            return self.record(types)
        if len(self.classes) >= self.most + 6 or self.full():
            have = [t for t in self.classes if t.done and not t.local and not t.params and self.gives(t, T)]
            if have:
                return self.r.choice(have)
        up = None
        if len(types) > 1 and self.chance(0.35):
            up = self.plain_class(types[:1], None)
            types = types[1:]
        return self.plain_class(types, up)

    def plain_class(self, types, up):
        r = self.r
        t = self.new_class()
        t.up = up
        if up is not None:
            t.sup = up.path
            up.impl.append(t)
        names = set(f[0] for u in t.line() for f in u.fields)
        for F in types:
            x = r.choice(FIELDS)
            while x in names:
                x = r.choice(FIELDS) + str(r.randint(2, 9))
            names.add(x)
            free = self.chance(0.4)
            get = put = None
            if not free or self.chance(0.4):
                get = self.mname(t, ["get" + x[0].upper() + x[1:], x])
            if self.chance(0.6):
                put = self.mname(t, ["set" + x[0].upper() + x[1:], "with" + x[0].upper() + x[1:], x + "To"])
            t.fields.append((x, F, get, put, free))
        ways = [r.choice(["ctor", "ctor", "ctor", "init", "block"]) for _ in types]
        k = Context(t, True, [], None, [], False)
        for (x, F, get, put, free), way in zip(t.fields, ways):
            word = ("public " if free else r.choice(["private ", "private ", "protected "])) + self.tn(F) + " " + x
            if word.startswith("private"):
                t.private.add(x)
            if way == "init":
                word += " = zz.P.init(%d, %s)" % (self.number(), self.gen(k, F, 1 if self.chance(0.3) else 0))
            t.members.append(word + ";")
            if way == "block":
                n = self.number()
                t.members.append("{ zz.P.enter(%d);\n%s = %s;\n}" % (n, x, self.gen(k, F, 0)))
        passed = [f for f, way in zip(t.fields, ways) if way == "ctor"]
        t.ctor = (up.ctor if up else []) + [f[1] for f in passed]
        if t.ctor or self.chance(0.3):
            self.count += 1
            seen, params = set(), []
            for F, x in [(F, None) for F in (up.ctor if up else [])] + [(f[1], f[0]) for f in passed]:
                x = x or r.choice(LOCALS)
                while x in seen:
                    x = r.choice(LOCALS) + str(r.randint(2, 99))
                seen.add(x)
                params.append((x, F))
            m = Method("public %s(%s)" % (t.name, ", ".join(self.tn(F) + " " + x for x, F in params)), self.number())
            t.members.append(m)
            if up and (up.ctor or self.chance(0.2)):
                m.first = "super(%s);" % ", ".join(self.mark(x, F) if scalar(F) and self.chance(0.3) else x for x, F in params[:len(up.ctor)])
            for (x, F, *_), (y, _) in zip(passed, params[len(up.ctor) if up else 0:]):
                e = self.mark(y, F) if scalar(F) and self.chance(0.6) else y
                self.stmt_line(m.lines, "this.%s = %s" % (x, e) if x in seen or self.chance(0.5) else "%s = %s" % (x, e))
            if len(t.ctor) > 1 and self.chance(0.25) and not up and scalar(t.ctor[-1]):
                self.count += 1
                short = Method("public %s(%s)" % (t.name, ", ".join(self.tn(F) + " " + x for x, F in params[:-1])), self.number())
                short.first = "this(%s);" % ", ".join([x for x, _ in params[:-1]] + [self.mark(self.literal(t.ctor[-1]), t.ctor[-1])])
                t.members.append(short)
                t.ctor = t.ctor[:-1]
        for x, F, get, put, free in t.fields:
            if get:
                self.define(t, get, [], F, False, lambda c: ("this." if self.chance(0.2) else "") + x)
            if put:
                chain = self.chance(0.3)
                T = ("o", t) if chain else None

                def body(c):
                    self.stmt_line(c.out, "this.%s = value" % x if x == "value" or self.chance(0.5) else "%s = value" % x)
                    return "this" if chain else None
                self.define(t, put, [("value", F)], T, False, body)
        if self.chance(0.3) and all(map(lambda f: self.shows(f[1]), t.fields)):
            t.names.add("toString")
            self.define(t, "toString", [], "String", False, lambda c: self.show(t), mods="@Override\npublic ")
        t.done = True
        if self.chance(0.3):
            self.instance_method(t, 1)
        return t

    def show(self, t):
        return ' + "," + '.join(['"%s"' % t.name.lower()] + [f[0] for f in t.fields])

    def stmt_line(self, out, s):
        out.append(("if (zz.P.on(%d)) " % self.number() if self.chance(0.6) else "") + s + ";")

    def record(self, types):
        t = self.new_class(kind="record")
        names = []
        for F in types:
            x = self.r.choice(FIELDS)
            while x in names:
                x = self.r.choice(FIELDS) + str(self.r.randint(2, 9))
            names.append(x)
        t.fields = [(x, F, x, None, False) for x, F in zip(names, types)]
        t.ctor = list(types)
        t.names |= set(names)
        t.params = "(" + ", ".join(self.tn(F) + " " + x for x, F in zip(names, types)) + ")"
        t.heads, t.params = t.params, ""
        if self.chance(0.35) and "B4" not in self.off:
            n = self.number()
            x, F = self.r.choice(list(zip(names, types)))
            if scalar(F):
                self.count += 1
                t.members.append("public %s { zz.P.enter(%d);\n%s = %s;\n}" % (t.name, n, x, self.mark(self.combine(F, x, self.literal(F)), F)))
        if self.chance(0.3) and "B5" not in self.off:
            x, F = self.r.choice(list(zip(names, types)))
            self.define(t, x, [], F, False, lambda c: x)
        t.done = True
        if self.chance(0.3):
            self.instance_method(t, 1)
        return t

    def family(self, T):
        """A supertype with a method that returns T, for several implementations."""
        have = [t for t in self.classes if t.done and (t.abstract or t.kind == "interface") and any(o[2] == T for o in t.ops) and t.ops]
        if have and (self.chance(self.share) or self.full()):
            return self.r.choice(have)
        r = self.r
        t = self.new_class(kind=r.choice(["interface", "interface", "class"]))
        t.abstract = True
        params = [self.T() for _ in range(r.choice([0, 0, 1, 1, 2]))]
        x = self.mname(t)
        names = ["p%d" % i if self.chance(0.3) else "abxy"[i] for i in range(len(params))]
        op = [x, params, T, True]
        t.ops.append(op)
        head = "%s %s(%s);" % (self.tn(T), x, ", ".join(self.tn(p) + " " + n for p, n in zip(params, names)))
        t.members.append(("public abstract " if t.kind == "class" else "") + head)
        t.lam = t.kind == "interface"
        t.done = True
        if t.kind == "class" and self.chance(0.5):
            F = self.T()
            f = r.choice(FIELDS)
            t.fields.append((f, F, None, None, True))
            t.members.append("public %s %s = zz.P.init(%d, %s);" % (self.tn(F), f, self.number(), self.mark(self.literal(F), F)))
        if self.chance(0.35):                              # a method of the supertype that calls the abstract one
            y, R = self.mname(t), self.T()
            wrapped = lambda c: self.convert(c, "%s(%s)" % (x, ", ".join(self.mark(self.literal(p), p) for p in params)), T, R) or self.leaf(c, R)
            self.define(t, y, [], R, False, wrapped, mods="public default " if t.kind == "interface" else "public ")
            t.ops.append([y, [], R, True])
        return t

    def implement(self, t, d):
        """A new class of the family."""
        r, kind = self.r, r_kind(self.r, t)
        u = self.new_class(kind=kind)
        u.up = t
        if t.kind == "interface":
            u.impls.append(t.path)
        else:
            u.sup = t.path
        t.impl.append(u)
        if kind == "enum":
            u.constants_names = r.sample(["RED", "LOW", "FIRST", "MAIN"], 2)
            F = self.T()
            u.fields.append(("own", F, None, None, True))
            u.constants = ["%s(zz.P.init(%d, %s))" % (n, self.number(), self.mark(self.literal(F), F)) for n in u.constants_names]
            u.members += ["public final %s own;" % self.tn(F), "%s(%s own) { zz.P.enter(%d);\nthis.own = %s;\n}" % (u.name, self.tn(F), self.number(), self.mark("own", F))]
            self.count += 1
        elif kind == "record":
            F = self.T()
            u.heads, u.ctor = "(%s part)" % self.tn(F), [F]
            u.fields.append(("part", F, "part", None, False))
            u.names.add("part")
        elif self.chance(0.6):
            F = self.T() if self.chance(0.8) else self.container(self.T(), 1)
            u.fields.append(("own", F, None, None, False))
            u.ctor = [F]
            self.count += 1
            u.private.add("own")
            u.members += ["private %s own;" % self.tn(F), "%s(%s own) { zz.P.enter(%d);\nthis.own = %s;\n}" % ("public " + u.name, self.tn(F), self.number(), self.mark("own", F))]
        for op in t.ops[:1] + [o for o in t.ops[1:] if self.chance(0.2)]:
            self.override(u, t, op, d)
        u.done = True
        return u

    def override(self, u, t, op, d, outer=None):
        x, params, R, _ = op
        names = self.r.sample(["a", "b", "x", "y", "arg", "in"], len(params))
        body = lambda c: self.gen(c, R, d - 1) if d > 0 else self.leaf(c, R)
        if op is not t.ops[0] and self.chance(0.4):
            up = "super" if t.kind == "class" else t.path + ".super"
            if t.kind == "class" or "B14" not in self.off:
                body = lambda c: self.convert(c, "%s.%s(%s)" % (up, x, ", ".join(names)), R, R)
        self.define(u, x, list(zip(names, params)), R, False, body, mods=self.r.choice(["@Override\npublic ", "public "]), outer=outer)

    def anonymous(self, c, t, d):
        """new T() { ... } with the visible constants of the method around it."""
        u = Class("", "class", c.cls, c.cls.top.package)
        u.local, u.up, u.done = True, t, False
        self.override(u, t, t.ops[0], d, c)
        return "new %s() {\n%s\n}" % (t.path, "\n".join(m if isinstance(m, str) else m.text() for m in u.members))

    def instance_method(self, t, d):
        """One more method of a finished class, it reads the fields."""
        R = self.T()
        x = self.mname(t)
        params = [("with", self.T())] if self.chance(0.5) else []
        self.define(t, x, params, R, False, lambda c: self.gen(c, R, d))
        t.ops.append([x, [p for _, p in params], R, True])
        return x, params, R

    # ---------- expressions ----------
    def gen(self, c, T, d):
        if d <= 0 or self.full() and self.chance(0.7):
            return self.leaf(c, T)
        fit = [(w, (n, f)) for n, f, w, types, expr, _ in self.productions if (expr or c.out is not None) and (types is None or T in types if scalar(T) else types is None or "any" in types)]
        if not scalar(T):
            fit.append((sum(w for w, _ in fit) * 0.7 + 0.1, ("make", lambda g, c, T, d: g.make(c, T, d))))
        if not fit:
            return self.leaf(c, T)
        n, f = self.pick(fit)
        e = f(self, c, T, d - 1)
        if e is None:
            return self.leaf(c, T)
        self.used.add(n)
        return self.mark(e, T) if scalar(T) and self.chance(0.2) else e

    def hold(self, c, S, d):
        """Keep the object in a variable or a field that is visible later. Returns the way to it."""
        r = self.r.random()
        if r < 0.2 and not (S[0] == "o" and S[1].local):
            named = [x for x in self.classes if not x.local and x.kind == "class" and not x.params]
            t = self.r.choice(named)
            x = "s" + str(self.number())
            if self.chance(0.4):
                t.members.insert(0, "public static %s %s = zz.P.init(%d, %s);" % (self.tn(S), x, self.number(), self.make(Context(t, True, [], None, [], False), S, 1)))
            else:
                t.members.insert(0, "public static %s %s;" % (self.tn(S), x))
                c.out.append("%s.%s = %s;" % (t.path, x, self.gen(c, S, d)))
            return "%s.%s" % (t.path, x)
        e = self.gen(c, S, d)
        if any(e == v[0] and v[2] for v in c.vars) and e != "this" and self.chance(0.7):
            return e
        return self.local(c, S, e, word="final " + self.tn(S) if self.chance(0.1) else "var" if self.chance(0.1) and re.match(r"new \w+\(", e) and S[0] == "o" and not S[1].abstract and S[1].kind != "interface" else None)

    def cond(self, c, d):
        return self.gen(c, "boolean", d if self.chance(0.6) else 0)

    # ---------- changes of an object ----------
    def can_change(self, S):
        return not scalar(S) and (S[0] in ("arr", "list", "map", "deque", "ref", "box", "sb") or S[0] == "o" and any(
            f[3] or f[4] and S[1].kind == "class" for t in S[1].line() for f in t.fields))

    def mutate(self, c, h, S, d):
        """Statements that change what the object h holds."""
        k, r = S[0], self.r
        value = lambda T: self.gen(c, T, d)
        if self.chance(0.12) and k != "o":
            h = self.local(c, S, h)                                    # an alias
        if k == "arr":
            i = self.mark(r.choice("01"), "int") if self.chance(0.3) else r.choice("01")
            ways = ["%s[%s] = %s" % (h, i, value(S[1]))]
            if S[1] in ("int", "String", "long"):
                ways.append("%s[%s] += %s" % (h, i, value(S[1])))
            if S[1] == "int":
                ways += ["%s[%s]++" % (h, i), "Arrays.fill(%s, %s)" % (h, value("int"))]
            self.stmt(c, r.choice(ways))
        elif k == "list":
            e = value(S[1])
            ways = ["%s.add(%s)", "%s.set(0, %s)", "%s.add(0, %s)", "%s.set(1, %s)", "%s.addAll(List.of(%s))" if scalar(S[1]) else "%s.add(%s)", "Collections.addAll(%s, %s)" if scalar(S[1]) else "%s.add(%s)"]
            if self.chance(0.2):
                k = c.code(False)
                x = self.name(k)
                k.vars.append((x, S[1], True))
                self.stmt(c, "%s.replaceAll(%s -> %s)" % (h, x, self.gen(k, S[1], d)))
            elif self.chance(0.15):
                self.stmt(c, r.choice(["Collections.reverse(%s)", "Collections.swap(%s, 0, 1)"]) % h)
            else:
                self.stmt(c, r.choice(ways) % (h, e))
        elif k == "map":
            y = r.choice("aabc")
            e = value(S[1])
            if S[1] in ("int", "String") and self.chance(0.3):
                self.stmt(c, '%s.merge("%s", %s, %s)' % (h, y, e, r.choice(["(one, two) -> one + two", "(one, two) -> two"])))
            elif self.chance(0.25):
                k = c.code(False)
                x = self.name(k)
                k.vars.append((x, "String", True))
                self.stmt(c, r.choice(['%s.computeIfAbsent("c", %s -> %s)', '%s.computeIfPresent("a", (%s, old) -> %s)', '%s.replaceAll((%s, old) -> %s)']) % (h, x, self.gen(k, S[1], d)))
            else:
                self.stmt(c, r.choice(['%s.put("%s", %s)', '%s.put("%s", %s)', '%s.putIfAbsent("%s", %s)', '%s.putAll(Map.of("%s", %s))']) % (h, y, e))
        elif k == "deque":
            self.stmt(c, r.choice(["%s.push(%s)", "%s.addLast(%s)", "%s.offer(%s)", "%s.addFirst(%s)"]) % (h, value(S[1])))
        elif k == "ref":
            if self.chance(0.3):
                k = c.code(False)
                x = self.name(k)
                k.vars.append((x, S[1], True))
                self.stmt(c, "%s.%s(%s -> %s)" % (h, r.choice(["updateAndGet", "getAndUpdate"]), x, self.gen(k, S[1], d)))
            else:
                self.stmt(c, "%s.%s(%s)" % (h, r.choice(["set", "getAndSet"]), value(S[1])))
        elif k == "box":
            self.stmt(c, r.choice(["%s.set(%s)", "%s.value = %s"]) % (h, value(S[2])))
        elif k == "sb":
            T = self.T()
            self.stmt(c, r.choice(["%s.append(%s)", "%s.append(%s)", "%s.insert(0, %s)"]) % (h, value(T)) if self.chance(0.85) else h + ".reverse()")
        elif k == "o":
            ways = [f for t in S[1].line() for f in t.fields if f[3] or f[4] and S[1].kind == "class"]
            inner = [f for t in S[1].line() for f in t.fields if self.can_change(f[1]) and (f[2] or f[4])]
            if inner and (not ways or self.chance(0.4)) and d >= 0:
                f = r.choice(inner)
                self.mutate(c, "%s.%s" % (h, f[2] + "()" if f[2] else f[0]), f[1], d - 1)
            elif ways:
                f = r.choice(ways)
                if S[1].kind == "class" and self.chance(0.3) and not self.full() and not S[1].local:
                    t = next(t for t in S[1].line() if f in t.fields)       # a new method of the class changes the field
                    x = self.mname(t)
                    T = self.T() if self.chance(0.6) else f[1]
                    self.define(t, x, [("by", T)], None, False, lambda m: self.assign_field(m, f, d))
                    self.stmt(c, "%s.%s(%s)" % (h, x, value(T)))
                elif f[3]:
                    self.stmt(c, "%s.%s(%s)" % (h, f[3], value(f[1])))
                elif f[1] in ("int", "String", "long") and self.chance(0.3):
                    self.stmt(c, "%s.%s += %s" % (h, f[0], value(f[1])))
                else:
                    self.stmt(c, "%s.%s = %s" % (h, f[0], value(f[1])))

    def assign_field(self, c, f, d):
        x = f[0] if f[0] not in c.taken and self.chance(0.6) else "this." + f[0]
        if f[1] in ("int", "long", "String") and self.chance(0.4):
            self.stmt(c, "%s += %s" % (x, self.gen(c, f[1], d)))
        else:
            self.stmt(c, "%s = %s" % (x, self.gen(c, f[1], d)))

    # ---------- taking a value out ----------
    def use(self, c, h, S, T, d):
        k, r = S[0], self.r
        if c.out is not None and k in ("list", "arr", "deque", "map") and self.chance(0.45):
            return self.walk_over(c, h, S, T, d)
        if c.out is not None and not (k == "o" and S[1].local) and self.chance(0.2) and not self.full():      # a method that reads it
            t = self.host(c)
            x = self.mname(t)
            self.define(t, x, [("from", S)], T, True, lambda m: self.use(m, "from", S, T, d - 1))
            return "%s.%s(%s)" % (t.path, x, h)
        if k in ("list", "deque") and self.chance(0.35):
            return self.stream(c, h + ".stream()", S[1], T, d)
        if k == "opt" and self.chance(0.6):
            e = self.lambda_of(c, [S[1]], T, max(d, 0))
            return r.choice(["%s.%smap(%s).orElse(%s)", "%s.%smap(%s).orElseGet(() -> %s)"]) % (h, "" if scalar(T) else "<%s>" % self.tn(T), e, self.leaf(c.code(False), T))
        if k == "fun":
            e = "%s.apply(%s)" % (h, self.gen(c, S[1], d))
            return e if S[2] == T else self.convert(c, e, S[2], T)
        if k == "map" and S[1] == T and self.chance(0.5):
            return r.choice(['%s.getOrDefault("%s", %s)', '%s.getOrDefault("%s", %s)']) % (h, r.choice("abc"), self.leaf(c, T))
        if k == "o" and T == "String" and self.shows(S) and self.chance(0.4):
            return r.choice(['"" + %s', "String.valueOf(%s)", "%s.toString()", 'String.format("%%s", %s)']) % h
        if k == "o" and self.chance(0.3) and S[1].kind != "interface" and not self.full() and not S[1].local:
            x, params, R = self.instance_method(S[1], d)
            e = "%s.%s(%s)" % (h, x, ", ".join(self.gen(c, p, d) for _, p in params))
            return e if R == T else self.convert(c, e, R, T)
        if k == "o":
            ops = [o for t in S[1].line() for o in t.ops if o[3] and o[2] == T]
            if ops and self.chance(0.7):
                o = r.choice(ops)
                return "%s.%s(%s)" % (h, o[0], ", ".join(self.gen(c, p, d) for p in o[1]))
        found = self.take(h, S, T, 3, c)
        if found:
            return r.choice(found)
        for R in SCALARS:
            found = self.take(h, S, R, 2, c)
            if found:
                e = self.convert(c, r.choice(found), R, T)
                if e:
                    return e
        return None

    def walk_over(self, c, h, S, T, d):
        """A loop over the elements that collects a result."""
        if not scalar(T):
            return None
        r, k, E = self.r, S[0], S[1]
        x = self.local(c, T, self.mark(self.literal(T), T), final=False)
        b = c.block()
        way = r.random()
        y = self.name(b)
        if k == "map":
            if way < 0.5:
                c.out.append("for (Map.Entry<String, %s> %s : %s.entrySet()) {\nzz.P.step();" % (self.tn(E, True), y, h))
                item = y + ".getValue()"
            else:
                c.out.append("for (%s %s : %s.values()) {\nzz.P.step();" % (self.tn(E), y, h))
                item = y
        elif way < 0.5 or k == "deque" and way < 0.8:
            c.out.append("for (%s %s : %s) {\nzz.P.step();" % (self.tn(E), y, h))
            item = y
        elif k != "arr" and way < 0.8:
            c.taken.add(y)
            c.out += ["Iterator<%s> %s = %s.iterator();" % (self.tn(E, True), y, h), "while (%s.hasNext()) {\nzz.P.step();" % y]
            item = y + ".next()"
        else:
            size = h + (".length" if k == "arr" else ".size()")
            if k == "deque":
                c.out.append("for (int %s = 0; %s < 1; %s++) {\nzz.P.step();" % (y, y, y))
                item = h + ".getLast()"
            else:
                c.out.append("for (int %s = %s; %s < %s; %s++) {\nzz.P.step();" % (y, "0", y, size, y))
                item = "%s[%s]" % (h, y) if k == "arr" else "%s.get(%s)" % (h, y)
        z = item
        if item != y:
            z = self.local(b, E, item)
        else:
            b.vars.append((y, E, True))
        if self.chance(0.25):
            c.out.append("if (%s) {\n%s;\n}" % (self.leaf(b, "boolean"), r.choice(["continue", "break"])))
        e = self.convert(b, z, E, T) or self.gen(b, T, d - 1)
        if self.chance(0.3) and d > 0:
            e = self.combine(T, self.atom(e), self.gen(b, T, d - 1))
        c.out += ["%s = %s;" % (x, self.combine(T, x, e)), "}"]
        return x

    def stream(self, c, s, E, T, d):
        """A chain of stream operations over elements of type E."""
        r = self.r
        k = c.code(False)
        x = self.name(k)
        k.vars.append((x, E, True))
        if self.chance(0.3):
            s += ".filter(%s -> %s)" % (x, self.leaf(k, "boolean"))
        if self.chance(0.1) and scalar(E) and E != "boolean":
            s += ".sorted()"
        if self.chance(0.1):
            s += ".peek(%s -> { })" % x
        e = self.convert(k, x, E, T) or self.gen(k, T, d - 1)
        if d > 0 and self.chance(0.4) and scalar(T):
            e = self.combine(T, e, self.gen(k, T, d - 1))
        end = r.random()
        if T == "int" and end < 0.4:
            return "%s.mapToInt(%s -> %s).%s" % (s, x, e, r.choice(["sum()", "max().orElse(%s)" % self.leaf(c, "int")]))
        if T == "boolean" and end < 0.5:
            return "%s.%s(%s -> %s)" % (s, r.choice(["anyMatch", "allMatch", "noneMatch"]), x, e)
        if T == "String" and end < 0.4:
            return '%s.map(%s -> %s).collect(Collectors.joining("%s"))' % (s, x, e, r.choice(["", ",", "-"]))
        s = "%s.map(%s -> %s)" % (s, x, e)
        if scalar(T) and end < 0.8:
            return "%s.reduce(%s, (one, two) -> %s)" % (s, self.mark(self.literal(T), T), "(%s) (%s)" % (T, self.combine(T, "one", "two")) if T in ("char",) else self.combine(T, "one", "two"))
        return "%s.findFirst().orElse(%s)" % (s, self.leaf(c, T))

    # ---------- what surrounds a change ----------
    def wrap(self, c, h, S, body, d, local=False):
        """body(context, way to the object) writes the change; the wrapper decides where the code of the change stands and who runs it."""
        fit = [(w, (n, f)) for n, f, w, near, _ in self.wrappers if near or not local]
        if S is not None and not scalar(S) and S[0] == "o" and S[1].local:
            fit = [x for x in fit if x[1][0] not in ("w_method", "w_reference", "w_task", "w_recursion", "w_early", "w_and")]
        if self.full():
            fit = [x for x in fit if x[1][0] in ("w_plain", "w_if", "w_for", "w_lambda")] or fit
        n, f = self.pick(fit)
        self.used.add(n)
        inner = body
        if d > 1 and self.chance(0.3):
            inner = lambda k, x: self.wrap(k, x, S, body, d - 2, local or k is not c and False)
        f(self, c, h, S, inner, d - 1)


def r_kind(r, t):
    return "class" if t.kind == "class" else r.choice(["class", "class", "class", "enum", "record"])


# ================= productions =================
@production(3, ("int", "long"), expr=True)
def arith(g, c, T, d):
    a, b, r = g.atom(g.gen(c, T, d)), g.atom(g.gen(c, T, d)), g.r
    way = r.random()
    if way < 0.6:
        return "%s %s %s" % (a, r.choice(["+", "+", "-", "*", "^", "&", "|"]), b)
    if way < 0.7:
        return "%s %s %s" % (a, r.choice(["<<", ">>", ">>>"]), r.choice("123"))
    if way < 0.8:
        return "%s %s %s" % (a, r.choice(["/", "%"]), g.mark(r.choice(["3", "5", "10"]), "int"))
    if way < 0.9:
        return "Math.%s(%s, %s)" % (r.choice(["max", "min"]), a, b)
    return "%s%s" % (r.choice(["-", "~"]), a)


@production(3, ("String",), expr=True)
def concat(g, c, T, d):
    r, S = g.r, g.T()
    a, b = g.gen(c, "String", d), g.gen(c, S, d)
    way = r.random()
    if way < 0.6:
        return "%s + %s" % (g.atom(a), g.atom(b))
    if way < 0.7:
        return 'String.format("%%s-%%s", %s, %s)' % (a, b)
    if way < 0.8:
        return "%s.concat(%s)" % (g.atom(a), g.gen(c, "String", d))
    if way < 0.9:
        return 'String.join("/", %s, %s)' % (a, g.gen(c, "String", d))
    return "new StringBuilder(%s).append(%s).toString()" % (a, b)


@production(1.5, ("String", "int", "char"), expr=True)
def text_method(g, c, T, d):
    a = g.atom(g.gen(c, "String", d))
    if T == "int":
        return g.r.choice([a + ".length()", '%s.indexOf(%s)' % (a, g.leaf(c, "String")), a + ".hashCode() % 100"])
    if T == "char":
        return '(%s + "k").charAt(0)' % a
    return g.r.choice([a + ".toUpperCase()", a + ".trim()", '%s.replace("a", %s)' % (a, g.leaf(c, "String")), '(%s + "abc").substring(%s)' % (a, g.r.choice(["1", "2"])),
                       "%s.repeat(2)" % a, "new StringBuilder(%s).reverse().toString()" % a])


@production(3, ("boolean",), expr=True)
def logic(g, c, T, d):
    r = g.r
    way = r.random()
    if way < 0.45:
        return "%s %s %s" % (g.atom(g.gen(c, "int", d)), r.choice(["<", ">", "==", "!=", ">=", "<="]), g.atom(g.gen(c, "int", 0 if g.chance(0.6) else d)))
    if way < 0.65:
        return "%s %s %s" % (g.atom(g.gen(c, "boolean", d)), r.choice(["&&", "||"]), g.atom(g.gen(c, "boolean", d)))
    if way < 0.75:
        return "!" + g.atom(g.gen(c, "boolean", d))
    if way < 0.9:
        return "%s.equals(%s)" % (g.atom(g.gen(c, "String", d)), g.leaf(c, "String"))
    return "(%s & 1) == 0" % g.atom(g.gen(c, "int", d))


@production(1.5, expr=True)
def ternary(g, c, T, d):
    return "%s ? %s : %s" % (g.atom(g.cond(c, d)), g.gen(c, T, d), g.gen(c, T, d))


@production(1.5, ("int", "long", "boolean", "String", "char", "double"), expr=True)
def other_type(g, c, T, d):
    S = g.T()
    if S == T:
        return None
    return g.convert(c, g.gen(c, S, d), S, T)


@production(4, expr=True)
def call_static(g, c, T, d):
    have = [m for m in g.statics if m[3] == T]
    if have and g.chance(g.share):
        t, x, params, _ = g.r.choice(have)
        return "%s.%s(%s)" % (t.path, x, ", ".join(g.gen(c, p, d) for p in params))
    if g.full():
        return None
    return g.static_call(c, T, d)


@production(2)
def variable(g, c, T, d):
    return g.local(c, T, g.gen(c, T, d))


@production(6)
def through_object(g, c, T, d):
    """Make an object, change it, take the value out."""
    S = g.container(T)
    h = g.hold(c, S, d)
    for _ in range(g.r.choice([0, 1, 1, 2])):
        if g.can_change(S):
            g.wrap(c, h, S, lambda k, x: g.mutate(k, x, S, d - 1), d)
    return g.use(c, h, S, T, d)


@production(1.2, expr=True)
def direct_object(g, c, T, d):
    """The object is used where it is made."""
    if not scalar(T):
        return None
    S = g.r.choice([("list", T), ("map", T), ("opt", T), ("box", g.box(), T), ("arr", T), ("ref", T)])
    e = g.make(c.code(False) if c.out is None else c, S, d)
    if S[0] == "list" and g.chance(0.5):
        return g.stream(c, "Stream.of(%s, %s)" % (g.gen(c, T, d), g.gen(c, T, d)), T, T, d)
    e = g.atom(e) if not re.fullmatch(r"\w+", e) else e
    if S[0] == "arr":
        return "(%s)[%s]" % (e, g.r.choice("01"))
    if "<>" in e:
        return None if S[0] != "ref" else None
    found = g.take(e, S, T, 1, c)
    return g.r.choice(found) if found else None


@production(3)
def place(g, c, T, d):
    """A variable of the method that is assigned again."""
    x = g.local(c, T, g.gen(c, T, d), final=False)

    def change(k, h):
        e = g.gen(k, T, d - 1)
        if T in ("int", "long", "String") and g.chance(0.3):
            g.stmt(k, "%s += %s" % (h, e))
        elif T in ("int", "long") and g.chance(0.15):
            g.stmt(k, g.r.choice(["%s++", "--%s"]) % h)
        else:
            g.stmt(k, "%s = %s" % (h, e if not scalar(T) or g.chance(0.25) else g.combine(T, h, e)))
    for _ in range(g.r.choice([1, 1, 2])):
        g.wrap(c, x, T, change, d, local=True)
    return x


@production(1.5)
def late_variable(g, c, T, d):
    """T x; if (c) x = a; else x = b;"""
    x = g.name(c)
    c.out.append("%s %s;" % (g.tn(T), x))
    c.out.append("if (%s) {" % g.cond(c, d))
    k = c.block()
    c.out.append("%s = %s;\n} else {" % (x, g.gen(k, T, d)))
    k = c.block()
    c.out.append("%s = %s;\n}" % (x, g.gen(k, T, d)))
    c.vars.append((x, T, False))
    return x


@production(1.2)
def switch_old(g, c, T, d):
    x = g.name(c)
    c.out += ["%s %s = %s;" % (g.tn(T), x, g.leaf(c, T)), "switch (%s) {" % ("(%s) & 3" % g.gen(c, "int", d))]
    for i in g.r.sample(range(4), 2):
        k = c.block()
        c.out.append("case %d: {" % i)
        c.out.append("%s = %s;" % (x, g.gen(k, T, d)))
        c.out.append("}" if g.chance(0.3) else "break;\n}")
    k = c.block()
    c.out.append("default: {")
    c.out.append("%s = %s;\n}\n}" % (x, g.gen(k, T, d)))
    c.vars.append((x, T, False))
    return x


@production(1.2, expr=True)
def switch_new(g, c, T, d):
    r = g.r
    text = g.chance(0.3)
    head = g.gen(c, "String", d) if text else "(%s) & 3" % g.gen(c, "int", d)
    arms = []
    for i in r.sample(WORDS if text else range(4), 2):
        label = '"%s"' % i if text else str(i)
        if g.chance(0.35) and "B2" not in g.off:
            k = Context(c.cls, c.static, [v for v in c.vars if v[2] or c.out is not None], [], c.taken, c.this, 0, True)
            e = g.gen(k, T, d)
            arms.append("case %s -> {\nzz.P.step();\n%syield %s;\n}" % (label, "".join(s + "\n" for s in k.out), e))
        else:
            k = Context(c.cls, c.static, c.vars, None, c.taken, c.this, 0, True)
            arms.append("case %s -> %s;" % (label, g.gen(k, T, d)))
    k = Context(c.cls, c.static, c.vars, None, c.taken, c.this, 0, True)
    arms.append("default -> %s;" % g.gen(k, T, d))
    return "switch (%s) {\n%s\n}" % (head, "\n".join(arms))


@production(1.5)
def exception(g, c, T, d):
    """A method that can throw, called inside try."""
    if g.full():
        return None
    r = g.r
    kinds = getattr(g, "errors", None)
    if kinds is None:
        g.errors = kinds = []
    if not kinds or g.chance(0.3):
        t = g.new_class()
        F = g.T()
        checked = g.chance(0.3)
        t.sup = "Exception" if checked else r.choice(["RuntimeException", "IllegalStateException"])
        old = [k for k in kinds if k[0].sup != "Exception" and not checked]
        if old and g.chance(0.4):
            up = r.choice(old)
            t.up, t.sup, F, checked = up[0], up[0].path, up[1], up[2]
        g.count += 1
        m = Method("public %s(%s code)" % (t.name, g.tn(F)), g.number())
        if t.up is not None:
            m.first = "super(%s);" % g.mark("code", F)
        else:
            t.members.append("public %s code;" % g.tn(F))
            m.first = "super(%s);" % ('"" + code' if g.chance(0.5) else '"failed"')
            g.stmt_line(m.lines, "this.code = " + g.mark("code", F))
            t.fields.append(("code", F, None, None, True))
        t.members.append(m)
        t.names |= {"getMessage", "getCause"}
        t.done, t.local = True, False
        t.thrown = True
        g.classes.remove(t)
        kinds.append((t, F, checked))
    t, F, checked = r.choice(kinds)
    host = g.host(c)
    params, args = g.params_for(c, d, 2)
    x = g.mname(host)

    def body(k):
        k.out.append("if (%s) {" % g.cond(k, d))
        k.out.append("throw new %s(%s);\n}" % (t.path, g.gen(k.block(), F, d)))
        return g.gen(k, T, d)
    g.define(host, x, params, T, True, body, throws=" throws %s" % t.path if checked else "")
    v = g.name(c)
    first = g.chance(0.5)
    c.out += ["%s %s%s;" % (g.tn(T), v, " = " + g.leaf(c, T) if first else ""), "try {"]
    k = c.block()
    k.out.append("%s = %s.%s(%s);" % (v, host.path, x, ", ".join(args)))
    e = g.name(c)
    caught = t if g.chance(0.7) or t.up is None else t.up
    c.out.append("} catch (%s %s) {" % (caught.path if checked or g.chance(0.7) else "RuntimeException", e))
    k = c.block()
    named = c.out[-1].split("(")[1].split(" ")[0] != "RuntimeException"
    if named:
        k.vars.append((e + ".code", F, True))
    k.out.append("%s = %s;" % (v, (g.convert(k, e + ".code", F, T) if named and g.chance(0.7) else None) or g.gen(k, T, d)))
    if first and g.chance(0.35):
        c.out.append("} finally {")
        k = c.block()
        k.out.append("%s = %s;" % (v, g.combine(T, v, g.gen(k, T, d)) if scalar(T) else g.gen(k, T, d)))
    c.out.append("}")
    c.vars.append((v, T, False))
    return v


@production(0.7, ("int", "String"), tag="implicit")
def machine_exception(g, c, T, d):
    """An exception that no throw statement shows."""
    x = g.name(c)
    c.out += ["%s %s;" % (g.tn(T), x), "try {"]
    k = c.block()
    n = g.gen(k, "int", d)
    e = g.r.choice(["10 / (%s & 3)", "new int[] {4, 5}[%s & 3]", "Integer.parseInt((%s & 3) > 1 ? \"x\" : \"6\")", "List.of(1, 2).get(%s & 3)"]) % g.atom(n)
    k.out.append("%s = %s;" % (x, g.convert(k, e, "int", T)))
    c.out.append("} catch (RuntimeException %s) {" % g.name(c, ["e", "failure"]))
    k = c.block()
    k.out.append("%s = %s;\n}" % (x, g.gen(k, T, d)))
    c.vars.append((x, T, False))
    return x


@production(1.5)
def counted_loop(g, c, T, d):
    if not scalar(T):
        return None
    r = g.r
    x = g.local(c, T, g.gen(c, T, d), final=False)
    b = c.block()
    i = g.name(b)
    n = g.mark(r.choice("234"), "int")
    label = "outer%d" % g.number() if g.chance(0.2) else ""
    way = r.random()
    if label:
        c.out.append("%s:" % label)
    if way < 0.5:
        c.out.append("for (int %s = 0; %s < %s; %s++) {\nzz.P.step();" % (i, i, n, i))
    else:
        c.out.insert(len(c.out) - bool(label), "int %s = 0;" % i)
        c.taken.add(i)
        c.out.append("while (%s++ < %s) {\nzz.P.step();" % (i, n) if way < 0.75 else "do {\nzz.P.step();\n%s++;" % i)
    b.vars.append((i, "int", False))
    if label:
        j = g.name(b)
        c.out += ["for (int %s = 0; %s < 2; %s++) {\nzz.P.step();" % (j, j, j), "if (%s) {\n%s %s;\n}" % (g.leaf(b, "boolean"), r.choice(["break", "continue"] if way < 0.75 else ["break"]), label)]
    if g.chance(0.3):
        c.out.append("if (%s) {\n%s;\n}" % (g.cond(b, d), r.choice(["break", "continue"])))
    c.out.append("%s = %s;" % (x, g.combine(T, x, g.gen(b, T, d))))
    if label:
        c.out.append("}")
    c.out.append("}" if way < 0.75 else "} while (%s < %s);" % (i, n))
    return x


@production(1.5, expr=True)
def recursion(g, c, T, d):
    if g.full() or not scalar(T):
        return None
    t = g.host(c)
    x = g.mname(t)
    S = g.T()

    def body(k):
        k.out.append("if (%s) {" % g.r.choice(["n <= %s" % g.mark("0", "int"), "n < 1"]))
        k.out.append("return %s;\n}" % g.gen(k.block(), T, d))
        again = "%s(n - 1, %s)" % (x, g.gen(k, S, 0))
        return g.combine(T, g.atom(g.gen(k, T, d)), again) if T != "char" else again
    g.define(t, x, [("n", "int"), ("with", S)], T, True, body)
    return "%s.%s(%s, %s)" % (t.path, x, g.mark(g.r.choice("123"), "int"), g.gen(c, S, d))


@production(1.2, expr=True)
def higher_order(g, c, T, d):
    """A method of the program that runs the code it is given."""
    if g.full():
        return None
    t = g.host(c)
    x = g.mname(t)
    A = g.T()
    way = g.r.random()
    if way < 0.5:
        S = ("sup", T) if g.chance(0.5) else ("fun", A, T)

        def body(k):
            e = "code.get()" if S[0] == "sup" else "code.apply(%s)" % g.gen(k, A, d)
            return g.combine(T, g.leaf(k, T), e) if scalar(T) and g.chance(0.5) else e
        g.define(t, x, [("code", S)], T, True, body)
        return "%s.%s(%s)" % (t.path, x, g.make(c, S, d))
    g.define(t, x, [("with", A)], ("sup", T), True, lambda k: g.make(k, ("sup", T), d))          # the code is returned
    return "%s.%s(%s).get()" % (t.path, x, g.gen(c, A, d))


@production(1.2, expr=True, tag="B12")
def reference(g, c, T, d):
    """Cls::method, object::method, Cls::new"""
    if g.full():
        return None
    r, A = g.r, g.T()
    way = r.random()
    if way < 0.6 or c.out is None:
        t = g.host(c)
        x = g.mname(t)
        g.define(t, x, [("a", A)], T, True, lambda k: g.gen(k, T, d))
        if c.out is None or g.chance(0.5):
            return "Optional.of(%s).map(%s::%s).get()" % (g.gen(c, A, d), t.path, x)
        f = g.local(c, ("fun", A, T), "%s::%s" % (t.path, x))
        return "%s.apply(%s)" % (f, g.gen(c, A, d))
    if not scalar(T):
        return None
    t = g.data_class(T)
    get = [f[2] for f in t.fields if f[1] == T and f[2]]
    if not get:
        return None
    o = g.hold(c, ("o", t), d)
    if g.chance(0.5):
        return "%s.get()" % g.local(c, ("sup", T), "%s::%s" % (o, get[0]))
    return "Stream.of(%s).map(%s::%s).findFirst().get()" % (o, t.path, get[0])


@production(1, expr=True)
def generic_method(g, c, T, d):
    """static <X> X pick(X a, X b)"""
    if g.full():
        return None
    if not hasattr(g, "generic_methods") or g.chance(0.3):
        t = g.host(c)
        x = g.mname(t)
        g.count += 1
        t.members.append("public static <X> X %s(X first, X second, boolean which) { zz.P.enter(%d);\n%s\n}" % (x, g.number(), g.r.choice([
            "return %s ? first : second;" % g.mark("which", "boolean"), "X out = first;\nif (%s) {\nout = second;\n}\nreturn out;" % g.mark("which", "boolean"),
            "List<X> both = new ArrayList<>();\nboth.add(first);\nboth.add(second);\nreturn both.get(%s ? 0 : 1);" % g.mark("which", "boolean")])))
        g.generic_methods = (t, x)
    t, x = g.generic_methods
    e = "%s.%s%s(%s, %s, %s)" % (t.path, "<%s>" % g.tn(T, True) if g.chance(0.15) else "", x, g.gen(c, T, d), g.gen(c, T, d), g.leaf(c, "boolean"))
    return "(int) " + e if T == "int" and g.chance(0.2) else e


@production(0.8, expr=True)
def varargs(g, c, T, d):
    if g.full() or not scalar(T):
        return None
    t = g.host(c)
    x = g.mname(t)
    S = g.T()
    g.define(t, x, [("items", ("arr", S))], T, True, lambda k: g.walk_over(k, "items", ("arr", S), T, d) if g.chance(0.6) else g.gen(k, T, d))
    m = t.members[-1]
    m = next(y for y in reversed(t.members) if isinstance(y, Method) and " %s(" % x in y.head)
    m.head = m.head.replace("[] items", "... items")
    return "%s.%s(%s)" % (t.path, x, ", ".join(g.gen(c, S, d) for _ in range(g.r.choice([2, 2, 3]))))


@production(1, expr=True)
def overloads(g, c, T, d):
    """Several methods with one name; the types of the arguments choose."""
    if g.full():
        return None
    t = g.host(c)
    x = g.mname(t)
    types = g.r.sample(["int", "long", "String", "boolean", "char", "double"], 2) + ([("o", g.classes[0])] if False else [])
    for S in types:
        g.define(t, x, [("a", S)], T, True, lambda k: g.gen(k, T, d if S == types[0] else 0))
    if g.chance(0.3):
        g.count += 1
        t.members.append("public static %s %s(Object a) { zz.P.enter(%d);\nreturn %s;\n}" % (g.tn(T), x, g.number(), g.gen(Context(t, True, [], None, [], False), T, 0)))
    return "%s.%s(%s)" % (t.path, x, g.gen(c, types[0], d))


@production(1.5, expr=True)
def static_field(g, c, T, d):
    """A static field with an initializer, or one that a static block fills."""
    named = [x for x in g.classes if not x.local and x.kind in ("class", "enum") and not x.params]
    t = g.r.choice(named)
    x = g.r.choice(["LIMIT", "base", "current", "SHARED"]) + str(g.number())
    k = Context(t, True, [], None, [], False)
    way = g.r.random()
    if way < 0.4 or t.kind == "enum":
        t.members.append("public static %s%s %s = zz.P.init(%d, %s);" % (g.r.choice(["", "final "]), g.tn(T), x, g.number(), g.gen(k, T, d)))
    elif way < 0.7:
        k.out, n = [], g.number()
        t.members.insert(0, "public static %s %s;" % (g.tn(T), x))
        e = g.gen(k, T, d)
        t.members.append("static { zz.P.enter(%d);\n%s\n%s = %s;\n}" % (n, "\n".join(k.out), x, e))
    else:
        t.members.insert(0, "public static %s %s = %s;" % (g.tn(T), x, g.leaf(k, T) if scalar(T) else "null"))
        if c.out is None:
            return None
        g.wrap(c, "%s.%s" % (t.path, x), T, lambda k, h: g.stmt(k, "%s = %s" % (h if h != x else "this." + x, g.gen(k, T, d))) if "." in h else k.out.append("zz.P.step();"), d)
        c.out.append("%s.%s = %s;" % (t.path, x, g.gen(c, T, d))) if g.chance(0.5) or not scalar(T) else None
    return "%s.%s" % (t.path, x)


@production(1.2)
def inner_class(g, c, T, d):
    """A class inside a method or a class that needs the object around it."""
    if g.full():
        return None
    if g.chance(0.6) or c.static or not c.this or c.cls.local or c.cls.kind != "class" or c.cls.params:
        t = Class("Local%d" % g.number(), "class", c.cls, "")
        t.local = True
        F = g.T()
        n = g.number()
        lines = ["class %s {" % t.name, "%s own;" % g.tn(F), "%s(%s own) { zz.P.enter(%d);\nthis.own = %s;\n}" % (t.name, g.tn(F), n, g.mark("own", F))]
        t.fields.append(("own", F, None, None, True))
        t.names |= {"own"}
        x = g.mname(t)
        g.count += 1
        outer = Context(c.cls, c.static, [v for v in c.vars if v[2] and v[0] != "own"], None, c.taken, c.this, 0, True)
        g.define(t, x, [], T, False, lambda k: g.gen(k, T, d), outer=outer)
        c.out.append("\n".join(lines + [m if isinstance(m, str) else m.text() for m in t.members] + ["}"]))
        v = g.name(c)
        c.out.append("%s %s = new %s(%s);" % (g.r.choice([t.name, "var"]), v, t.name, g.gen(c, F, d)))
        if g.chance(0.4):
            g.stmt(c, "%s.own = %s" % (v, g.gen(c, F, d)))
        return "%s.%s()" % (v, x)
    u = c.cls
    name = "Inner%d" % g.number()
    t = Class(name, "class", u, u.package)
    t.local = True                                              # nobody else makes its objects
    x = g.mname(t)
    outer = Context(u, False, [("%s.this" % u.name, ("o", u), True)], None, [], True)
    g.define(t, x, [], T, False, lambda k: g.gen(k, T, d), outer=outer)
    u.members.append("class %s {\n%s\n}" % (name, "\n".join(m if isinstance(m, str) else m.text() for m in t.members)))
    return "%s %s()" % ("new", name) + ".%s()" % x if g.chance(0.5) else "this.new %s().%s()" % (name, x)


@production(0.8)
def iterable(g, c, T, d):
    """An own Iterable in a for-each loop."""
    if g.full() or not scalar(T):
        return None
    E = g.T()
    t = g.new_class()
    t.impls.append("Iterable<%s>" % g.tn(E, True))
    g.count += 4
    n = [g.number() for _ in range(6)]
    k = Context(t, True, [], None, [], False)
    t.members += ["private %s seed;" % g.tn(E), "public %s(%s seed) { zz.P.enter(%d);\nthis.seed = %s;\n}" % (t.name, g.tn(E), n[0], g.mark("seed", E)),
                  "public Iterator<%s> iterator() { zz.P.enter(%d);\nreturn new Iterator<>() {\nint at = zz.P.init(%d, 0 + 0);" % (g.tn(E, True), n[1], n[2]),
                  "public boolean hasNext() { zz.P.enter(%d);\nreturn at < %s;\n}" % (n[3], g.mark("2", "int")),
                  "public %s next() { zz.P.enter(%d);\nat++;\nreturn %s;\n}\n};\n}" % (g.tn(E, True), n[4], "at > 1 ? %s : seed" % g.leaf(k, E))]
    t.ctor = [E]
    x = g.local(c, T, g.leaf(c, T), final=False)
    e = g.gen(c, E, d)
    b = c.block()
    y = g.name(b)
    c.out.append("for (%s %s : new %s(%s)) {\nzz.P.step();" % (g.tn(E), y, t.path, e))
    b.vars.append((y, E, True))
    c.out += ["%s = %s;" % (x, g.combine(T, x, g.convert(b, y, E, T) or g.leaf(b, T))), "}"]
    return x


@production(1)
def keyed(g, c, T, d):
    """An object with equals and hashCode as a key, or compareTo in a sorted collection."""
    if g.full():
        return None
    r, F = g.r, r_scalar(g.r)
    t = g.new_class()
    g.count += 3
    n = [g.number() for _ in range(5)]
    same = "part == other.part" if F == "int" else "part.equals(other.part)"
    order = "Integer.compare(part, other.part)" if F == "int" else "part.compareTo(other.part)"
    t.members += ["public %s part;" % F, "public %s(%s part) { zz.P.enter(%d);\nthis.part = %s;\n}" % (t.name, F, n[0], g.mark("part", F))]
    t.fields.append(("part", F, None, None, True))
    t.ctor = [F]
    t.names |= {"part", "compareTo", "equals", "hashCode"}
    sort = g.chance(0.5)
    if sort:
        t.impls.append("Comparable<%s>" % t.name)
        t.members.append("@Override\npublic int compareTo(%s other) { zz.P.enter(%d);\nreturn %s;\n}" % (t.path, n[1], g.mark(order, "int")))
    else:
        t.members += ["@Override\npublic boolean equals(Object o) { zz.P.enter(%d);\nif (!(o instanceof %s)) {\nreturn false;\n}\n%s other = (%s) o;\nreturn %s;\n}" % (
            n[1], t.path, t.path, t.path, g.mark(same, "boolean")),
            "@Override\npublic int hashCode() { zz.P.enter(%d);\nreturn %s;\n}" % (n[2], "part" if F == "int" else "part.hashCode()")]
    t.done = True
    K = t.path
    if sort:
        x = g.name(c)
        c.out.append("List<%s> %s = new ArrayList<>(List.of(new %s(%s), new %s(%s)));" % (K, x, K, g.gen(c, F, d), K, g.gen(c, F, 0)))
        c.out.append(r.choice(["Collections.sort(%s);", "%s.sort(null);", "%s.sort(Comparator.naturalOrder());"]) % x)
        return g.convert(c, "%s.get(0).part" % x, F, T) if scalar(T) else None
    x = g.name(c)
    way = r.random()
    if way < 0.6:
        c.out.append("Map<%s, %s> %s = new HashMap<>();" % (K, g.tn(T, True), x))
        g.stmt(c, "%s.put(new %s(%s), %s)" % (x, K, g.gen(c, F, d), g.gen(c, T, d)))
        return "%s.getOrDefault(new %s(%s), %s)" % (x, K, g.gen(c, F, 0), g.leaf(c, T))
    c.out.append("Set<%s> %s = new HashSet<>();" % (K, x))
    c.out.append("%s.add(new %s(%s));" % (x, K, g.gen(c, F, d)))
    e = "%s.contains(new %s(%s))" % (x, K, g.gen(c, F, 0))
    return g.convert(c, e, "boolean", T) if scalar(T) else None


def r_scalar(r):
    return r.choice(["int", "String"])


@production(0.8, expr=True)
def enum_value(g, c, T, d):
    """An enum with a field, a method and a switch over it."""
    if g.full() or not scalar(T):
        return None
    r = g.r
    have = [t for t in g.classes if t.kind == "enum" and t.done and any(f[1] == T for f in t.fields)]
    if have and g.chance(0.5):
        t = r.choice(have)
    else:
        t = g.new_class(kind="enum")
        t.constants_names = r.sample(["RED", "LOW", "FIRST", "MAIN", "COLD"], 3)
        t.fields.append(("own", T, None, None, True))
        k = Context(t, True, [], None, [], False)
        t.constants = ["%s(zz.P.init(%d, %s))" % (n, g.number(), g.gen(k, T, 0 if g.chance(0.7) else d)) for n in t.constants_names]
        g.count += 1
        t.members += ["public final %s own;" % g.tn(T), "%s(%s own) { zz.P.enter(%d);\nthis.own = %s;\n}" % (t.name, g.tn(T), g.number(), g.mark("own", T))]
        t.done = True
        if g.chance(0.5):
            g.instance_method(t, 1)
    A, B = r.sample(t.constants_names, 2)
    way = r.random() * (1 if "N1" not in g.off else 0.3) if g.chance(0.7) else 0.9
    if way < 0.3:
        return "%s.%s.own" % (t.path, A)
    if way < 0.5:
        return '%s.valueOf(%s ? "%s" : "%s").own' % (t.path, g.atom(g.cond(c, d)), A, B)
    if way < 0.7:
        return "%s.values()[(%s) & 1].own" % (t.path, g.gen(c, "int", d))
    return "switch (%s ? %s.%s : %s.%s) {\ncase %s -> %s;\ncase %s -> %s;\ndefault -> %s;\n}" % (
        g.atom(g.cond(c, d)), t.path, A, t.path, B, A, g.gen(c.code(False), T, d), B, g.gen(c.code(False), T, 0), g.leaf(c.code(False), T))


@production(0.8, tag="B1")
def pattern(g, c, T, d):
    """instanceof with a name, switch over types, record patterns."""
    if not scalar(T):
        return None
    t = g.family(T)
    if t.kind != "interface" or g.full():
        return None
    F = g.T()
    x, y = g.name(c), g.name(c)
    u = g.implement(t, d)
    fields = [f for f in u.fields if f[4] or f[2]]
    if not fields:
        return None
    f = g.r.choice(fields)
    c.out.append("%s %s = %s;" % (t.path, x, g.object(c, t, d) if g.chance(0.5) else g.object(c, u, d)))
    way = g.r.random()
    get = "%s.%s" % (y, f[2] + "()" if f[2] else f[0])
    if way < 0.5 or "B3" in g.off:
        return "%s instanceof %s %s ? %s : %s" % (x, u.path, y, (g.convert(c, get, f[1], T) or g.leaf(c, T)), g.leaf(c, T))
    if u.kind == "record" and g.chance(0.6) and ("." not in u.path or "G1" not in g.off):
        return "switch (%s) {\ncase %s(%s %s) -> %s;\ndefault -> %s;\n}" % (x, u.path, g.r.choice(["var", g.tn(f[1])]), y, (g.convert(c, y, f[1], T) or g.leaf(c, T)), g.leaf(c.code(False), T))
    return "switch (%s) {\ncase %s %s -> %s;\ndefault -> %s;\n}" % (x, u.path, y, (g.convert(c, get, f[1], T) or g.leaf(c, T)), g.leaf(c.code(False), T))


@production(0.6)
def resource(g, c, T, d, tag=""):
    """try (R r = ...): close runs at the end."""
    if g.full() or not scalar(T):
        return None
    t = g.new_class()
    t.impls.append("AutoCloseable")
    t.names |= {"close", "log", "own"}
    n = [g.number() for _ in range(3)]
    g.count += 2
    x, r = g.name(c), g.name(c)
    t.members += ["private %s[] log;" % g.tn(T), "public %s(%s[] log) { zz.P.enter(%d);\nthis.log = log;\n%s\n}" % (t.name, g.tn(T), n[0], "log[0] = %s;" % g.leaf(Context(t, True, [("log", ("arr", T), True)], None, [], False), T)),
                  "@Override\npublic void close() { zz.P.enter(%d);\nlog[1] = %s;\n}" % (n[1], g.gen(Context(t, True, [("log", ("arr", T), True)], None, [], False), T, d))]
    c.out.append("%s[] %s = {%s, %s};" % (g.tn(T), x, g.leaf(c, T), g.leaf(c, T)))
    c.vars.append((x, ("arr", T), True))
    c.out.append("try (%s %s = new %s(%s)) {" % (t.path, r, t.path, x))
    k = c.block()
    c.out.append("%s[0] = %s;\n}" % (x, g.combine(T, x + "[0]", g.gen(k, T, d))))
    return x + "[%s]" % g.r.choice("011")


@production(0.7, expr=True)
def thread(g, c, T, d):
    if not scalar(T) and (T[0] in ("sup", "fun") or T[0] == "o" and T[1].lam):
        return None
    k = c.code(False)
    return "CompletableFuture.%ssupplyAsync(() -> %s, Runnable::run).%s" % ("<%s>" % g.tn(T, True) if not scalar(T) or g.chance(0.5) else "", g.gen(k, T, d), g.r.choice(["join()", "thenApply(v -> v).join()", "getNow(null)"]))


@production(1, expr=True)
def assign_inside(g, c, T, d):
    """An assignment as a part of an expression."""
    if c.out is None or not scalar(T):
        return None
    x = g.local(c, T, g.leaf(c, T), final=False)
    e = "(%s = %s)" % (x, g.gen(c, T, d))
    if T == "int" and g.chance(0.4):
        return "%s + %s++ + %s" % (x, x, x)
    return g.combine(T, g.atom(e), x) if g.chance(0.7) else e


@production(1)
def registry(g, c, T, d):
    """Listeners kept in a field of an object; an event reaches them later and changes a third object."""
    if g.full() or not scalar(T):
        return None
    r, E = g.r, g.T()
    own = g.chance(0.5)
    if own:
        i = g.new_class(kind="interface")
        m = g.mname(i)
        i.members.append("void %s(%s event);" % (m, g.tn(E)))
        word = i.path
    else:
        m, word = "accept", "Consumer<%s>" % g.tn(E, True)
    t = g.new_class()
    g.count += 2
    add, fire = g.mname(t), g.mname(t)
    f = r.choice(["listeners", "handlers", "items"])
    b = Context(t, True, [("event", E, True)], None, ["event"], False)
    t.members += ["private final List<%s> %s = new ArrayList<>();" % (word, f),
                  "public void %s(%s one) { zz.P.enter(%d);\nif (zz.P.on(%d)) %s.add(one);\n}" % (add, word, g.number(), g.number(), f),
                  "public void %s(%s event) { zz.P.enter(%d);\n%s\n}" % (fire, g.tn(E), g.number(), r.choice([
                      "for (%s one : %s) {\nzz.P.step();\none.%s(%s);\n}" % (word, f, m, g.leaf(b, E)), "%s.forEach(one -> one.%s(%s));" % (f, m, g.leaf(b, E)),
                      "%s.get(0).%s(%s);" % (f, m, g.leaf(b, E))]))]
    t.done = True
    S = g.r.choice([("ref", T), ("arr", T), ("box", g.box(), T), ("o", g.data_class(T))])
    if not g.can_change(S):
        S = ("ref", T)
    h = g.hold(c, S, d)
    bus = g.local(c, ("o", t), "new %s()" % t.path)
    k = c.code()
    x = g.name(k)
    k.vars.append((x, E, True))
    g.mutate(k, h, S, d)
    g.stmt(c, "%s.%s(%s -> {\nzz.P.step();\n%s\n})" % (bus, add, x, "\n".join(k.out)), 0)
    g.stmt(c, "%s.%s(%s)" % (bus, fire, g.gen(c, E, d)))
    return g.use(c, h, S, T, d)


@production(1)
def library_parent(g, c, T, d):
    """A class of the program that extends a class of the library and changes what it does."""
    if g.full() or not scalar(T):
        return None
    r, t = g.r, g.new_class()
    B = g.tn(T, True)
    way = r.choice(["ArrayList", "HashMap", "AbstractList", "Thread"])
    k = Context(t, True, [("item", T, True)], None, ["item"], False)
    g.count += 1
    n = [g.number() for _ in range(6)]
    x = g.name(c)
    if way == "ArrayList":
        t.sup = "ArrayList<%s>" % B
        t.members.append("@Override\npublic boolean add(%s item) { zz.P.enter(%d);\nreturn super.add(%s);\n}" % (B, n[0], g.gen(k, T, d)))
        c.out.append("%s %s = new %s();" % (r.choice([t.path, "List<%s>" % B]), x, t.path))
        for _ in range(2):
            g.stmt(c, "%s.add(%s)" % (x, g.gen(c, T, d)), 0)
        return "%s.get(%s)" % (x, r.choice("01"))
    if way == "HashMap":
        t.sup = "HashMap<String, %s>" % B
        t.members.append("@Override\npublic %s get(Object key) { zz.P.enter(%d);\n%s item = super.get(key);\nreturn %s;\n}" % (B, n[0], g.tn(T), g.gen(k, T, d)))
        c.out.append("%s %s = new %s();" % (r.choice([t.path, "Map<String, %s>" % B]), x, t.path))
        g.stmt(c, '%s.put("a", %s)' % (x, g.gen(c, T, d)), 0)
        return '%s.get("a")' % x
    if way == "AbstractList":
        t.sup = "java.util.AbstractList<%s>" % B
        t.members += ["private %s item;" % g.tn(T), "public %s(%s item) { zz.P.enter(%d);\nthis.item = item;\n}" % (t.name, g.tn(T), n[1]),
                      "@Override\npublic %s get(int at) { zz.P.enter(%d);\nreturn %s;\n}" % (B, n[0], g.gen(k, T, d)),
                      "@Override\npublic int size() { zz.P.enter(%d);\nreturn %s;\n}" % (n[2], g.mark("2", "int"))]
        c.out.append("List<%s> %s = new %s(%s);" % (B, x, t.path, g.gen(c, T, d)))
        return g.use(c, x, ("list", T), T, d)
    t.sup = "Thread"
    t.members += ["public volatile %s out = %s;" % (g.tn(T), g.literal(T)), "private %s item;" % g.tn(T), "public %s(%s item) { zz.P.enter(%d);\nthis.item = item;\n}" % (t.name, g.tn(T), n[1]),
                  "@Override\npublic void run() { zz.P.enter(%d);\nout = %s;\n}" % (n[0], g.gen(k, T, d))]
    c.out.append("%s %s = new %s(%s);" % (t.path, x, t.path, g.gen(c, T, d)))
    c.out.append("%s.start();\ntry {\n%s.join();\n} catch (InterruptedException stop) {\nthrow new IllegalStateException(stop);\n}" % (x, x) if g.chance(0.6) else x + ".run();")
    return x + ".out"


@production(1)
def library_interface(g, c, T, d):
    """An object of the program that the library calls through its own interface: Comparator, Function, Supplier, Callable."""
    if g.full() or not scalar(T):
        return None
    r, t, B = g.r, g.new_class(), g.tn(T, True)
    A = r.choice(["int", "String"])
    g.count += 1
    n = g.number()
    F = g.T()
    t.members += ["private %s own;" % g.tn(F), "public %s(%s own) { zz.P.enter(%d);\nthis.own = %s;\n}" % (t.name, g.tn(F), g.number(), g.mark("own", F))]
    way = r.choice(["Function", "Comparator", "Supplier", "BiFunction", "Predicate"])
    k = lambda *vs: Context(t, True, [("own", F, True)] + list(vs), [], ["own"] + [v[0] for v in vs], False)
    made = "new %s(%s)" % (t.path, g.gen(c, F, d))

    def body(ctx, R):
        e = g.gen(ctx, R, d)
        return "".join(x + "\n" for x in ctx.out) + "return %s;" % g.mark(e, R)
    if way == "Function":
        t.impls.append("Function<%s, %s>" % (g.tn(A, True), B))
        t.members.append("@Override\npublic %s apply(%s a) { zz.P.enter(%d);\n%s\n}" % (B, g.tn(A, True), n, body(k(("a", A, True)), T)))
        a = g.gen(c, A, d)
        return r.choice(["Optional.of(%s).map(%s).get()", "Stream.of(%s).map(%s).findFirst().get()", "Map.of(\"k\", %s).entrySet().iterator().next().getValue() == null ? null : %s.apply(" + g.leaf(c, A) + ")"][:2]) % (a, made)
    if way == "Comparator":
        t.impls.append("Comparator<%s>" % B)
        t.members.append("@Override\npublic int compare(%s a, %s b) { zz.P.enter(%d);\n%s\n}" % (B, B, n, body(k(("a", T, True), ("b", T, True)), "int")))
        x = g.name(c)
        c.out.append("List<%s> %s = new ArrayList<>(List.of(%s, %s));" % (B, x, g.gen(c, T, d), g.gen(c, T, d)))
        if g.chance(0.6):
            c.out.append(r.choice(["%s.sort(%s);", "Collections.sort(%s, %s);"]) % (x, made))
            return "%s.get(0)" % x
        return r.choice(["Collections.max(%s, %s)", "%s.stream().sorted(%s).findFirst().get()"]) % (x, made)
    if way == "Supplier":
        t.impls.append("Supplier<%s>" % B)
        t.members.append("@Override\npublic %s get() { zz.P.enter(%d);\n%s\n}" % (B, n, body(k(), T)))
        return r.choice(["Stream.generate(%s).limit(1).findFirst().get()", "Optional.<%s>empty().orElseGet(%%s)" % B, "CompletableFuture.supplyAsync(%s, Runnable::run).join()"]) % made
    if way == "Predicate":
        t.impls.append("Predicate<%s>" % g.tn(A, True))
        t.members.append("@Override\npublic boolean test(%s a) { zz.P.enter(%d);\n%s\n}" % (g.tn(A, True), n, body(k(("a", A, True)), "boolean")))
        return g.convert(c, "Stream.of(%s, %s).%s(%s)" % (g.gen(c, A, d), g.leaf(c, A), r.choice(["anyMatch", "allMatch"]), made), "boolean", T)
    t.impls.append("BiFunction<%s, %s, %s>" % (B, B, B))
    t.members.append("@Override\npublic %s apply(%s a, %s b) { zz.P.enter(%d);\n%s\n}" % (B, B, B, n, body(k(("a", T, True), ("b", T, True)), T)))
    x = g.name(c)
    c.out.append('Map<String, %s> %s = new HashMap<>(Map.of("a", %s));' % (B, x, g.gen(c, T, d)))
    c.out.append('%s.merge("a", %s, %s);' % (x, g.gen(c, T, d), made))
    return '%s.get("a")' % x


@production(1)
def parent_calls_child(g, c, T, d):
    """The constructor or a method of the parent runs a method that the child overrides; the child may hide a field of the parent."""
    if g.full() or not scalar(T):
        return None
    r = g.r
    up, t = g.new_class(), g.new_class()
    up.abstract = g.chance(0.5)
    t.sup, t.up = up.path, up
    hook, f = g.mname(up), r.choice(FIELDS)
    k = lambda u, *vs: Context(u, True, list(vs), [], [v[0] for v in vs], False)

    def body(ctx, e=None):
        e = e or g.gen(ctx, T, d)
        return "".join(x + "\n" for x in ctx.out) + "return %s;" % g.mark(e, T)
    g.count += 4
    up.members += ["protected %s %s;" % (g.tn(T), f), "public %s() { zz.P.enter(%d);\n%s = %s();\n}" % (up.name, g.number(), f, hook)]
    up.members.append("protected abstract %s %s();" % (g.tn(T), hook) if up.abstract else "protected %s %s() { zz.P.enter(%d);\n%s\n}" % (g.tn(T), hook, g.number(), body(k(up))))
    hide = g.chance(0.3)
    if hide:
        t.members.append("protected %s %s = zz.P.init(%d, %s);" % (g.tn(T), f, g.number(), g.gen(Context(t, True, [], None, [], False), T, 0)))
    if g.chance(0.5):
        t.members.append("public %s() { zz.P.enter(%d);\n%s = %s;\n}" % (t.name, g.number(), f, g.combine(T, f, g.gen(k(t), T, 0))))
    t.members.append("@Override\nprotected %s %s() { zz.P.enter(%d);\n%s\n}" % (
        g.tn(T), hook, g.number(), body(k(t), g.combine(T, "super.%s()" % hook, g.gen(k(t), T, 0)) if not up.abstract and g.chance(0.4) else None)))
    x, get = g.mname(up), g.mname(up)
    up.members.append("public %s %s() { zz.P.enter(%d);\nreturn %s;\n}" % (g.tn(T), x, g.number(), g.combine(T, f, "%s()" % hook) if g.chance(0.4) else f))
    t.members.append("public %s %s() { zz.P.enter(%d);\nreturn %s;\n}" % (g.tn(T), get, g.number(), r.choice(["super.", "this.", ""]) + f))
    v = g.name(c)
    c.out.append("%s %s = new %s();" % (t.path, v, t.path))
    return "%s.%s()" % (v, r.choice([x, get]))


@production(1)
def visitor(g, c, T, d):
    """Double dispatch: accept(visitor) runs visitor.visit(this)."""
    if g.full() or not scalar(T):
        return None
    r = g.r
    shape, seen = g.new_class(kind="interface"), g.new_class(kind="interface")
    leaves = [g.new_class() for _ in range(2)]
    accept, visit = g.mname(shape, ["accept", "take", "apply"]), g.mname(seen, ["visit", "on", "accept"])
    shape.members.append("%s %s(%s with);" % (g.tn(T), accept, seen.path))
    g.count += 6
    F = g.T()
    for t in leaves:
        t.impls.append(shape.path)
        t.members += ["public %s part;" % g.tn(F), "public %s(%s part) { zz.P.enter(%d);\nthis.part = %s;\n}" % (t.name, g.tn(F), g.number(), g.mark("part", F)),
                      "public %s %s(%s with) { zz.P.enter(%d);\nreturn with.%s(this);\n}" % (g.tn(T), accept, seen.path, g.number(), visit)]
        t.fields.append(("part", F, None, None, True))
        t.ctor, t.done = [F], True
        seen.members.append("%s %s(%s one);" % (g.tn(T), visit, t.path))
    who = g.new_class()
    who.impls.append(seen.path)
    for t in leaves:
        g.define(who, visit, [("one", ("o", t))], T, False, lambda k: g.gen(k, T, d))
    x = g.name(c)
    a, b = leaves
    c.out.append("%s %s = %s ? new %s(%s) : new %s(%s);" % (shape.path, x, g.atom(g.cond(c, d)), a.path, g.gen(c, F, d), b.path, g.gen(c, F, 0)))
    return "%s.%s(new %s())" % (x, accept, who.path)


@production(1)
def enum_bodies(g, c, T, d):
    """An enum whose constants have their own methods, and a map with its constants as keys."""
    if g.full() or not scalar(T):
        return None
    r, t = g.r, g.new_class(kind="enum")
    x = g.mname(t)
    names = r.sample(["RED", "LOW", "FIRST", "MAIN", "COLD"], 2)
    A = g.T()
    g.count += 3
    bodies = []
    for n in names:
        k = Context(t, True, [("a", A, True)], [], ["a"], False)
        e = g.gen(k, T, d)
        bodies.append("%s {\n@Override\npublic %s %s(%s a) { zz.P.enter(%d);\n%sreturn %s;\n}\n}" % (n, g.tn(T), x, g.tn(A), g.number(), "".join(y + "\n" for y in k.out), g.mark(e, T)))
    t.constants, t.constants_names = bodies, names
    if g.chance(0.5):
        t.members.append("public abstract %s %s(%s a);" % (g.tn(T), x, g.tn(A)))
    else:
        t.members.append("public %s %s(%s a) { zz.P.enter(%d);\nreturn %s;\n}" % (g.tn(T), x, g.tn(A), g.number(), g.mark(g.literal(T), T)))
    way = r.random()
    y = g.name(c)
    if way < 0.4:
        c.out.append("%s %s = %s ? %s.%s : %s.%s;" % (t.path, y, g.atom(g.cond(c, d)), t.path, names[0], t.path, names[1]))
        return "%s.%s(%s)" % (y, x, g.gen(c, A, d))
    if way < 0.7:
        c.out.append("Map<%s, %s> %s = new EnumMap<>(%s.class);" % (t.path, g.tn(A, True), y, t.path))
        g.stmt(c, "%s.put(%s.%s, %s)" % (y, t.path, names[0], g.gen(c, A, d)), 0)
        return "%s.%s.%s(%s.get(%s.%s))" % (t.path, names[1], x, y, t.path, names[0])
    if "N1" in g.off:
        return None
    out = g.local(c, T, g.leaf(c, T), final=False)
    c.out.append("for (%s %s : %s.values()) {\nzz.P.step();\n%s = %s;\n}" % (t.path, y, t.path, out, g.combine(T, out, "%s.%s(%s)" % (y, x, g.leaf(c, A)))))
    return out


@production(0.8)
def builder(g, c, T, d):
    """new X.Builder().a(...).b(...).build()"""
    if g.full() or not scalar(T):
        return None
    t = g.new_class()
    F = g.T()
    g.count += 5
    n = [g.number() for _ in range(5)]
    a, b = g.r.sample(["size", "name", "state", "level"], 2)
    t.fields += [(a, T, None, None, True), (b, F, None, None, True)]
    t.members += ["public %s %s;\npublic %s %s;" % (g.tn(T), a, g.tn(F), b),
                  "private %s(Builder from) { zz.P.enter(%d);\nthis.%s = from.%s;\nthis.%s = from.%s;\n}" % (t.name, n[0], a, a, b, b),
                  "public static class Builder {\nprivate %s %s = %s;\nprivate %s %s = %s;" % (g.tn(T), a, g.literal(T), g.tn(F), b, g.literal(F)),
                  "public Builder %s(%s value) { zz.P.enter(%d);\nif (zz.P.on(%d)) this.%s = value;\nreturn this;\n}" % (a, g.tn(T), n[1], g.number(), a),
                  "public Builder %s(%s value) { zz.P.enter(%d);\n%s = %s;\nreturn this;\n}" % (b, g.tn(F), n[2], b, g.mark("value", F)),
                  "public %s build() { zz.P.enter(%d);\nreturn new %s(this);\n}\n}" % (t.name, n[3], t.name),
                  "public static Builder builder() { zz.P.enter(%d);\nreturn new Builder();\n}" % n[4]]
    t.ctor = []                                     # done stays False: only the builder makes its objects
    first, second = g.gen(c, T, d), g.gen(c, F, d)
    x = g.name(c, avoid=first + second)
    c.out.append("%s %s = %s.%s(%s).%s(%s).build();" % (t.path, x, ("%s.builder()" if g.chance(0.5) else "new %s.Builder()") % t.path, a, first, b, second))
    return "%s.%s" % (x, a)


@production(1, expr=True)
def comparing(g, c, T, d):
    """Comparators and collectors made from methods of the program."""
    if g.full() or not scalar(T):
        return None
    t = g.data_class(T)
    f = next((f for u in t.line() for f in u.fields if f[1] == T), None)
    if f is None or not f[2]:
        return None
    r = g.r
    a, b = g.object(c, t, 1 if d > 0 else 0), g.object(c, t, 0)
    x = r.choice(LOCALS) + str(g.number())
    way = r.random()
    if way < 0.5:
        return "Stream.of(%s, %s).%s(Comparator.comparing(%s::%s)).get().%s()" % (a, b, r.choice(["max", "min"]), t.path, f[2], f[2])
    if way < 0.75:
        return "Stream.of(%s, %s).sorted(Comparator.comparing(%s -> %s.%s())).toList().get(%s).%s()" % (a, b, x, x, f[2], r.choice("01"), f[2]) if False else \
            "Stream.of(%s, %s).sorted(Comparator.comparing(%s::%s)).toList().get(%s).%s()" % (a, b, t.path, f[2], r.choice("01"), f[2])
    return 'Stream.of(%s, %s).collect(Collectors.toMap(%s -> "k" + %s.%s(), %s -> %s.%s(), (one, two) -> two)).values().iterator().next()' % (a, b, x, x, f[2], x, x, f[2])


@production(0.7)
def object_typed(g, c, T, d):
    """The value goes through a variable or a parameter of type Object and a cast."""
    x = g.name(c)
    c.out.append("Object %s = %s;" % (x, g.gen(c, T, d)))
    generic = not scalar(T) and T[0] not in ("o", "sb") or not scalar(T) and T[0] == "arr" and g.generic_array(T[1])
    if generic:
        return None
    word = g.tn(T, True)
    return r_choice(g.r, ["(%s) %s" % (word, x), "%s instanceof %s ? (%s) %s : %s" % (x, word, word, x, g.leaf(c, T))])


def r_choice(r, options):
    return "(" + r.choice(options) + ")"


@production(0.8)
def identity(g, c, T, d):
    """The same object or another one: a == b."""
    if not scalar(T):
        return None
    t = g.data_class(g.T())
    S = ("o", t)
    if t.kind == "enum":
        return None
    a = g.local(c, S, g.gen(c, S, d))
    b = g.local(c, S, "%s ? %s : %s" % (g.atom(g.cond(c, d)), a, g.object(c, t, 0)))
    return g.convert(c, "(%s == %s)" % (a, b), "boolean", T)


@production(0.8)
def singleton(g, c, T, d):
    """A lazily made object in a static field, and a constructor that registers the object."""
    if g.full() or not scalar(T):
        return None
    t = g.new_class()
    f, get = r_name(g, ["value", "state", "level"]), g.mname(t, ["get", "instance", "of"])
    g.count += 2
    k = Context(t, True, [], None, [], False)
    t.fields.append((f, T, None, None, True))
    t.members += ["private static %s only;" % t.name, "public %s %s;" % (g.tn(T), f)]
    if g.chance(0.5):
        t.members += ["private %s(%s start) { zz.P.enter(%d);\n%s = start;\n}" % (t.name, g.tn(T), g.number(), f),
                      "public static %s %s() { zz.P.enter(%d);\nif (only == null) {\nonly = new %s(%s);\n}\nreturn only;\n}" % (t.name, get, g.number(), t.name, g.gen(k, T, d))]
    else:
        t.members += ["public %s(%s start) { zz.P.enter(%d);\n%s = %s;\nif (zz.P.on(%d)) only = this;\n}" % (t.name, g.tn(T), g.number(), f, g.mark("start", T), g.number()),
                      "public static %s %s() { zz.P.enter(%d);\nreturn only;\n}" % (t.name, get, g.number())]
        c.out.append("new %s(%s);" % (t.path, g.gen(c, T, d)))
    if g.chance(0.4):
        g.stmt(c, "%s.%s().%s = %s" % (t.path, get, f, g.gen(c, T, d)))
    t.local = False
    t.ctor = None
    t.done = False
    return "%s.%s().%s" % (t.path, get, f)


def r_name(g, pool):
    return g.r.choice(pool)


@production(0.7)
def return_in_try(g, c, T, d):
    """return inside try, catch and finally; the last one wins."""
    if g.full():
        return None
    t = g.host(c)
    x = g.mname(t)

    def body(k):
        k.out.append("try {")
        b = k.block()
        k.out.append("if (%s) {\nthrow new IllegalArgumentException(%s);\n}" % (g.cond(b, d), g.leaf(b, "String")))
        k.out.append("return %s;" % g.gen(b, T, d))
        k.out.append("} catch (IllegalArgumentException e) {")
        b = k.block()
        k.out.append("return %s;" % g.gen(b, T, d))
        if g.chance(0.4):
            k.out.append("} finally {")
            b = k.block()
            k.out.append("if (%s) {\nreturn %s;\n}" % (g.cond(b, d), g.gen(b.block(), T, 0)))
        k.out.append("}")
        lines = k.out[:]
        k.out[:] = []
        k.out.append("RAW")
        body.lines = lines
        return g.leaf(Context(k.cls, k.static, [], None, [], False), T)
    params, args = g.params_for(c, d, 2)
    m = g.define(t, x, params, T, True, body)
    m.lines[:] = body.lines
    return "%s.%s(%s)" % (t.path, x, ", ".join(args))


@production(0.8)
def cause_chain(g, c, T, d):
    """An exception wrapped into another one; the first one is found again with getCause."""
    if not scalar(T):
        return None
    x, e, f = g.name(c), g.name(c, ["e", "failure", "wrong"]), g.name(c, ["inner", "why"])
    k = c.block()
    c.out.append("%s %s = %s;" % (g.tn(T), x, g.leaf(c, T)))
    c.out.append("try {\ntry {")
    c.out.append("if (%s) {\nthrow new IllegalStateException(%s);\n}" % (g.cond(k, d), g.gen(c.code(False), "String", d)))
    c.out.append("} catch (IllegalStateException %s) {\nthrow new RuntimeException(%s, %s);\n}" % (f, g.leaf(c.code(False), "String"), f))
    c.out.append("} catch (RuntimeException %s) {" % e)
    c.out.append("%s = %s;\n}" % (x, g.combine(T, x, g.convert(k, "%s.%s" % (e, g.r.choice(["getCause().getMessage()", "getMessage()"])), "String", T) or g.leaf(k, T))))
    c.vars.append((x, T, False))
    return x


@production(1)
def reference_to_value(g, c, T, d):
    """The object before :: is an expression: a call, a new object, this, a field."""
    if g.full() or not scalar(T):
        return None
    r, t = g.r, g.data_class(T)
    get = next((f[2] for u in t.line() for f in u.fields if f[1] == T and f[2]), None)
    if not get:
        return None
    if c.this and not c.static and c.cls.name and g.chance(0.3) and any(v[0] == "this" for v in c.vars):
        x = g.mname(c.cls)
        g.define(c.cls, x, [], T, False, lambda k: g.gen(k, T, d))
        who, get = "this", x
    elif g.chance(0.5):
        who = g.static_call(c, ("o", t), d)
    else:
        who = "(%s)" % g.object(c, t, d) if t.kind != "enum" and not t.abstract else g.object(c, t, d)
        who = who[1:-1] if who.startswith("(new ") else who
    f = g.local(c, ("sup", T), "%s::%s" % (who, get))
    if g.chance(0.3):
        g.stmt(c, "%s.get()" % f, 0)
    return "%s.get()" % f if g.chance(0.6) else "Optional.<%s>empty().orElseGet(%s)" % (g.tn(T, True), f)


@production(1)
def generic_parent(g, c, T, d):
    """class Names extends Box<String>, or an implementation of an own generic interface."""
    if g.full() or not scalar(T):
        return None
    r, B, t = g.r, g.tn(T, True), g.new_class()
    x = g.name(c)
    g.count += 2
    if g.chance(0.5):
        b = g.box()
        t.sup = b.path + "<%s>" % B
        t.members.append("public %s(%s value) {\nsuper(value);\nzz.P.enter(%d);\n}" % (t.name, g.tn(T), g.number()))
        k = Context(t, True, [("super.get()", T, True)], [], [], False)
        e = g.gen(k, T, d)
        t.members.append("@Override\npublic %s get() { zz.P.enter(%d);\n%sreturn %s;\n}" % (B, g.number(), "".join(y + "\n" for y in k.out), g.mark(e, T)))
        c.out.append("%s %s = new %s(%s);" % (r.choice([t.path, b.path + "<%s>" % B]), x, t.path, g.gen(c, T, d)))
        if g.chance(0.4):
            g.stmt(c, "%s.set(%s)" % (x, g.gen(c, T, d)))
        return "%s.%s" % (x, r.choice(["get()", "get()", "value"]))
    i = g.new_class(kind="interface")
    i.params = "<A, R>"
    m = g.mname(i)
    i.members.append("R %s(A a);" % m)
    A = g.T()
    if g.chance(0.4):
        n = g.mname(i)
        i.members.append("default R %s(A a, boolean again) { zz.P.enter(%d);\nreturn %s ? %s(a) : %s(a);\n}" % (n, g.number(), g.mark("again", "boolean"), m, m))
    else:
        n = None
    t.impls.append("%s<%s, %s>" % (i.path, g.tn(A, True), B))
    t.names.add(m)
    k = Context(t, True, [("a", A, True)], [], ["a"], False)
    e = g.gen(k, T, d)
    t.members.append("@Override\npublic %s %s(%s a) { zz.P.enter(%d);\n%sreturn %s;\n}" % (B, m, g.tn(A, True), g.number(), "".join(y + "\n" for y in k.out), g.mark(e, T)))
    c.out.append("%s<%s, %s> %s = %s;" % (i.path, g.tn(A, True), B, x, "new %s()" % t.path if g.chance(0.6) else "%s ? new %s() : %s" % (g.atom(g.cond(c, d)), t.path, g.lambda_of(c, [A], T, d))))
    return "%s.%s(%s%s)" % (x, n or m, g.gen(c, A, d), ", " + g.leaf(c, "boolean") if n else "")


@production(1)
def views(g, c, T, d):
    """The content of a collection changes through a view, an entry or an iterator of it."""
    if not scalar(T):
        return None
    r, B = g.r, g.tn(T, True)
    x, y = g.name(c), g.name(c)
    if g.chance(0.5):
        c.out.append('Map<String, %s> %s = new TreeMap<>(Map.of("a", %s, "b", %s));' % (B, x, g.gen(c, T, d), g.gen(c, T, d)))
        k = c.block()
        way = r.random()
        if way < 0.4:
            c.out.append("for (Map.Entry<String, %s> %s : %s.entrySet()) {\nzz.P.step();" % (B, y, x))
            k.vars.append((y + ".getValue()", T, True))
            c.out.append("%s.setValue(%s);\n}" % (y, g.gen(k, T, d)))
        elif way < 0.7:
            g.stmt(c, '%s.%s' % (x, r.choice(['keySet().remove(%s)' % g.mark('"a"', "String"), 'entrySet().removeIf(%s -> %s.getKey().equals(%s))' % (y, y, g.mark('"a"', "String"))])), 0.5)
        else:
            f = c.code(False)
            z = g.name(f)
            f.vars.append((z, T, True))
            g.stmt(c, "%s.values().removeIf(%s -> %s)" % (x, z, g.gen(f, "boolean", d)), 0.5)
        return '%s.getOrDefault("a", %s)' % (x, g.leaf(c, T))
    c.out.append("List<%s> %s = new ArrayList<>(List.of(%s, %s, %s));" % (B, x, g.gen(c, T, d), g.leaf(c, T), g.leaf(c, T)))
    way = r.random()
    if way < 0.3:
        k = c.block()
        c.out.append("for (ListIterator<%s> %s = %s.listIterator(); %s.hasNext(); ) {\nzz.P.step();" % (B, y, x, y))
        z = g.local(k, T, y + ".next()")
        c.out.append("if (%s) {\n%s.set(%s);\n}\n}" % (g.leaf(k, "boolean"), y, g.gen(k.block(), T, 0)))
    elif way < 0.55:
        c.out.append("Iterator<%s> %s = %s.iterator();\n%s.next();\nif (%s) {\n%s.remove();\n}" % (B, y, x, y, g.cond(c, d), y))
    elif way < 0.75:
        g.stmt(c, "%s.subList(0, %s).clear()" % (x, g.mark("1", "int")), 0.5)
    else:
        c.out.append("List<%s> %s = %s.subList(0, 2);" % (B, y, x))
        g.stmt(c, "%s.set(0, %s)" % (y, g.gen(c, T, d)))
    return r.choice(["%s.get(0)", "%s.get(%s.size() - 1)" % (x, x) + "%.0s"]) % x


@production(1)
def arrays(g, c, T, d):
    """Copies, an index that is data, arraycopy, setAll, an assignment inside an index."""
    if not scalar(T):
        return None
    r, B = g.r, g.tn(T)
    x, y = g.name(c), g.name(c)
    c.out.append("%s[] %s = {%s, %s, %s};" % (B, x, g.gen(c, T, d), g.leaf(c, T), g.leaf(c, T)))
    way = r.random()
    if way < 0.25:
        c.out.append("%s[] %s = %s;" % (B, y, r.choice(["%s.clone()", "Arrays.copyOf(%s, 3)", "Arrays.copyOfRange(%s, 0, 3)"]) % x))
        g.stmt(c, "%s[%s] = %s" % (y, r.choice("01"), g.gen(c, T, d)))
        return "%s[%s]" % (y, r.choice("012"))
    if way < 0.45:
        c.out.append("%s[] %s = new %s[3];" % (B, y, B))
        g.stmt(c, "System.arraycopy(%s, 0, %s, %s, 2)" % (x, y, g.mark("1", "int")), 0)
        return "%s[%s]" % (y, r.choice("12"))
    if way < 0.6 and T in ("int", "String"):
        k = c.code(False)
        z = g.name(k)
        k.vars.append((z, "int", True))
        g.stmt(c, "Arrays.setAll(%s, %s -> %s)" % (x, z, g.gen(k, T, d)))
        return "%s[%s]" % (x, r.choice("012"))
    if way < 0.8:
        i = g.local(c, "int", "0", final=False)
        c.out.append("%s[%s++] = %s;" % (x, i, g.gen(c, T, d)))
        c.out.append("%s[%s] = %s;" % (x, i, g.gen(c, T, d)))
        return "%s[%s]" % (x, r.choice(["0", "1", i]))
    return "%s[(%s & 1) + %s]" % (x, g.atom(g.gen(c, "int", d)), g.mark("1", "int"))


@production(1, expr=True)
def functions(g, c, T, d):
    """andThen, compose, negate, flatMap, filter, or, groupingBy, thenComparing."""
    if not scalar(T):
        return None
    r, A = g.r, g.T()
    B, C = g.tn(A, True), g.tn(T, True)
    f = lambda P, R: g.lambda_of(c, [P], R, 1 if d > 0 else 0)
    way = r.randint(0, 7)
    a = g.gen(c, A, d)
    if way == 0:
        return "((Function<%s, %s>) %s).andThen(%s).apply(%s)" % (B, C, f(A, T), f(T, T), a)
    if way == 1:
        return "((Function<%s, %s>) %s).compose((Function<%s, %s>) %s).apply(%s)" % (C, C, f(T, T), B, C, f(A, T), a)
    if way == 2:
        return g.convert(c, "((Predicate<%s>) %s).%s.test(%s)" % (B, f(A, "boolean"), r.choice(["negate()", "and(v -> true)", "or(v -> false)"]), a), "boolean", T)
    if way == 3:
        return "Optional.of(%s).flatMap(v -> Optional.of(%s)).get()" % (a, g.gen(c.code(False), T, d))
    if way == 4:
        return "Optional.of(%s).filter(%s).%s" % (g.gen(c, T, d), f(T, "boolean"), r.choice(["orElse(%s)" % g.leaf(c, T), "or(() -> Optional.of(%s)).get()" % g.leaf(c.code(False), T), "isPresent() ? %s : %s" % (g.leaf(c, T), g.leaf(c, T))]))
    if way == 5 and A not in ("double", "char"):
        k = c.code(False)
        v = "v%d" % g.number()
        k.vars.append((v, A, True))
        return "Stream.of(%s, %s).collect(Collectors.groupingBy(%s -> %s)).size() > %s ? %s : %s" % (a, g.leaf(c, A), v, g.gen(k, "boolean", d), g.mark("1", "int"), g.gen(c, T, d), g.leaf(c, T))
    if way == 6:
        return "((BiFunction<%s, %s, %s>) %s).apply(%s, %s)" % (B, C, C, g.lambda_of(c, [A, T], T, 1 if d > 0 else 0), a, g.gen(c, T, d))
    return "((Function<%s, Function<%s, %s>>) %s).apply(%s).apply(%s)" % (B, C, C, g.lambda_of(c, [A], ("fun", T, T), 1), a, g.gen(c, T, d))


@production(0.8)
def constants(g, c, T, d):
    """A constant of an interface, a static method of an interface, a private one behind it."""
    if g.full() or not scalar(T):
        return None
    t = g.new_class(kind="interface")
    x, y = g.mname(t), g.mname(t)
    name = g.r.choice(["LIMIT", "BASE_VALUE", "START"])
    g.count += 2
    k = Context(t, True, [], None, [], False)
    t.members.append("%s %s = zz.P.init(%d, %s);" % (g.tn(T), name, g.number(), g.gen(k, T, d)))
    g.define(t, y, [], T, True, lambda m: g.combine(T, name, g.gen(m, T, d)), mods="private ")
    g.define(t, x, [("a", T)], T, True, lambda m: g.combine(T, "a", y + "()"))
    return g.r.choice(["%s.%s" % (t.path, name), "%s.%s(%s)" % (t.path, x, g.gen(c, T, d))])


@production(0.8)
def chained(g, c, T, d):
    """a = b = value; while ((x = next()) ...); if-else-if; a value that a loop condition assigns."""
    if not scalar(T):
        return None
    r = g.r
    a = g.local(c, T, g.leaf(c, T), final=False)
    if g.chance(0.4):
        b = g.local(c, T, g.leaf(c, T), final=False)
        c.out.append("%s = %s = %s;" % (a, b, g.gen(c, T, d)))
        return r.choice([a, b])
    if T == "int" and g.chance(0.5) and not g.full():
        n = g.local(c, "int", g.mark("5", "int"), final=False)
        b = c.block()
        c.out.append("while ((%s = %s - 2) > 0) {\nzz.P.step();" % (n, n))
        c.out.append("%s = %s;\n}" % (a, g.combine(T, a, g.gen(b, T, d))))
        return g.combine(T, a, n)
    v = g.gen(c, "int", d)
    n = g.local(c, "int", v)
    for i, w in enumerate(r.sample(["%s < 2", "%s == 5", "%s > 9", "(%s & 1) == 0"], 3)):
        k = c.block()
        c.out.append(("" if i == 0 else "} else ") + "if (%s) {" % (w % n))
        c.out.append("%s = %s;" % (a, g.gen(k, T, d if i < 2 else 0)))
    c.out.append("}")
    return a


@production(0.8)
def rethrow(g, c, T, d):
    """An exception caught and thrown again, thrown by an overridden getMessage, or one that leaves a loop."""
    if g.full() or not scalar(T):
        return None
    r, t = g.r, g.new_class()
    t.sup, t.thrown = "RuntimeException", True
    g.classes.remove(t)
    g.extra.append(t)
    k = Context(t, True, [], None, [], False)
    g.count += 1
    t.members += ["@Override\npublic String getMessage() { zz.P.enter(%d);\nreturn %s;\n}" % (g.number(), g.gen(k, "String", d))]
    x = g.local(c, T, g.leaf(c, T), final=False)
    b = c.block()
    c.out.append("try {\nfor (int i%d = 0; i%d < 3; i%d++) {\nzz.P.step();\ntry {" % ((g.k,) * 3))
    i = "i%d" % g.k
    b.vars.append((i, "int", False))
    c.out.append("if (%s) {\nthrow new %s();\n}" % (g.cond(b, d), t.path))
    c.out.append("%s = %s;" % (x, g.combine(T, x, g.gen(b, T, d))))
    e = g.name(c, ["e", "failure", "wrong"])
    c.out.append("} catch (%s %s) {" % (t.path, e))
    c.out.append("if (%s > %s) {\nthrow %s;\n}\n}\n}" % (i, g.mark("1", "int"), e))
    f = g.name(c, ["e", "failure", "last"])
    c.out.append("} catch (RuntimeException %s) {" % f)
    m = c.block()
    c.out.append("%s = %s;\n}" % (x, g.combine(T, x, g.convert(m, f + ".getMessage()", "String", T) or g.leaf(m, T))))
    return x


@production(0.7, expr=True)
def formatter(g, c, T, d):
    """static String text(String pattern, Object... parts)"""
    if g.full() or T != "String":
        return None
    t = g.host(c)
    x = g.mname(t)
    g.count += 1
    a, b = g.T(), g.T()
    t.members.append("public static String %s(String pattern, Object... parts) { zz.P.enter(%d);\n%s\n}" % (x, g.number(), g.r.choice([
        "return %s;" % g.mark("String.format(pattern, parts)", "String"),
        "StringBuilder out = new StringBuilder(pattern);\nfor (Object part : parts) {\nzz.P.step();\nout.append(part);\n}\nreturn out.toString();",
        "return pattern + (%s ? parts[0] : parts[1]);" % g.mark("true", "boolean")])))
    return '%s.%s("%%s-%%s", %s, %s)' % (t.path, x, g.gen(c, a, d), g.gen(c, b, d))


@production(0.7)
def counters(g, c, T, d):
    """AtomicInteger and StringBuilder with chained calls, changed inside a lambda or a helper."""
    r = g.r
    x = g.name(c)
    if T == "int":
        c.out.append("AtomicInteger %s = new AtomicInteger(%s);" % (x, g.gen(c, "int", d)))
        k = c.code(False)
        code = r.choice(["%s.incrementAndGet()", "%s.addAndGet(%s)" % ("%s", g.gen(k, "int", d)), "%s.getAndAdd(%s)" % ("%s", g.gen(k, "int", d)), "%s.compareAndSet(%s, %s)" % ("%s", g.leaf(k, "int"), g.gen(k, "int", d)),
                         "%s.accumulateAndGet(%s, (one, two) -> one * 2 + two)" % ("%s", g.gen(k, "int", d))]).replace("%s", x, 1)
        c.out.append(r.choice(["%s;", "((Runnable) () -> %s).run();", "Stream.of(1, 2).forEach(v -> %s);", "if (%s) {\n%%s;\n}" % g.cond(c, d)]) % code)
        return x + ".get()"
    if T == "String":
        c.out.append("StringBuilder %s = new StringBuilder();" % x)
        c.out.append("%s.append(%s).append(%s)%s;" % (x, g.gen(c, g.T(), d), g.gen(c, "String", d), r.choice(["", ".append('x')", ".reverse()", ".insert(0, %s)" % g.gen(c, "int", d)])))
        if g.chance(0.4):
            c.out.append(r.choice(["%s.setLength(%s);" % (x, g.mark("1", "int")), "%s.setCharAt(0, %s);" % (x, g.gen(c, "char", d)), "%s.deleteCharAt(0);" % x, "%s.replace(0, 1, %s);" % (x, g.gen(c, "String", d))]))
        return x + ".toString()"
    return None


@production(0.8)
def nested_types(g, c, T, d):
    """A record, an enum or an interface declared inside a method."""
    if not scalar(T) or g.full():
        return None
    r, F, n = g.r, g.T(), g.number()
    x = g.name(c)
    way = r.random()
    k = Context(c.cls, True, [("part", F, True)], [], ["part"], False)
    if way < 0.5:
        g.count += 1
        e = g.gen(k, T, d)
        c.out.append("record Pair%d(%s part, int rest) {\npublic %s get() { zz.P.enter(%d);\n%sreturn %s;\n}\n}" % (n, g.tn(F), g.tn(T), g.number(), "".join(y + "\n" for y in k.out), g.mark(e, T)))
        c.out.append("Pair%d %s = new Pair%d(%s, 1);" % (n, x, n, g.gen(c, F, d)))
        return x + ".get()"
    if way < 0.75:
        c.out.append("enum Kind%d {\nON, OFF\n}" % n)
        c.out.append("Kind%d %s = %s ? Kind%d.ON : Kind%d.OFF;" % (n, x, g.atom(g.cond(c, d)), n, n))
        if g.chance(0.5):
            y = g.name(c)
            c.out += ["%s %s;" % (g.tn(T), y), "switch (%s) {\ncase ON:" % x]
            b = c.block()
            c.out += ["%s = %s;\nbreak;" % (y, g.gen(b, T, d)), "default:"]
            b = c.block()
            c.out += ["%s = %s;\n}" % (y, g.gen(b, T, d))]
            return y
        return "%s == Kind%d.ON ? %s : %s" % (x, n, g.gen(c, T, d), g.leaf(c, T))
    c.out.append("interface Source%d {\n%s get(%s part);\n}" % (n, g.tn(T), g.tn(F)))
    c.out.append("Source%d %s = %s;" % (n, x, g.lambda_of(c, [F], T, d)))
    return "%s.get(%s)" % (x, g.gen(c, F, d))


@production(1.2)
def contracts(g, c, T, d):
    """A class with contracts of the library: Serializable with its private hooks, Comparable, Iterator. The object is made, but often nobody serializes, compares or
    iterates it, so the methods of the contract do not run."""
    if g.full() or not scalar(T):
        return None
    r, B, W = g.r, g.tn(T, True), g.tn(T)
    outer = g.chance(0.4)
    up = g.new_class() if outer else None                     # its constructor runs again when the object is read; made first: a parent cannot stand inside its child
    t = g.new_class()
    K = t.path
    has = [x for x in ("Serializable", "Comparable", "Iterator") if g.chance(0.6)] or ["Serializable"]
    enter = lambda: "zz.P.enter(%d);" % g.number()
    k = lambda *vs: Context(t, True, [("part", T, True)] + list(vs), None, ["part"] + [v[0] for v in vs], False)
    g.count += 4
    if outer:
        up.members += ["protected %s base;" % W, "public %s() { %s\nbase = %s;\n}" % (up.name, enter(), g.gen(Context(up, True, [], None, [], False), T, d))]
        t.sup, t.up = up.path, up
    whole = "Externalizable" if "Serializable" in has and g.chance(0.25) else "Serializable"
    t.impls += [{"Serializable": whole, "Comparable": "Comparable<%s>" % K, "Iterator": "Iterator<%s>" % B}[x] for x in has]
    t.members += ["public %s part;" % W, "private int at;", "public %s(%s part) { %s\nthis.part = %s;\n}" % (t.name, W, enter(), g.mark("part", T))]
    if whole == "Externalizable":
        write = {"int": "Int", "long": "Long", "boolean": "Boolean", "char": "Char", "double": "Double", "String": "UTF"}[T]
        t.members += ["public %s() { %s\n}" % (t.name, enter()),
                      "@Override\npublic void writeExternal(ObjectOutput out) throws IOException { %s\nout.write%s(%s);\n}" % (enter(), write, g.gen(k(), T, d)),
                      "@Override\npublic void readExternal(ObjectInput in) throws IOException { %s\npart = %s;\n}" % (enter(), g.mark("in.read%s()" % write, T))]
    elif "Serializable" in has:
        hooks = ["private void writeObject(ObjectOutputStream out) throws IOException { %s\nout.defaultWriteObject();\nout.writeInt(%s);\n}" % (enter(), g.gen(k(), "int", d)),
                 "private void readObject(ObjectInputStream in) throws IOException, ClassNotFoundException { %s\nin.defaultReadObject();\nint more = in.readInt();\npart = %s;\n}" % (
                     enter(), g.combine(T, "part", g.convert(k(), "more", "int", T) or g.leaf(k(), T)))]
        t.members += hooks if g.chance(0.6) else []
        if g.chance(0.4):
            t.members.append("%sObject readResolve() { %s\npart = %s;\nreturn this;\n}" % (r.choice(["private ", "protected ", ""]), enter(), g.gen(k(), T, d)))
        if g.chance(0.25):
            t.members.append("%sObject writeReplace() { %s\nif (zz.P.on(%d)) part = %s;\nreturn this;\n}" % (r.choice(["private ", ""]), enter(), g.number(), g.gen(k(), T, 0)))
    if "Comparable" in has:
        order = {"boolean": "Boolean", "int": "Integer", "long": "Long", "double": "Double", "char": "Character"}.get(T)
        order = "%s.compare(part, other.part)" % order if order else "part.compareTo(other.part)"
        t.members.append("@Override\npublic int compareTo(%s other) { %s\nreturn %s;\n}" % (K, enter(), g.mark("rank(%s)" % order if g.chance(0.5) else order, "int")))
        t.members.append("private int rank(int found) { %s\nreturn %s;\n}" % (enter(), g.mark("found", "int")))
    if "Iterator" in has:
        t.members += ["@Override\npublic boolean hasNext() { %s\nreturn at < %s;\n}" % (enter(), g.mark("2", "int")),
                      "@Override\npublic %s next() { %s\nat++;\nreturn step();\n}" % (B, enter()),
                      "%s%s step() { %s\nreturn %s;\n}" % (r.choice(["private ", ""]), W, enter(), g.mark("at > 1 ? %s : part" % g.leaf(k(), T), T))]
    x = g.name(c)
    c.out.append("%s %s = new %s(%s);" % (r.choice([K, K, "var"]), x, K, g.gen(c, T, d)))
    if g.chance(0.3):                                          # one more object that only stands in a collection
        y = g.name(c)
        c.out.append("List<%s> %s = new ArrayList<>(List.of(%s, new %s(%s)));" % (r.choice([K, "Object"]), y, x, K, g.leaf(c, T)))
    if "Serializable" in has and g.chance(0.35):
        x = g.local(c, ("o", t), "(%s) %s.copy(%s)" % (K, g.copier(), x))
    if "Comparable" in has and g.chance(0.35):
        y = "new %s(%s)" % (K, g.gen(c, T, d))
        return r.choice(["Collections.max(List.of(%s, %s)).part", "new java.util.TreeSet<>(List.of(%s, %s)).first().part", "Stream.of(%s, %s).sorted().findFirst().get().part"]) % (x, y)
    if "Iterator" in has and g.chance(0.4):
        out = g.local(c, T, g.leaf(c, T), final=False)
        c.out.append("while (%s.hasNext()) {\nzz.P.step();\n%s = %s;\n}" % (x, out, g.combine(T, out, "%s.next()" % x)))
        return out
    return r.choice(["%s.part", "%s.base"] if outer else ["%s.part"]) % x


@production(0.8)
def asserted(g, c, T, d):
    """assert condition : message, with assertions switched on."""
    if not scalar(T):
        return None
    x = g.local(c, T, g.leaf(c, T), final=False)
    c.out.append("try {")
    k = c.block()
    c.out.append("assert %s : %s;" % (g.atom(g.cond(k, d)), g.gen(k, "String", d)))
    c.out.append("%s = %s;" % (x, g.gen(k, T, d)))
    e = g.name(c, ["e", "failure", "wrong"])
    c.out.append("} catch (AssertionError %s) {" % e)
    k = c.block()
    c.out.append("%s = %s;\n}" % (x, g.combine(T, x, g.convert(k, e + ".getMessage()", "String", T) or g.leaf(k, T))))
    return x


@production(1)
def sealed_shape(g, c, T, d):
    """A sealed interface with records, taken apart by patterns inside patterns with guards."""
    if g.full() or not scalar(T):
        return None
    r, F, H = g.r, g.T(), g.T()
    t = g.new_class(kind="interface")
    n = g.number()
    A, B, C = "Leaf%d" % n, "Pair%d" % n, "Other%d" % n
    t.permits = [1]
    P = t.path
    compact = "public %s { zz.P.enter(%d);\npart = %s;\n}\n" % (A, g.number(), g.mark(g.combine(F, "part", g.literal(F)), F)) if g.chance(0.4) else ""
    own = "public %s part() { zz.P.enter(%d);\nreturn %s;\n}\n" % (g.tn(F), g.number(), g.mark("part", F)) if g.chance(0.4) else ""
    g.count += bool(compact) + bool(own)
    t.members += ["record %s(%s part) implements %s {\n%s%s}" % (A, g.tn(F), P, compact, own), "record %s(%s one, %s two) implements %s {\n}" % (B, P, g.tn(H), P),
                  "record %s(%s part) implements %s {\n}" % (C, g.tn(H), P)]
    leaf = "new %s.%s(%s)" % (P, A, g.gen(c, F, d))
    inner = leaf if g.chance(0.6) else "new %s.%s(%s)" % (P, C, g.gen(c, H, 0))
    x = g.name(c)
    c.out.append("%s %s = %s;" % (P, x, r.choice([leaf, "new %s.%s(%s, %s)" % (P, B, inner, g.gen(c, H, d)), "%s ? %s : new %s.%s(%s)" % (g.atom(g.cond(c, d)), leaf, P, C, g.gen(c, H, 0))])))
    u, v, w, z = ["q%d" % g.number() for _ in range(4)]
    k = Context(c.cls, c.static, [y for y in c.vars if y[2]], None, c.taken, c.this, 0, True)
    ka, kb, kc = k.block(), k.block(), k.block()
    ka.vars.append((u, F, True))
    kb.vars += [(v, F, True), (w, H, True)]
    kc.vars.append((z + ".part()", H, True))
    word = r.choice(["var", g.tn(F)])
    for y in (A, B, C):
        g.places[y] = (t.top.package, P)
    Q = P + "." if g.chance(0.1) and "G1" not in g.off else ""
    guard = g.gen(ka, "boolean", d)
    guard = "" if plain(guard) in ("true", "false", "!true", "!false") or not re.search(r"\bq\d|[a-z]\w*\.", plain(guard)) else guard
    arms = ["case %s%s(%s %s) when %s -> %s;" % (Q, A, word, u, guard, g.gen(ka, T, d)) if guard else "",
            "case %s%s(%s%s(var %s), %s %s) -> %s;" % (Q, B, Q, A, v, g.tn(H), w, g.gen(kb, T, d)),
            "case %s.%s %s -> %s;" % (P, C, z, g.gen(kc, T, d))]
    if g.chance(0.5):
        arms.append("case %s.%s %sx -> %s;" % (P, A, z, g.convert(k, z + "x.part()", F, T) or g.leaf(k, T)))
    if g.chance(0.4):
        return "%s instanceof %s%s(%s %s) && %s ? %s : %s" % (x, Q, A, word, u, g.atom(guard or g.leaf(c, "boolean")), g.gen(ka, T, d), g.leaf(c, T))
    return "switch (%s) {\n%s\ndefault -> %s;\n}" % (x, "\n".join(y for y in arms if y), g.leaf(k, T))


@production(0.8, ("int", "String", "long"), expr=True)
def bounded(g, c, T, d):
    """static <X extends Comparable<X>> X larger(X a, X b), and a parameter with a wildcard."""
    if g.full():
        return None
    t = g.host(c)
    x = g.mname(t)
    g.count += 1
    if g.chance(0.5):
        t.members.append("public static <X extends Comparable<X>> X %s(X a, X b) { zz.P.enter(%d);\nreturn %s > 0 ? a : b;\n}" % (x, g.number(), g.mark("a.compareTo(b)", "int")))
        return "%s.%s(%s, %s)" % (t.path, x, g.gen(c, T, d), g.gen(c, T, d))
    B = g.tn(T, True)
    first = g.gen(Context(t, True, [("one", T, True)], None, ["one"], False), T, d)
    t.members.append("public static %s %s(List<? extends %s> from, List<? super %s> to) { zz.P.enter(%d);\n%s one = from.get(0);\nto.add(%s);\nreturn %s;\n}" % (
        g.tn(T), x, B, B, g.number(), g.tn(T), first, g.mark("from.get(%s)" % g.mark("1", "int"), T)))
    return "%s.%s(List.of(%s, %s), new ArrayList<Object>())" % (t.path, x, g.gen(c, T, d), g.gen(c, T, d))


# ================= wrappers =================
@wrapper(2, local=True)
def w_plain(g, c, h, S, body, d):
    body(c, h)


@wrapper(2, local=True)
def w_if(g, c, h, S, body, d):
    c.out.append("if (%s) {" % g.cond(c, d))
    body(c.block(), h)
    if g.chance(0.4):
        c.out.append("} else {")
        body(c.block(), h) if g.chance(0.6) else c.out.append("zz.P.step();")
    c.out.append("}")


@wrapper(1.5, local=True)
def w_for(g, c, h, S, body, d):
    b = c.block()
    i = g.name(b)
    c.out.append("for (int %s = 0; %s < %s; %s++) {\nzz.P.step();" % (i, i, g.mark(g.r.choice("123"), "int"), i))
    b.vars.append((i, "int", False))
    if g.chance(0.3):
        c.out.append("if (%s) {\n%s;\n}" % (g.cond(b, d), g.r.choice(["break", "continue"])))
    body(b, h)
    c.out.append("}")


@wrapper(1, local=True)
def w_while(g, c, h, S, body, d):
    i = g.name(c)
    c.out.append("int %s = %s;" % (i, g.mark(g.r.choice("012"), "int")))
    c.out.append("while (true) {\nzz.P.step();")
    b = c.block()
    b.vars.append((i, "int", False))
    out = "if (%s++ > %s) {\nbreak;\n}" % (i, g.mark("2", "int"))
    if g.chance(0.5):
        c.out.append(out)
        body(b, h)
    else:
        body(b, h)
        c.out.append(out)
    c.out.append("}")


@wrapper(1, local=True)
def w_switch(g, c, h, S, body, d):
    new = g.chance(0.5)
    c.out.append("switch ((%s) & 1) {" % g.gen(c, "int", d))
    c.out.append("case %s" % g.r.choice("01") + (" -> {" if new else ": {"))
    body(c.block(), h)
    c.out.append("}" if new else "}\nbreak;" if g.chance(0.6) else "}")
    c.out.append("default" + (" -> {" if new else ": {"))
    body(c.block(), h) if g.chance(0.5) else c.out.append("zz.P.step();")
    c.out.append("}\n}")


@wrapper(1, local=True)
def w_finally(g, c, h, S, body, d):
    c.out.append("try {")
    body(c.block(), h) if g.chance(0.4) else c.out.append("zz.P.step();")
    c.out.append("} finally {")
    body(c.block(), h)
    c.out.append("}")


@wrapper(1, local=True)
def w_catch(g, c, h, S, body, d):
    """The change is made only when a call throws, or only when it does not."""
    if g.full():
        return body(c, h)
    t = g.host(c)
    x = g.mname(t)

    def check(k):
        k.out.append("if (%s) {" % g.cond(k, d))
        k.out.append("throw new IllegalStateException(%s);\n}" % g.leaf(k, "String"))
    params, args = g.params_for(c, d, 2)
    g.define(t, x, params, None, True, check)
    c.out.append("try {\n%s.%s(%s);" % (t.path, x, ", ".join(args)))
    after = g.chance(0.4)
    if after:
        body(c.block(), h)
    e = g.name(c, ["e", "failure"])
    c.out.append("} catch (IllegalStateException %s) {" % e)
    if not after or g.chance(0.4):
        b = c.block()
        b.vars.append((e + ".getMessage()", "String", True))
        body(b, h)
    else:
        c.out.append("zz.P.step();")
    c.out.append("}")


@wrapper(0.7, local=True)
def w_labeled(g, c, h, S, body, d):
    label = "part%d" % g.number()
    c.out.append("%s: {" % label)
    b = c.block()
    c.out.append("if (%s) {\nbreak %s;\n}" % (g.cond(b, d), label))
    body(b, h)
    c.out.append("}")


@wrapper(0.5, local=True)
def w_synchronized(g, c, h, S, body, d):
    c.out.append("synchronized (%s) {" % (h if S is not None and not scalar(S) and S[0] in ("list", "map", "sb", "arr") else "Object.class"))
    body(c.block(), h)
    c.out.append("}")


@wrapper(2)
def w_lambda(g, c, h, S, body, d):
    k = c.code()
    r = g.r
    way = r.random()
    if way < 0.35:
        body(k, h)
        x = g.name(c)
        c.out.append("Runnable %s = () -> {\nzz.P.step();\n%s\n};" % (x, "\n".join(k.out)))
        c.out.append("if (%s) {\n%s.run();\n}" % (g.cond(c, d), x) if g.chance(0.4) else x + ".run();")
    elif way < 0.7:
        E = g.T()
        x = g.name(k)
        k.vars.append((x, E, True))
        body(k, h)
        code = "%s -> {\nzz.P.step();\n%s\n}" % (x, "\n".join(k.out))
        c.out.append(r.choice(["List.of(%s).forEach(%s);", "Optional.of(%s).ifPresent(%s);", "Stream.of(%s).forEach(%s);"]) % (g.gen(c, E, d), code))
    else:
        E = g.T()
        x = g.name(k)
        k.vars.append((x, E, True))
        body(k, h)
        code = "%s -> {\nzz.P.step();\n%s\n}" % (x, "\n".join(k.out))
        if g.full() or g.chance(0.4):
            y = g.name(c)
            c.out.append("Consumer<%s> %s = %s;\n%s.accept(%s);" % (g.tn(E, True), y, code, y, g.gen(c, E, d)))
            return
        t = g.host(c)
        m = g.mname(t)
        g.count += 1
        t.members.append("public static void %s(Consumer<%s> code) { zz.P.enter(%d);\nif (%s) {\ncode.accept(%s);\n}\n}" % (
            m, g.tn(E, True), g.number(), g.mark("true", "boolean"), g.leaf(Context(t, True, [], None, [], False), E)))
        c.out.append("%s.%s(%s);" % (t.path, m, code))


@wrapper(1)
def w_anonymous(g, c, h, S, body, d):
    u = Class("", "class", c.cls, "")
    u.local = True
    g.define(u, "run", [], None, False, lambda k: body(k, h), outer=c)
    code = "new Runnable() {\n%s\n}" % u.members[0].text()
    if g.chance(0.5):
        c.out.append(code + ".run();")
    else:
        x = g.name(c)
        c.out.append("Runnable %s = %s;\n%s.run();" % (x, code, x))


@wrapper(2.5)
def w_method(g, c, h, S, body, d):
    """A method gets the object and changes it."""
    if g.full():
        return body(c, h)
    t = g.host(c)
    x = g.mname(t)
    params, args = g.params_for(c, d, 2)
    y = "target"
    early = g.chance(0.3)

    def change(k):
        if early:
            k.out.append("if (%s) {\nreturn;\n}" % g.cond(k, d))
        body(k, y)
    at = g.r.randint(0, len(params))
    params.insert(at, (y, S))
    args.insert(at, h)
    g.define(t, x, params, None, True, change)
    g.stmt(c, "%s.%s(%s)" % (t.path, x, ", ".join(args)))


@wrapper(1)
def w_and(g, c, h, S, body, d):
    """The change is a side effect of a condition."""
    if g.full():
        return body(c, h)
    t = g.host(c)
    x = g.mname(t)

    def change(k):
        body(k, "target")
        return g.leaf(k, "boolean")
    g.define(t, x, [("target", S)], "boolean", True, change)
    way = g.r.random()
    call = "%s.%s(%s)" % (t.path, x, h)
    if way < 0.6:
        g.local(c, "boolean", "%s %s %s" % (g.atom(g.cond(c, d)), g.r.choice(["&&", "||"]), call))
    else:
        g.local(c, "int", "%s ? %s : %s" % (g.atom(g.cond(c, d)), "(%s ? 1 : 2)" % call, "3"))


@wrapper(1)
def w_recursion(g, c, h, S, body, d):
    if g.full():
        return body(c, h)
    t = g.host(c)
    x = g.mname(t)

    def change(k):
        k.out.append("if (depth <= %s) {\nreturn;\n}" % g.mark("0", "int"))
        first = g.chance(0.5)
        if first:
            k.out.append("%s(depth - 1, target);" % x)
        body(k, "target")
        if not first:
            k.out.append("%s(depth - 1, target);" % x)
    g.define(t, x, [("depth", "int"), ("target", S)], None, True, change)
    c.out.append("%s.%s(%s, %s);" % (t.path, x, g.mark(g.r.choice("12"), "int"), h))


@wrapper(1.2)
def w_task(g, c, h, S, body, d):
    """An object of a class keeps the target and changes it when somebody runs it."""
    if g.full():
        return body(c, h)
    t = g.new_class()
    t.impls.append("Runnable")
    t.names |= {"run", "target"}
    n = g.number()
    g.count += 1
    t.members += ["private final %s target;" % g.tn(S), "public %s(%s target) { zz.P.enter(%d);\nthis.target = target;\n}" % (t.name, g.tn(S), n)]
    g.define(t, "run", [], None, False, lambda k: body(k, "target"), mods="@Override\npublic ")
    way = g.r.random()
    new = "new %s(%s)" % (t.path, h)
    if way < 0.35:
        c.out.append(new + ".run();")
    elif way < 0.65:
        x = g.name(c)
        c.out.append("Runnable %s = %s;\nif (%s) {\n%s.run();\n}" % (x, new, g.cond(c, d), x))
    elif way < 0.85:
        x, y = g.name(c), g.name(c)
        c.out.append("List<Runnable> %s = new ArrayList<>();\n%s.add(%s);\nfor (Runnable %s : %s) {\nzz.P.step();\n%s.run();\n}" % (x, x, new, y, x, y))
    else:
        c.out.append("CompletableFuture.runAsync(%s, Runnable::run).join();" % new)


@wrapper(0.8, tag="B12")
def w_reference(g, c, h, S, body, d):
    if g.full() or scalar(S):
        return body(c, h)
    t = g.host(c)
    x = g.mname(t)
    g.define(t, x, [("target", S)], None, True, lambda k: body(k, "target"))
    y = g.name(c)
    c.out.append("Consumer<%s> %s = %s::%s;\n%s.accept(%s);" % (g.tn(S, True), y, t.path, x, y, h))


@production(1)
def interface_chain(g, c, T, d):
    """interface A { T x(); }   interface B extends A { default R y() }   class C implements B"""
    if g.full() or not scalar(T):
        return None
    r, F = g.r, g.T()
    a, b = g.new_class(kind="interface"), g.new_class(kind="interface")
    u = g.new_class()
    x = g.mname(a)
    b.names.add(x)
    y = g.mname(b)
    a.members.append("%s %s();" % (g.tn(F), x))
    b.impls.append(a.path)
    u.impls.append(b.path)
    u.names |= {x, y, "own"}
    base = lambda k: g.convert(k, x + "()", F, T) or g.leaf(k, T)
    g.define(b, y, [], T, False, lambda k: g.combine(T, base(k), g.leaf(k, T)) if g.chance(0.5) else base(k), mods="public default " if g.chance(0.5) else "default ")
    g.count += 1
    u.members += ["private final %s own;" % g.tn(F), "public %s(%s own) { zz.P.enter(%d);\nthis.own = %s;\n}" % (u.name, g.tn(F), g.number(), g.mark("own", F))]
    g.define(u, x, [], F, False, lambda k: "own" if g.chance(0.6) else g.combine(F, "own", g.leaf(k, F)), mods="@Override\npublic ")
    if g.chance(0.3):
        g.define(u, y, [], T, False, lambda k: b.path + ".super." + y + "()", mods="@Override\npublic ")
    v = g.name(c)
    c.out.append("%s %s = new %s(%s);" % (r.choice([b.path, b.path, u.path, "var"]), v, u.path, g.gen(c, F, d)))
    if g.chance(0.4):
        w = g.name(c)
        c.out.append("%s %s = %s;" % (a.path, w, v))
        return g.convert(c, "%s.%s()" % (w, x), F, T) or "%s.%s()" % (v, y)
    return "%s.%s()" % (v, y)


@production(1.2)
def common_type(g, c, T, d):
    """The receiver is one of two classes with one supertype, and nothing names the supertype."""
    if g.full():
        return None
    r = g.r
    t = g.family(T)
    if t.local:
        return None
    op = next(o for o in t.ops if o[2] == T)
    u, w = g.implement(t, 0), g.implement(t, 0)
    a, b = g.object(c, u, d), g.object(c, w, 0)
    call = "%s(%s)" % (op[0], ", ".join(g.gen(c, p, 0) for p in op[1]))
    way = r.random()
    if way < 0.35:
        return "(%s ? %s : %s).%s" % (g.atom(g.cond(c, d)), a, b, call)
    x = g.name(c)
    if way < 0.6:
        c.out.append("var %s = %s ? %s : %s;" % (x, g.atom(g.cond(c, d)), a, b))
        return "%s.%s" % (x, call)
    if way < 0.8:
        c.out.append("var %s = List.of(%s, %s);" % (x, a, b))
        return "%s.get(%s).%s" % (x, g.mark(r.choice("01"), "int"), call)
    return "Stream.of(%s, %s).map(%s -> %s.%s).reduce((first, last) -> %s).get()" % (a, b, x, x, "%s(%s)" % (op[0], ", ".join(g.mark(g.literal(p), p) if scalar(p) else g.make(c.code(False), p, 0) for p in op[1])), r.choice(["first", "last"]))


@production(0.7)
def endless_loop(g, c, T, d):
    if not scalar(T):
        return None
    x, i = g.local(c, T, g.gen(c, T, d), final=False), g.name(c)
    c.out.append("int %s = 0;\nfor (;;) {\nzz.P.step();" % i)
    b = c.block()
    b.vars.append((i, "int", False))
    stop = "if (%s++ >= %s) {\nbreak;\n}" % (i, g.mark(g.r.choice("123"), "int"))
    step = "%s = %s;" % (x, g.combine(T, x, g.gen(b, T, d)))
    c.out += [stop, step] if g.chance(0.5) else [step, stop]
    c.out.append("}")
    return x


@production(0.7)
def closed_variable(g, c, T, d):
    """try (x) with a variable or a field that exists already; close() changes what is read later."""
    if g.full() or not scalar(T):
        return None
    t = g.new_class()
    t.impls.append("AutoCloseable")
    t.names |= {"close", "kept"}
    g.count += 2
    t.members += ["public %s[] kept;" % g.tn(T), "public %s(%s[] kept) { zz.P.enter(%d);\nthis.kept = kept;\n}" % (t.name, g.tn(T), g.number()),
                  "@Override\npublic void close() { zz.P.enter(%d);\nkept[0] = %s;\n}" % (g.number(), g.combine(T, "kept[0]", g.leaf(Context(t, True, [], None, [], False), T)))]
    cells, x = g.local(c, ("arr", T), "new %s[] {%s, %s}" % (g.tn(T), g.gen(c, T, d), g.leaf(c, T))), g.name(c)
    c.out.append("%s %s = new %s(%s);\ntry (%s) {" % (g.r.choice([t.path, "var"]), x, t.path, cells, x))
    c.out.append("%s[0] = %s;\n}" % (cells, g.gen(c.block(), T, d)) if g.chance(0.6) else "zz.P.step();\n}")
    return "%s[0]" % cells if g.chance(0.6) else "%s.kept[0]" % x


@production(0.7)
def inner_of_an_object(g, c, T, d):
    """outer.new Inner()"""
    if g.full() or not scalar(T):
        return None
    t = g.new_class()
    t.names |= {"own", "Inner", "read"}
    if t.outer is not None:
        t.top.names.add("Inner")
    g.count += 3
    t.members += ["private %s own;" % g.tn(T), "public %s(%s own) { zz.P.enter(%d);\nthis.own = %s;\n}" % (t.name, g.tn(T), g.number(), g.mark("own", T)),
                  "public class Inner {\nprivate final %s more;\npublic Inner(%s more) { zz.P.enter(%d);\nthis.more = more;\n}\npublic %s read() { zz.P.enter(%d);\nreturn %s;\n}\n}" % (
                      g.tn(T), g.tn(T), g.number(), g.tn(T), g.number(), g.combine(T, g.r.choice(["own", t.name + ".this.own"]), "more"))]
    x = g.name(c)
    c.out.append("%s %s = new %s(%s);" % (t.path, x, t.path, g.gen(c, T, d)))
    e = "%s.new Inner(%s)" % (x, g.gen(c, T, 0))
    if g.chance(0.5):
        y = g.name(c)
        c.out.append("%s %s = %s;" % (g.r.choice(["var", t.path + ".Inner"]), y, e))
        return y + ".read()"
    return e + ".read()"


@production(0.6, tag="reflection")
def reflected(g, c, T, d):
    """A method or a class is found by its name."""
    if g.full() or not scalar(T):
        return None
    t = g.host(c)
    top = t
    while top is not None:                                   # reflection sees public classes only
        if top.local or top.kind not in ("class", "interface"):
            return None
        top = top.outer
    F = g.T()
    x = g.mname(t)
    g.define(t, x, [("with", F)], T, True, lambda k: g.gen(k, T, d))
    v, e = g.name(c), g.name(c, ["e", "failure"])
    found = "%s.class" % t.path if g.chance(0.6) else 'Class.forName("%s.%s")' % (t.top.package, t.path.replace(".", "$"))
    c.out.append("%s %s;\ntry {\n%s = (%s) %s.getMethod(\"%s\", %s.class).invoke(null, %s);\n} catch (ReflectiveOperationException %s) {\nthrow new IllegalStateException(%s);\n}" % (
        g.tn(T), v, v, g.tn(T, True), found, x, g.tn(F), g.gen(c.code(False), F, 0), e, e))
    return v


CHAINS = """{l}.remove(0)|{l}.getFirst()|{l}.removeLast()|{l}.iterator().next()|{l}.listIterator().next()|{l}.subList(0, 1).get(0)|new ArrayDeque<>({l}).poll()
new ArrayDeque<>({l}).pop()|new ArrayDeque<>({l}).peekLast()|new LinkedList<>({l}).pollLast()|new LinkedList<>({l}).element()|{l}.stream().skip(1).findFirst().get()
{l}.stream().limit(1).toList().get(0)|{l}.stream().collect(Collectors.toList()).get(0)|{l}.stream().reduce((p, q) -> q).get()|{l}.stream().reduce({a}, (p, q) -> q)
Collections.unmodifiableList({l}).get(0)|Arrays.asList({a}, {b}).get(1)|{l}.toArray(new {E}[0])[0]|{l}.stream().toArray({E}[]::new)[1]|Optional.of({l}.get(0)).orElseThrow()
Optional.of({a}).orElseGet(() -> {b})|Optional.of({a}).or(() -> Optional.of({b})).get()|Optional.ofNullable({a}).filter(p -> true).orElse({b})|Map.of("a", {l}.get(0)).get("a")
new TreeMap<>(Map.of("a", {a})).firstEntry().getValue()|new TreeMap<>(Map.of("a", {a})).lastEntry().getValue()|new HashMap<>(Map.of("a", {a})).getOrDefault("b", {b})
new HashMap<>(Map.of("a", {a})).computeIfAbsent("c", key -> {b})|new HashMap<>(Map.of("a", {a})).merge("a", {b}, (p, q) -> q)|new HashMap<>(Map.of("a", {a})).remove("a")
new HashMap<>(Map.of("a", {a})).entrySet().iterator().next().getValue()|new HashMap<>(Map.of("a", {a})).values().iterator().next()|Map.of("a", {a}).values().stream().findAny().get()
{l}.stream().collect(Collectors.groupingBy(p -> "k")).get("k").get(0)|{l}.stream().collect(Collectors.partitioningBy(p -> true)).get(true).get(1)
{l}.stream().collect(Collectors.toMap(p -> "k", p -> p, (p, q) -> p)).get("k")|{l}.stream().collect(Collectors.collectingAndThen(Collectors.toList(), all -> all.get(0)))
{l}.stream().collect(Collectors.reducing((p, q) -> q)).get()|CompletableFuture.completedFuture({a}).join()|CompletableFuture.supplyAsync(() -> {a}, Runnable::run).join()
new AtomicReference<>({a}).get()|new AtomicReference<>({a}).getAndSet({b})|new AtomicReference<>({a}).updateAndGet(p -> {b})|Objects.requireNonNull({a})|Objects.requireNonNullElse({a}, {b})
List.copyOf({l}).get(0)|Stream.concat({l}.stream(), Stream.of({b})).findFirst().get()|Stream.iterate({a}, p -> {b}).limit(2).findFirst().get()|Stream.generate(() -> {a}).findFirst().get()
{l}.stream().flatMap(p -> Stream.of(p, {b})).findFirst().get()|{l}.stream().map(Function.identity()).findFirst().get()|ThreadLocal.withInitial(() -> {a}).get()|Collections.nCopies(2, {a}).get(0)
Collections.singletonList({a}).get(0)|{l}.reversed().get(0)|{l}.stream().map(p -> new Object[] {p}).map(p -> ({E}) p[0]).findFirst().get()|{l}.stream().peek(p -> { }).sorted((p, q) -> 0).findFirst().get()
Stream.of({l}, {l}).map(p -> p.get(0)).findFirst().get()|Stream.of({l}).flatMap(List::stream).findFirst().get()|{l}.stream().map(Optional::of).findFirst().get().get()
{l}.stream().map(List::of).findFirst().get().get(0)|Map.entry("a", {a}).getValue()|Map.entry({a}, "a").getKey()|new {E}[] {{{a}, {b}}}[1]|(true ? {a} : {b})|({a})
((Supplier<{E}>) () -> {a}).get()|((Function<String, {E}>) p -> {a}).apply("a")|{l}.stream().max((p, q) -> 1).get()|Collections.max({l}, (p, q) -> 1)|{l}.stream().dropWhile(p -> false).findFirst().get()
{l}.stream().mapMulti((p, sink) -> sink.accept(p)).map(p -> ({E}) p).findFirst().get()|new ArrayList<>(new LinkedHashSet<>({l})).get(0)|Stream.<{E}>builder().add({a}).build().findFirst().get()"""


@production(1.6)
def library_chain(g, c, T, d):
    """An object goes through the library, and its method is called on the result without a declared type: the graph has to know what the library returns."""
    if g.full():
        return None
    r = g.r
    t = g.family(T)
    if t.local:
        return None
    op = next(o for o in t.ops if o[2] == T)
    u = g.implement(t, 0)
    E, l, k = r.choice([u.path, t.path]), g.name(c), c.code(False)
    a, b = (g.local(c, ("o", t if E == t.path else u), g.object(c, u, x)) for x in (d, 0))
    chain = r.choice([x for line in CHAINS.split("\n") for x in line.split("|") if "||" not in x])
    if "{l}" in chain:
        c.out.append("List<%s> %s = new ArrayList<>(List.of(%s, %s));" % (E, l, a, b))
    chain = chain.format(l=l, a=a, b=b, E=E)
    if g.chance(0.12):                                         # through a method with a type variable
        w = g.host(c)
        x = g.mname(w)
        w.members.append("public static <Z> Z %s(Z some) { zz.P.enter(%d);\nreturn some;\n}" % (x, g.number()))
        g.count += 1
        chain = "%s.%s(%s)" % (w.path, x, chain)
    args = ", ".join(g.leaf(k, p) if scalar(p) else g.gen(c, p, 0) for p in op[1])
    way = r.random()
    if way < 0.55:
        return "%s.%s(%s)" % (chain, op[0], args)
    x = g.name(c)
    if way < 0.8:
        c.out.append("var %s = %s;" % (x, chain))
        return "%s.%s(%s)" % (x, op[0], args)
    w = g.host(c)                                              # the type of the argument chooses between two methods
    y = g.mname(w)
    e = "one.%s(%s)" % (op[0], ", ".join(g.mark(g.literal(p), p) if scalar(p) else "null" for p in op[1]))
    if not all(map(scalar, op[1])):
        return "%s.%s(%s)" % (chain, op[0], args)
    g.define(w, y, [("one", ("o", t if E == t.path else u))], T, True, lambda k: e)
    g.define(w, y, [("one", "String")], T, True, lambda k: g.leaf(k, T))
    return "%s.%s(%s)" % (w.path, y, chain)


def gate(g, c):
    """Something before the log line can prevent it: a return, a throw here or in a called method."""
    r = g.r
    never = lambda k: "%s && %s" % (g.atom(g.cond(k, 1)), g.atom(g.cond(k, 1))) if g.chance(0.8) else g.cond(k, 1)
    way = r.random()
    if way < 0.35:
        c.out.append("if (%s) {\nreturn;\n}" % never(c))
        return
    fault = lambda k: "throw new %s(%s);" % (r.choice(["IllegalStateException", "IllegalArgumentException", "UnsupportedOperationException"]), g.leaf(k.code(False), "String"))
    if way < 0.55 or g.full():
        c.out.append("if (%s) {\n%s\n}" % (never(c), fault(c)))
        return
    t = g.host(c)
    x = g.mname(t, ["check", "verify", "ensure", "validate"])
    params, args = g.params_for(c, 1, 2)

    def body(k):
        k.out.append("if (%s) {\n%s\n}" % (never(k), fault(k)))
        return None
    g.define(t, x, params, None, True, body)
    c.out.append("%s.%s(%s);" % (t.path, x, ", ".join(args)))


# ================= the whole program =================
def build(seed, off=()):
    g = Gen(seed, off)
    r = g.r
    main = Class("Main", "class", None, "app")
    main.names.add("main")
    g.classes.append(main)
    m = Method("public static void main(String[] args)", g.number())
    main.members.append(m)
    c = Context(main, True, [], m.lines, ["args"])
    depth = r.choice([4, 5, 6])
    parts = []
    for _ in range(r.choice([1, 1, 2, 3, 4])):
        T = g.T() if g.chance(0.85) else g.container(g.T())
        e = g.gen(c, T, depth)
        if not (scalar(T) or g.shows(T)):
            x = g.local(c, T, e)
            e, T = g.use(c, x, T, "String", 1) or g.leaf(c, "String"), "String"
        if "\n" in e or g.chance(0.5):
            e = g.local(c, T, e)
        parts.append((e, T))
    for _ in range(r.randint(0, 3)):                                   # code that nobody uses, or that a condition skips
        T = g.T()
        if g.chance(0.5):
            t = r.choice([x for x in g.classes if not x.params and x.kind in ("class", "interface", "enum")])
            g.define(t, g.mname(t), [], T, True, lambda k: g.gen(k, T, 2))
        else:
            c.out.append("if (%s) {" % g.cond(c, 1))
            b = c.block()
            c.out.append("%s idle%d = %s;\n}" % (g.tn(T), g.number(), g.gen(b, T, 2)))
    if g.chance(0.06):
        main.members += ['@interface Note {\nString value() default "x";\nint[] level() default {1, 2};\n}', '@Note(value = "a", level = {3, 4})\nstatic int noted = 7;']
    for t in [x for x in g.classes if x.abstract and x.kind in ("class", "interface") and x.done and g.chance(0.3)]:
        g.implement(t, 1)
    if "crowd" not in g.off and g.chance(1 if "+crowd" in g.off else 0.1):          # a large project: many classes that have nothing to do with it have methods with the same names
        g.used.add("crowd")
        for x, params, R, _ in r.sample(ops := [o for t in g.classes for o in t.ops], min(len(ops), 3)):
            crowd = g.new_class()
            for i in range(7):
                g.count += 1
                crowd.members.append("static class Crowd%d%s {\npublic %s %s(%s) { zz.P.enter(%d);\nreturn %s;\n}\n}" % (
                    i, x[:1].upper() + x[1:], g.tn(R), x, ", ".join("%s p%d" % (g.tn(p), k) for k, p in enumerate(params)), g.number(), g.mark(g.literal(R), R) if scalar(R) else "null"))
    text = ' + "," + '.join(g.atom(e) for e, _ in parts)
    line = lambda k, s: k.out.append(r.choice(["System.out.println(%s);", "System.out.println(%s);", 'System.out.printf("%%s%%n", %s);']) % ('"r=" + ' + s) + " // LOG")
    guarded = "guarded" not in g.off and g.chance(0.5)
    if guarded and g.chance(0.5):
        gate(g, c)
        g.used.add("gate")
    if guarded and g.chance(0.7):                                      # the statement that prints stands inside anything that can surround a change
        g.used.add("guarded")
        if len(parts) == 1:
            whole, S = parts[0]
        else:
            whole, S = text, "String"
        if not re.fullmatch(r"\w+", whole):
            whole = g.local(c, S, whole)

        shown = []

        def show(k, h):
            if shown:                                                  # one log line in the text
                k.out.append("zz.P.step();")
                return
            shown.append(1)
            if g.chance(0.25):
                gate(g, k)
            line(k, h)
        g.wrap(c, whole, S, show, r.choice([2, 4]))
    elif g.chance(0.4):
        t = g.host(c)
        x = g.mname(t, ["report", "print", "show"])
        g.define(t, x, [("p%d" % i, T) for i, (_, T) in enumerate(parts)], None, True,
                 lambda k: line(k, ' + "," + '.join("p%d" % i for i in range(len(parts)))))
        call = "%s.%s(%s);" % (t.path, x, ", ".join(e for e, _ in parts))
        c.out.append("if (%s) {\n%s\n}" % (g.cond(c, 1), call) if g.chance(0.15) else call)
    else:
        line(c, text)
    if g.chance(0.3):
        g.place_after = True
        T = g.T()
        c.out.append("%s last = %s;" % (g.tn(T), g.gen(c, T, 2)))
    return g


def program(seed, off=()):
    """({path: probed text}, names of the constructs that were used)"""
    g = build(seed, off)
    files = {}
    tops = {t.name: t for t in g.classes + [k[0] for k in getattr(g, "errors", [])] + g.extra if t.outer is None}
    for t in tops.values():
        body = t.text()
        seen = set(re.findall(r"\b[A-Z]\w*", re.sub(r'"(?:\\.|[^"\\\n])*"', '""', body)))
        lines = []
        for p, names in JDK.items():
            need = sorted(n for n in names if n in seen and n not in tops)
            if need:
                lines += ["import %s.*;" % p] if g.style[p] and not (seen & set(names) & set(tops)) else ["import %s.%s;" % (p, n) for n in need]
        for q in g.packages:
            need = sorted(n for n in seen if n in tops and tops[n].package == q and q != t.package)
            if need:
                lines += ["import %s.*;" % q] if g.style["java.util"] else ["import %s.%s;" % (q, n) for n in need]
        body = dress(g, body)
        for spell in SPELLINGS:
            body = spell(g, body)
        body = narrow(g, t, body, [u.text() for u in tops.values() if u is not t], [u.text() for u in tops.values() if u is not t and u.package == t.package])
        if g.chance(0.15):                                  # some static methods come through import static
            for q, m in sorted(set(re.findall(r"\b([A-Z]\w*)\.([a-z]\w*)\(", body))):
                if q in tops and q != t.name and " static " in tops[q].text() and not re.search(r"[\w>\]] %s\(" % m, body) and re.search(
                        r"\n    public static [^\n(]* %s\(" % m, indent(tops[q].text())) and g.chance(0.5):
                    body = re.sub(r"\b(?<!\.)%s\.%s\(" % (q, m), m + "(", body)
                    lines.append("import static %s.%s.%s;" % (tops[q].package, q, "*" if g.chance(0.3) else m))
        for y in sorted(set(re.findall(r"(?<![.\w])(?:Leaf|Pair|Other)\d+\b", body)) & set(g.places)):
            if t.name != g.places[y][1]:
                lines.append("import %s.%s.%s;" % (g.places[y] + (y,)))
        body = watch(body)
        text = "package %s;\n\n%s%s\n" % (t.package, "".join(x + "\n" for x in lines), body)
        files["%s/%s.java" % (t.package.replace(".", "/"), t.name)] = indent(text)
    if SPELLINGS:                                          # the order of the files is the order in which the graph reads them
        order = list(files)
        g.r.shuffle(order)
        files = {p: files[p] for p in order}
    return files, g.used


LIBRARY = {"main", "run", "get", "apply", "accept", "test", "compare", "compareTo", "iterator", "hasNext", "next", "close", "add", "size", "call"}


def dress(g, body):
    """Other spellings of the same program: numbers, text blocks, comments, annotations."""
    r = g.r
    if not g.chance(0.4):
        return body
    out = []
    for line in body.split("\n"):
        if "// LOG" not in line and "case " not in line and " main(" not in line and "record " not in line:
            if g.chance(0.15):
                line = re.sub(r"(zz\.P\.i\(\d+, )(\d+)\)", lambda m: m.group(1) + r.choice(["0x%x", "0b{0:b}", "0%o", "%d"]).replace("{0:b}", bin(int(m.group(2)))[2:]).replace("%x", "%x" % int(m.group(2))).replace(
                    "%o", "%o" % int(m.group(2))).replace("%d", m.group(2)) + ")", line)
            if g.chance(0.06):
                line = re.sub(r'(zz\.P\.s\(\d+, )"(\w+)"\)', lambda m: '%s"""\n%s""")' % (m.group(1), m.group(2)), line, count=1)
            elif g.chance(0.05):
                line = re.sub(r"(\w\()(?=[\w\"])(?!\d)", lambda m: m.group(1) + "/* note */ " if "zz.P" not in line[:m.end()][-20:] else m.group(1), line, count=1)
            if g.chance(0.05) and re.match(r"public (static )?[\w<>\[\], ?]+ \w+\(.*\{", line):
                line = '@SuppressWarnings("unchecked") ' + line
        out.append(line)
    return "\n".join(out)


def narrow(g, t, body, others, near):
    """Make some public methods private or package-private when nobody needs more."""
    if t.kind != "class" or not g.chance(0.6):
        return body
    for m in list(re.finditer(r"\n(@Override\n)?public ((?:static )?[^\n(=]* (\w+)\([^\n]*\) \{)", body))[::-1]:
        name, word = m.group(3), r"\b%s\b" % m.group(3)
        declared = sum(w not in ("return", "else", "throw", "new", "yield") for x in [body] + others for w in re.findall(r"([\w>\]]+) %s\(" % re.escape(name), x))
        if m.group(1) or "default " in m.group(2) or name in LIBRARY or declared != 1 or name[:1].isupper() or not g.chance(0.5):
            continue
        if any('"%s"' % name in s for s in [body] + others):       # getMethod("name") sees public methods only
            continue
        out = [s for s in others if re.search(word, s)]
        if not out and (" static" in " " + m.group(2) or not re.search(r"extends|implements", body)):
            new = g.r.choice(["private ", "private ", ""])
        elif all(s in near for s in out):
            new = ""
        else:
            continue
        body = body[:m.start()] + "\n" + new + m.group(2) + body[m.end():]
    return body


def watch(text):
    """Every catch tells the runner what it caught."""
    text = re.sub(r" ?zz\.P\.caught\(\w+\);", "", text)
    return re.sub(r"(catch \([^()]+ (\w+)\) \{)", r"\1 zz.P.caught(\2);", text)


def indent(text):
    out, depth = [], 0
    for line in text.split("\n"):
        line = line.strip()
        bare = re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])\'|//.*', "", line)
        first = len(re.match(r"[}\])]*", bare).group())
        out.append("    " * max(0, depth - (first > 0)) + line if line else "")
        depth += bare.count("{") - bare.count("}")
    return "\n".join(out)


VALUE = re.compile(r"zz\.P\.(?:[ijzscdo]|init)\((\d+), ")
SOLID = re.compile(r" ?zz\.P\.caught\(\w+\);|zz\.P\.(?:enter\(\d+\)|step\(\)); ?")


def plain(text):
    """The program as the graph reads it: the same lines without probes."""
    text = SOLID.sub("", text)
    text = re.sub(r"if \(zz\.P\.on\(\d+\)\) ", "", text)
    while True:
        m = None
        for m in VALUE.finditer(text):
            pass
        if m is None:
            break
        i, depth, quote = m.end(), 1, ""
        while depth:
            ch = text[i]
            if quote:
                if ch == "\\":
                    i += 1
                elif ch == quote:
                    quote = ""
            elif ch in "\"'":
                quote = ch
            elif ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
            i += 1
        e = text[m.end():i - 1]
        before, after = text[:m.start()].rstrip(" "), text[i:]
        free = (before[-1:] in "(,{[;" or re.search(r"(^|[^=!<>])=$|\b(return|yield)$|->$", before)) and after[:1] in ");,}]"
        simple = re.fullmatch(r"[\w.]+|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])'|[\w.]+\([^()\n]*\)", e) and not e.startswith("-")
        text = text[:m.start()] + (e if free or simple else "(" + e + ")") + after
    return text


if __name__ == "__main__":
    import sys
    files, used = program(int(sys.argv[1]), sys.argv[3:])
    for p, s in files.items():
        print("// ====", p)
        print(plain(s) if sys.argv[2:3] == ["plain"] else s)
