"""What the graph knows about the types of the JDK: full names, supertypes, fields, results of methods, which methods a project class overrides.
Part of FlowGraph; the facts come from the table of jdk.py. A type of a library is (name, type arguments, class where the name is written), as
everywhere in the graph; a type that comes from the table has its full name, a type of java.lang its simple one."""

import jdk
from javafacts import F_ABSTRACT, F_STATIC, M_FLAGS, M_NAME, M_PARAMS

PRIMITIVE = {"byte": "Byte", "short": "Short", "char": "Character", "int": "Integer", "long": "Long", "float": "Float", "double": "Double", "boolean": "Boolean"}
NUMERIC = ("byte", "short", "char", "int", "long", "float", "double")
JDK_PREFIXES = ("java.", "javax.", "org.w3c.", "org.xml.")


class Ups:
    """Simple names of the supertypes of a type of the JDK that is known by its simple name; the usual packages only, java.util.List and not java.awt.List."""

    def __init__(self):
        self.memo = {}

    def full(self, name):
        t = jdk.table()
        if name[:1].islower() and "." in name:
            return t.nested(name)
        head, _, rest = name.partition(".")
        outer = "java.util.Map$Entry" if head == "Entry" else t.usual.get(head)
        return t.nested(outer + "." + rest) if outer and rest else outer

    def get(self, name, default=None):
        if name not in self.memo:
            full = self.full(name)
            self.memo[name] = " ".join(sorted(jdk.table().simple_supers(full) - {"Object"})) if full else None
        return self.memo[name] if self.memo[name] is not None else default

    def __contains__(self, name):
        return self.get(name) is not None


def written(full):
    """The name of a type of the table as the graph writes it."""
    name = full.replace("$", ".")
    return name[10:] if name.startswith("java.lang.") and "." not in name[10:] else name


UNKNOWN = ("", (), -2)       # surely not decided by the object that the method is called on


class Unknown(Exception):
    pass


