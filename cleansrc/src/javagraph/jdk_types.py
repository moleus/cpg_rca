"""Calls on types of the JDK: which overload takes the arguments, the type of the result, and which methods of the project override one."""

from .java import BOXED, WIDER
from .jdk import OBJECT, source_name, simple, substitute, without_array
from .names import LAMBDA, NO_TYPE, Typed
from .syntax import TypeRef
from .values import METHOD_REFERENCE

NO, BY_BOXING, SUBTYPE, SAME = range(4)         # how well an argument fits a parameter
NUMERIC = ("byte", "short", "char", "int", "long", "float", "double")
BOXED_PARENTS = ("Object", "Number", "Comparable", "Serializable")
ARRAY_PARENTS = ("Cloneable", "Serializable")
UNKNOWN_TYPE = TypeRef("")
# The type of a lambda parameter is not known, and it is no element of the object that the method is called on.
NOT_AN_ELEMENT = Typed("", (), -2)


class Undecided(Exception):
    """The type depends on a type variable that nothing decides."""


def holes(count):
    """Names that stand for the type arguments of an object: _0, _1."""
    return [TypeRef(f"_{k}") for k in range(count)]


def hole_number(name, count):
    """k of a name _k with k < count, else -1."""
    return int(name[1:]) if name[:1] == "_" and name[1:].isdigit() and int(name[1:]) < count else -1