class JdkTyping:
    def jdk_full(self, name, tid):
        """Full name of a written type of the JDK, None for a type of the project or of another library."""
        key = (name, tid)
        if key not in self.full_memo:
            self.full_memo[key] = self.find_full(name, tid)
        return self.full_memo[key]

    def find_full(self, name, tid):
        name = name.split("<")[0]
        if not name or name.endswith("]") or name[0] in "&@λ" or tid < 0:
            return None
        t = jdk.table()
        head = name.split(".")[0]
        if "." in name and head[:1].islower():
            return t.nested(name)
        if self.s.resolve_type(head, tid) >= 0:
            return None
        exact, wild = self.s.imports[self.s.types[tid][0]]
        if head in exact:
            return t.nested(exact[head] + name[len(head):])
        for package in ["java.lang"] + [w for w in wild if w.startswith(JDK_PREFIXES)]:
            full = t.nested(package + "." + name)
            if full:
                return full
        return None

    def library_supers(self, tid):
        """(written name, full name or None) of the supertypes of a type that the project has no source of."""
        for u in self.line(tid):
            for up in self.s.type_facts(u)[2]:
                if self.s.resolve_type(up, u) < 0:
                    yield up, self.jdk_full(up, u)

    def unknown_up(self, tid):
        """Does the class have a supertype that neither the project nor the table knows?"""
        return any(full is None for _, full in self.library_supers(tid))

    def from_table(self, text, env, variables, at):
        """A type of the table as (name, arguments, at). env: variable -> (name, arguments); a variable without a value takes its bound."""
        def convert(x, seen=()):
            if x == "*":
                return "", ()
            x = x.lstrip("+-")
            name, args = jdk.split(x)
            base = name.split("[")[0]
            array = name[len(base):]
            if base in env:
                got = env[base]
                return got[0] + array, got[1]
            if base in variables:
                bound = variables[base][0]
                if base in seen or bound == "java.lang.Object":
                    raise Unknown
                got = convert(bound, seen + (base,))
                return got[0] + array, got[1]
            if base[:1] == "_" and base[1:].isdigit():
                return "", ()
            out = []
            for a in args:
                try:
                    out.append(convert(a, seen))
                except Unknown:
                    out.append(("", ()))
            return written(base) + array, tuple(out)
        name, args = convert(text)
        return name, args, at

    def jdk_field(self, full, name, at):
        f = jdk.table().field(full, name)
        if not f:
            return None
        try:
            return self.from_table(f[1], {}, dict(jdk.table().get(f[0])[1]), at)
        except Unknown:
            return "", (), -1

    def inherited_field(self, tid, name):
        """Type of a field that a class gets from a parent in the JDK, or an enclosing class of it does."""
        while tid >= 0:
            for _, full in self.library_supers(tid):
                got = self.jdk_field(full, name, tid) if full else None
                if got:
                    return got
            tid = self.s.outer(tid)
        return None

    def fits(self, mid, given, param, variables):
        """How well an argument of the type fits a parameter of a method of the table: 0 not, 1 by boxing or unknown, 2 as a subtype, 3 exactly."""
        name, _, at = given
        want = jdk.erasure(param, variables)
        if want in PRIMITIVE:
            if name == want:
                return 3
            if name in NUMERIC and want in NUMERIC:
                return 2 if NUMERIC.index(name) < NUMERIC.index(want) and not (name != "char" and want == "char") else 0
            return 1 if not name or name.rsplit(".", 1)[-1] == PRIMITIVE[want] else 0
        simple = written(want).rsplit(".", 1)[-1]
        if not name or name == "λ":
            return 1 if not simple.endswith("]") or not name else 0
        if name in PRIMITIVE:
            return 1 if param.split("[")[0] in variables or simple in ("Object", "Number", "Comparable", "Serializable", PRIMITIVE[name]) else 0
        if want == "java.lang.Object":
            return 2
        if name.endswith("]") or want.endswith("]"):
            if name.endswith("]") and want.endswith("]"):
                x, y = name[:-2], want[:-2]
                if x in PRIMITIVE or y in PRIMITIVE:
                    return 3 if x == y else 0
                return self.fits(mid, (x, (), at), y, {})
            return 2 if simple in ("Cloneable", "Serializable") else 0
        t = self.named(name, at, mid) if at >= 0 else -1
        if t >= 0:
            return 2 if simple in self.lib_ups(t) else 1 if self.unknown_up(t) else 0
        full = self.jdk_full(name, at)
        if not full:
            return 1
        if full == want:
            return 3
        return 2 if want in jdk.table().supers(full) else 0

    def applicable(self, mid, full, name, given):
        """The methods of the type that the arguments select (JLS 15.12.2): without boxing first, then the most specific."""
        ranked = []
        for owner, m in jdk.table().methods(full, name):
            ps = m[1]
            if len(ps) != len(given) and not ("v" in m[3] and len(given) >= len(ps) - 1):
                continue
            variables = dict(jdk.table().get(owner)[1]) | dict(m[4])
            if "v" in m[3] and not (len(given) == len(ps) and given[-1][0].endswith("]")):
                ps = ps[:-1] + [ps[-1][:-2]] * (len(given) - len(ps) + 1)
            scores = [self.fits(mid, g, p, variables) for g, p in zip(given, ps)]
            if all(scores):
                ranked.append(((min(scores, default=3) > 1, "v" not in m[3], sum(scores)), owner, m, ps))
        best = max((r[0] for r in ranked), default=None)
        return [r[1:] for r in ranked if r[0] == best]

    def bind(self, param, given, method_variables, env):
        """Learn what the variables of a method stand for from the type of one argument."""
        name, args, at = given
        if not name:
            return
        base, inner = jdk.split(param.lstrip("+-"))
        if name == "λ":                                        # Function<T, R>: the body of the lambda says what R is
            sam = self.functional(base) if inner else None
            if sam and args and args[0][0]:
                result = jdk.replace(sam[2], dict(zip(jdk.table().parameters(base), inner)))
                self.bind(result, (args[0][0], args[0][1], at), method_variables, env)
            return
        if base in method_variables:
            got = PRIMITIVE.get(name, name), args
            env[base] = got if env.get(base, got)[0] == got[0] else ("", ())
        elif base.endswith("[]") and base[:-2] in method_variables and name.endswith("[]"):
            env.setdefault(base[:-2], (name[:-2], args))
        elif inner:
            full = self.jdk_full(name, at)
            if not full:
                return
            holes = ["_%d" % i for i in range(len(args))]
            sub = jdk.table().substituted(full, holes, base)
            for formal, p in zip(jdk.table().parameters(base), inner):
                value = sub.get(formal, "")
                if value[:1] == "_" and value[1:].isdigit() and int(value[1:]) < len(args):
                    a = args[int(value[1:])]
                    self.bind(p, (a[0], a[1], at), method_variables, env)

    def iterated(self, tid):
        """(name, arguments, at) of the elements of a project class that a loop walks over, by its Iterable parent."""
        for t in self.line(tid):
            fi, ti = self.s.types[t]
            for up, given in zip(self.s.type_facts(t)[2], self.parsed[fi][7].get(ti, ())):
                full = self.jdk_full(up, t) if given and self.s.resolve_type(up, t) < 0 else None
                if not full or full != "java.lang.Iterable" and "java.lang.Iterable" not in jdk.table().supers(full):
                    continue
                value = jdk.table().substituted(full, ["_%d" % i for i in range(len(given))], "java.lang.Iterable").get("T", "")
                if value[:1] == "_" and value[1:].isdigit() and int(value[1:]) < len(given):
                    a = given[int(value[1:])]
                    return (a[0], a[1], t) if a[0] else None
        return None

    def functional(self, full):
        """The one method of an interface that a lambda gives a body to: [name, parameters, result, flags, type parameters] or None."""
        t = jdk.table()
        if not t.has(full) or "I" not in t.get(full)[0]:
            return None
        found = [m for c in (full, *t.supers(full)) if c != "java.lang.Object" for m in t.get(c)[4]
                 if "a" in m[3] and m[0] not in ("equals", "hashCode", "toString")]
        return found[0] if len({m[0] for m in found}) == 1 else None

    def lambda_param(self, mid, i, j, k, depth):
        """Type of parameter k of the lambda that is argument j of call i, by the method of the JDK that takes it."""
        none = ("", (), -1)
        call = self.facts(mid).calls.get(i)
        if call is None or depth > 8 or not call.where:
            return none
        name, args, at = self.typed(mid, call.where, depth + 1)
        owner = self.named(name, at, mid) if name and at >= 0 else -1
        if owner >= 0:
            name, args, at = self.library_args(owner, call.name)
        full = self.jdk_full(name, at) if name else None
        if not full:
            return none
        t = jdk.table()
        given = [self.argument(mid, x, depth + 1) if x[:1] != "\\" else ("λ", (), at) for x in call.shapes]
        found, static = [], True
        for declarer, m, ps in self.applicable(mid, full, call.name, given):
            static = static and "s" in m[3]
            if j >= len(ps):
                continue
            base, inner = jdk.split(ps[j].lstrip("+-"))
            sam = self.functional(base)
            if not sam or k >= len(sam[1]):
                continue
            param = jdk.replace(sam[1][k], dict(zip(t.parameters(base), inner))).lstrip("+-")
            env = {} if "s" in m[3] else t.substituted(full, ["_%d" % x for x in range(len(args))], declarer)
            method_variables = dict(m[4])
            values = {"_%d" % x: (a[0], a[1]) for x, a in enumerate(args) if a[0]}
            for p, g in zip(ps, given):
                if g[0] != "λ":
                    self.bind(p, g, method_variables, values)
            try:
                found.append(self.from_table(self.filled(param, env, method_variables), values, dict(t.get(declarer)[1]) | method_variables, at))
            except Unknown:
                return none
        if found and found[0][0] and all(x[0] == found[0][0] for x in found):
            return found[0]
        return UNKNOWN if static and found else none             # Collectors.toMap(x -> ...): x is no element of Collectors

    def argument(self, mid, shape, depth):
        """Type of an argument; a method reference is a function like a lambda, not the value that the method returns."""
        if shape[:1] == "#":
            call = self.facts(mid).calls.get(int(shape[1:]))
            if call is not None and call.name == "<ref>":
                return "λ", (), self.s.m_type[mid]
        return self.typed(mid, shape, depth)

    def jdk_result(self, mid, call, full, args, at, depth):
        """Type of the value of a call on a type of the JDK, None when the table and the arguments do not decide it."""
        t = jdk.table()
        given = [self.argument(mid, x, depth + 1) for x in call.shapes]
        found = []
        for owner, m, ps in self.applicable(mid, full, call.name, given):
            if m[2] == "void":
                return None
            holes = ["_%d" % i for i in range(len(args))]
            env = {}
            if "s" not in m[3]:
                for formal, value in t.substituted(full, holes, owner).items():
                    env[formal] = value
            values = {"_%d" % i: (a[0], a[1]) for i, a in enumerate(args) if a[0]}
            method_variables = dict(m[4])
            bound = dict(values)
            for p, g in zip(ps, given):
                self.bind(p, g, method_variables, bound)
            try:
                got = self.from_table(self.filled(m[2], env, method_variables), bound, dict(t.get(owner)[1]) | method_variables, at)
            except Unknown:
                return None
            found.append(got)
        if found and found[0][0] and all(x[0] == found[0][0] for x in found):
            return found[0]
        return None

    def filled(self, result, env, method_variables):
        """The result type with the variables of the class replaced; a variable of the method with the same name stays."""
        return jdk.replace(result, {k: v for k, v in env.items() if k not in method_variables})

    def overrides_jdk(self, m, full, strict=False):
        """Can the project method m override a method of the type? Without a method of the name the answer is yes unless strict: the name of the type may be wrong."""
        f = self.s.m(m)
        methods = jdk.table().methods(full, f[M_NAME])
        if not methods:
            return not strict
        mine = [p.rsplit(".", 1)[-1] for p in f[M_PARAMS]]
        for owner, jm in methods:
            if len(jm[1]) != len(mine) or "s" in jm[3] or "f" in jm[3]:
                continue
            variables = dict(jdk.table().get(owner)[1]) | dict(jm[4])
            ok = True
            for x, p in zip(mine, jm[1]):
                if p.split("[")[0].lstrip("+-") in variables:
                    ok = x.rstrip("[]") not in PRIMITIVE or p.endswith("]")
                else:
                    ok = written(jdk.erasure(p, variables)).rsplit(".", 1)[-1] == x
                if not ok:
                    break
            if ok:
                return True
        return False

    def overrides_library(self, m):
        """Can a library that knows only the types of the JDK call this method on an object? True when the class has a parent that the table does not know."""
        tid = self.s.m_type[m]
        supers = list(self.library_supers(tid))
        if any(full is None for _, full in supers):
            return True
        return any(self.overrides_jdk(m, full, strict=True) for full in [full for _, full in supers] + ["java.lang.Object"]
                   + (["java.lang.Enum"] if self.s.type_facts(tid)[1] == "enum" else []))

    def overridable(self, lib, name, argc, tid=-1):
        """For lists of what a library can call: False for a final or static method of a type of the JDK, or one that the type does not have."""
        full = self.jdk_full(lib, tid) if tid >= 0 else UPS.full(lib)
        return full is None or jdk.table().overridable(full, name, argc)


UPS = Ups()