class JdkTypes:
    def __init__(self, names, types):
        self.names, self.types, self.project, self.jdk = names, types, names.project, names.jdk

    # ---------- a type of the table in the terms of the graph ----------
    def _known(self, kind, values, variables, scope):
        """values: {variable: TypeRef}. A variable without a value takes its bound. Raises Undecided."""
        found = self._convert(kind, values, variables, ())
        return Typed(found.name, found.args, scope)

    def _convert(self, kind, values, variables, seen):
        base, array = without_array(kind.name)
        if base in values:
            return TypeRef(values[base].name + array, values[base].args)
        if base in variables:
            if base in seen or variables[base].name == OBJECT:
                raise Undecided
            bound = self._convert(variables[base], values, variables, (*seen, base))
            return TypeRef(bound.name + array, bound.args)
        if hole_number(base, 1 << 30) >= 0 or not base:
            return UNKNOWN_TYPE
        return TypeRef(source_name(base) + array, tuple(self._convert_argument(a, values, variables, seen) for a in kind.args))

    def _convert_argument(self, kind, values, variables, seen):
        try:
            return self._convert(kind, values, variables, seen)
        except Undecided:
            return UNKNOWN_TYPE

    # ---------- fields ----------
    def field(self, full, name, scope):
        """Type of a field of a JDK class, None when there is none."""
        found = self.jdk.field(full, name)
        if not found:
            return None
        try:
            return self._known(found.type, {}, self.jdk.get(found.owner).bounds, scope)
        except Undecided:
            return NO_TYPE

    def inherited_field(self, t, name):
        """Type of a field that the class or a class around it gets from a parent in the JDK."""
        while t >= 0:
            for parent in self.names.library_parents(t):
                found = self.field(parent.full, name, t) if parent.full else None
                if found:
                    return found
            t = self.project.outer[t]
        return None

    # ---------- overloads ----------
    def _fits(self, m, given, wanted, is_variable):
        """How well an argument of method m fits a parameter with the erased type `wanted`: NO, BY_BOXING also for unknown types, SUBTYPE or SAME."""
        name, _, scope = given
        if wanted in WIDER:
            return self._fits_primitive(name, wanted)
        last = simple(wanted.replace("$", "."))
        if not name or name == LAMBDA:
            return NO if name and last.endswith("]") else BY_BOXING
        if name in WIDER:
            return BY_BOXING if is_variable or last in BOXED_PARENTS or last == BOXED[name] else NO
        if wanted == OBJECT:
            return SUBTYPE
        if name.endswith("]") or wanted.endswith("]"):
            return self._fits_array(m, name, scope, wanted, last)
        t = self.names.class_of(given, m)
        if t >= 0:
            return SUBTYPE if last in self.names.library_supers[t] else BY_BOXING if self.names.has_unknown_parent(t) else NO
        full = self.names.jdk_name(name, scope)
        if not full:
            return BY_BOXING
        return SAME if full == wanted else SUBTYPE if self.jdk.is_subtype(full, wanted) else NO

    @staticmethod
    def _fits_primitive(name, wanted):
        if name == wanted:
            return SAME
        if name in NUMERIC and wanted in NUMERIC:
            return SUBTYPE if wanted in WIDER[name] else NO
        return BY_BOXING if not name or simple(name) == BOXED[wanted] else NO

    def _fits_array(self, m, name, scope, wanted, last):
        if not name.endswith("]") or not wanted.endswith("]"):
            return SUBTYPE if last in ARRAY_PARENTS else NO
        x, y = name[:-2], wanted[:-2]
        if x in WIDER or y in WIDER:
            return SAME if x == y else NO
        return self._fits(m, Typed(x, (), scope), y, False)

    def applicable(self, m, full, name, given):
        """[(method, types of its parameters for these arguments)]: the methods that the arguments select (JLS 15.12.2), without boxing first, then the most
        specific."""
        ranked = []
        for method in self.jdk.methods(full, name):
            params, wanted = method.params, method.erased
            if len(params) != len(given) and not (method.is_varargs and len(given) >= len(params) - 1):
                continue
            if method.is_varargs and not (len(given) == len(params) and given[-1].name.endswith("]")):
                more = len(given) - len(params) + 1
                params = params[:-1] + (TypeRef(params[-1].name[:-2], params[-1].args),) * more
                wanted = wanted[:-1] + (wanted[-1][:-2],) * more
            scores = [self._fits(m, g, w, without_array(p.name)[0] in method.variables) for g, w, p in zip(given, wanted, params)]
            if all(scores):
                ranked.append(((min(scores, default=SAME) > BY_BOXING, not method.is_varargs, sum(scores)), method, params))
        best = max((r[0] for r in ranked), default=None)
        return [r[1:] for r in ranked if r[0] == best]

    # ---------- type variables ----------
    def _bind(self, param, given, variables, values):
        """Learn what the type variables of a method stand for from the type of one argument."""
        name, args, scope = given
        if not name:
            return
        base, array = without_array(param.name)
        if name == LAMBDA:                              # Function<T, R>: the body of the lambda says what R is
            method = self.jdk.functional_method(param.name) if param.args else None
            if method and args and args[0][0]:
                result = substitute(method.returns, dict(zip(self.jdk.get(param.name).params, param.args)))
                self._bind(result, Typed(*args[0][:2], scope), variables, values)
        elif param.name in variables:
            found = TypeRef(BOXED.get(name, name), args)
            old = values.get(base, found)
            values[base] = found if old.name == found.name else self._shared_supertype(old.name, found.name, scope)
        elif array and param.name[:-2] in variables and name.endswith("[]"):
            values.setdefault(base, TypeRef(name[:-2], args))
        elif param.args:
            self._bind_arguments(param, given, variables, values)

    def _shared_supertype(self, one, other, scope):
        """Arguments of two project classes for one type variable: their only nearest common supertype, as in List.of(new Plan(), new Task())."""
        a, b = self.names.class_named(one, scope), self.names.class_named(other, scope)
        if a < 0 or b < 0:
            return UNKNOWN_TYPE
        common = [t for t in self.project.ancestors[a] if t in self.project.ancestors[b]]
        nearest = [t for t in common if not any(u != t and t in self.project.ancestors[u] for u in common)]
        return TypeRef(f"#{nearest[0]}") if len(nearest) == 1 else UNKNOWN_TYPE

    def _bind_arguments(self, param, given, variables, values):
        """List<T> is given an ArrayList<Item>."""
        full = self.names.jdk_name(given.name, given.scope)
        if not full:
            return
        passed = self.jdk.arguments_of_super(full, holes(len(given.args)), param.name)
        for variable, p in zip(self.jdk.get(param.name).params if self.jdk.has(param.name) else (), param.args):
            k = hole_number(passed[variable].name, len(given.args)) if variable in passed else -1
            if k >= 0:
                self._bind(p, Typed(*given.args[k][:2], given.scope), variables, values)

    def _filled(self, kind, method, full, count):
        """The type in the method with the type arguments _0, _1 of the object in the place of the variables of the class."""
        env = {} if method.is_static else self.jdk.arguments_of_super(full, holes(count), method.owner)
        return substitute(kind, {v: x for v, x in env.items() if v not in method.type_params})

    def _values(self, args):
        return {f"_{k}": TypeRef(*a[:2]) for k, a in enumerate(args) if a[0]}

    # ---------- calls ----------
    def _argument(self, m, shape, depth):
        """Type of an argument; a method reference is a function like a lambda, not the value that the method returns."""
        if shape[0] == "call":
            call = self.project.values[m].calls.get(shape[1])
            if call is not None and call.name == METHOD_REFERENCE:
                return Typed(LAMBDA, (), self.project.method_type[m])
        return self.types.type_of(m, shape, depth)

    def arguments(self, m, call, depth=0):
        return [self._argument(m, shape, depth) for shape in call.arg_shapes]

    def result(self, m, call, full, receiver, depth):
        """Type of the value of a call on an object of a JDK type, None when the table and the arguments do not decide it."""
        given, found = self.arguments(m, call, depth), []
        for method, params in self.applicable(m, full, call.name, given):
            if method.returns.name == "void":
                return None
            values = self._values(receiver.args)
            for p, g in zip(params, given):
                self._bind(p, g, method.type_params, values)
            try:
                found.append(self._known(self._filled(method.returns, method, full, len(receiver.args)), values, method.variables, receiver.scope))
            except Undecided:
                return None
        return found[0] if found and found[0].name and all(x.name == found[0].name for x in found) else None

    def lambda_parameter(self, m, i, j, k, depth):
        """Type of parameter k of the lambda that is argument j of call i, by the method of the JDK that takes it."""
        call = self.project.values[m].calls.get(i)
        if call is None or call.receiver == ("this",):
            return NO_TYPE
        receiver = self.types.type_of(m, call.receiver, depth)
        t = self.names.class_of(receiver, m)
        if t >= 0:
            receiver = self.names.library_type(t, call.name)
        full = self.names.jdk_name(receiver.name, receiver.scope)
        if not full:
            return NO_TYPE
        given = [Typed(LAMBDA, (), receiver.scope) if x[0] == "lambda" else self._argument(m, x, depth) for x in call.arg_shapes]
        found, all_static = [], True
        for method, params in self.applicable(m, full, call.name, given):
            all_static = all_static and method.is_static
            function = self.jdk.functional_method(params[j].name) if j < len(params) else None
            if not function or k >= len(function.params):
                continue
            param = substitute(function.params[k], dict(zip(self.jdk.get(params[j].name).params, params[j].args)))
            values = self._values(receiver.args)
            for p, g in zip(params, given):
                if g.name != LAMBDA:
                    self._bind(p, g, method.type_params, values)
            try:
                found.append(self._known(self._filled(param, method, full, len(receiver.args)), values, method.variables, receiver.scope))
            except Undecided:
                return NO_TYPE
        if found and found[0].name and all(x.name == found[0].name for x in found):
            return found[0]
        return NOT_AN_ELEMENT if all_static and found else NO_TYPE      # Collectors.toMap(x -> ...): x is no element of Collectors

    def element_of(self, t):
        """Type of the elements of a project class that a loop walks over, by its Iterable parent; None when it is not known."""
        for parent in self.names.library_parents(t):
            if not parent.args or not parent.full or not self.jdk.is_subtype(parent.full, "java.lang.Iterable"):
                continue
            element = self.jdk.arguments_of_super(parent.full, holes(len(parent.args)), "java.lang.Iterable").get("T", UNKNOWN_TYPE)
            k = hole_number(element.name, len(parent.args))
            if k >= 0:
                return Typed(*parent.args[k], parent.scope) if parent.args[k][0] else None
        return None

    # ---------- overrides ----------
    def overrides(self, m, full, unless_found=True):
        """Can the project method override a method of the JDK type? unless_found: the answer when the type has no method with the name."""
        decl = self.project.methods[m]
        methods = self.jdk.methods(full, decl.name)
        if not methods:
            return unless_found
        own = [simple(p) for p in decl.params]
        return any(len(x.params) == len(own) and not x.is_static and not x.is_final and all(map(self._same_parameter, own, x.params, x.erased, [x] * len(own)))
                   for x in methods)

    @staticmethod
    def _same_parameter(own, param, erased, method):
        if without_array(param.name)[0] in method.variables:
            return own.rstrip("[]") not in WIDER or param.name.endswith("]")
        return simple(source_name(erased)) == own

    def overrides_library(self, m):
        """Can a library that knows only the types of the JDK call this method on an object? Yes when a parent of the class is not in the table."""
        t = self.project.method_type[m]
        if self.names.has_unknown_parent(t):
            return True
        parents = [parent.full for parent in self.names.library_parents(t)] + [OBJECT] + (["java.lang.Enum"] if self.project.types[t].kind == "enum" else [])
        return any(self.overrides(m, full, unless_found=False) for full in parents)
