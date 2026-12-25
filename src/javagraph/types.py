"""Type of an expression: declared types, results of calls, type arguments. What is not known stays unknown, nothing is guessed."""

from typing import NamedTuple

from .java import (BOXES, COMMON, CONSTANT, MADE_BY_FUNCTION, ONE_ELEMENT, ONE_KEY, RESULTS, RESULTS_BY_NAME, SAME_ELEMENTS, SAME_ELEMENTS_TYPE, SUPERTYPES,
                   WIDER)
from .syntax import CONSTRUCTOR, TypeRef
from .values import SUPER, THIS, UNKNOWN

LAMBDA = "λ"
MAX_DEPTH = 8


class Typed(NamedTuple):
    """A type and the class inside which its name is written. A class of the project that has no usable name is '#' and its number."""
    name: str
    args: tuple
    scope: int


NO_TYPE = Typed("", (), -1)


class FieldPlace(NamedTuple):
    """A field, one for all objects of the class that declares it."""
    owner: int
    name: str
    kind: str = "field"         # keeps a field and a variable with equal numbers apart


class VariablePlace(NamedTuple):
    method: int
    name: str
    kind: str = "variable"


class Targets:
    """Project methods that every call can enter. calls.py fills it; the type of a call result needs the calls that are already known."""

    def __init__(self, project):
        self.of_method = [self._anonymous_bodies(project, m) for m in range(len(project.methods))]
        self.open = set()           # calls that can also enter a library method, because the object has a library type
        self.complete = False

    @staticmethod
    def _anonymous_bodies(project, m):
        first = project.first_type[project.method_file[m]]
        return [project.methods_of(first + c.target) if isinstance(c.target, int) else [] for c in project.methods[m].calls]

    def of(self, m, i):
        found = self.of_method[m]
        return found[i] if i < len(found) else ()


class Types:
    def __init__(self, project, targets):
        self.project, self.targets = project, targets
        self._types, self._places, self._created = {}, {}, {}
        self._imported = {name for exact, _ in project.imports for name in exact.values()}
        self._inner = {}            # method -> classes declared inside it
        for t, m in enumerate(project.declared_in):
            if m >= 0:
                self._inner.setdefault(m, set()).add(t)

    # ---------- names ----------
    def class_named(self, name, scope, m=-1):
        """Project class of a written name, -1 for others; a type variable of the class or of method m stands for its bound."""
        if name[:1] == "#":
            return int(name[1:].rstrip("[]"))
        bounds = self.bounds(name, scope, m) if "." not in name else None
        if bounds:
            return next((t for t in (self._class_of_bound(up, name, scope, m) for up in bounds) if t >= 0), -1)
        t = self.project.resolve(name, scope)
        return self.project.constant(name, scope) if t < 0 and "." in name else t

    def _class_of_bound(self, bound, name, scope, m):
        t = self.project.resolve(bound, scope)
        if t < 0 and bound != name:
            t = next((x for x in (self.project.resolve(u, scope) for u in self.bounds(bound, scope, m) or ()) if x >= 0), -1)
        return t

    def bounds(self, name, scope, m):
        """Bounds of a type variable, None for other names."""
        name = name.rstrip("[]")
        if m >= 0 and name in self.project.methods[m].type_params:
            return self.project.methods[m].type_params[name]
        while scope >= 0:
            found = self.project.types[scope].type_params.get(name)
            if found:
                return found
            scope = self.project.outer[scope]
        return None

    def library_name(self, name, scope):
        """Full name of a library type when an import gives it, otherwise the simple name. Standard library types have simple names."""
        head, full = name.split(".")[0], ""
        if scope >= 0:
            exact, wildcard = self.project.imports[self.project.type_file[scope]]
            full = exact.get(head) or next((f"{w}.{head}" for w in wildcard if f"{w}.{head}" in self._imported), "")
            if not full and head not in SUPERTYPES and head not in COMMON:
                full = next((f"{w}.{head}" for w in wildcard if not w.startswith(("java.", "javax."))), "")
        return name.split(".")[-1] if not full or full.startswith(("java.", "javax.")) else full + name[len(head):]

    # ---------- places ----------
    def place(self, m, holder):
        """The FieldPlace or VariablePlace of a ("local", name) or ("field", owner, name) of method m, None for a field that is not in the project."""
        if holder[0] == "local":
            return VariablePlace(m, holder[1])
        if not self.targets.complete:
            return self._find_place(m, holder[1], holder[2])
        key = (m, holder)
        if key not in self._places:
            self._places[key] = self._find_place(m, holder[1], holder[2])
        return self._places[key]

    def _find_place(self, m, owner, name):
        project = self.project
        if owner != THIS:
            t = self.class_of(m, owner)
            t = project.field_owner(t, name) if t >= 0 else -1
            return FieldPlace(t, name) if t >= 0 else None
        scope = project.method_type[m]
        while scope >= 0:
            t = project.field_owner(scope, name)
            if t >= 0:
                return FieldPlace(t, name)
            around = project.declared_in[scope]
            if around >= 0:                         # a variable of the method that declares this class
                values = project.values[around]
                variable = values.captured.get(scope - project.first_type[project.type_file[scope]], {}).get(name, name)
                if variable in values.locals:
                    return VariablePlace(around, variable)
            scope = project.outer[scope]
        return None

    # ---------- types ----------
    def class_of(self, m, shape):
        """Project class of the described object, -1 when it is not one."""
        name, _, scope = self.type_of(m, shape)
        return self.class_named(name, scope, m) if name and scope >= 0 else -1

    def type_of(self, m, shape, depth=0):
        """Type of an expression of method m, described as in values.py."""
        if not self.targets.complete or depth:
            return self._find_type(m, shape, depth)
        key = (m, shape)
        if key not in self._types:
            self._types[key] = self._find_type(m, shape, 0)
        return self._types[key]

    def _find_type(self, m, shape, depth):
        find = self._BY_KIND.get(shape[0])
        return find(self, m, shape, depth + 1) if find and depth <= MAX_DEPTH else NO_TYPE

    def _own_class(self, t):
        return Typed(f"#{t}", (), t)

    def _field_type(self, owner, name):
        return Typed(*self.project.types[owner].fields[name], owner)

    def _of_this(self, m, shape, depth):
        return self._own_class(self.project.method_type[m])

    def _of_super(self, m, shape, depth):
        t = self.project.method_type[m]
        if self.project.supers[t]:
            return self._own_class(self.project.supers[t][0])
        parents = self.project.types[t].supers
        return Typed(parents[0], (), t) if parents else NO_TYPE

    def _of_class(self, m, shape, depth):
        return self._own_class(self.project.first_type[self.project.method_file[m]] + shape[1])

    def _of_written(self, m, shape, depth):
        _, name, args = shape
        t = self.project.method_type[m]
        if args or "." not in name or name.endswith("[]") or self.project.resolve(name, t) >= 0:
            return Typed(name, args, t)
        owner, _, last = name.rpartition(".")           # a constant written like a class: Color.BLUE
        found = self.type_of(m, ("type", owner, ()), depth) if owner[:1].isupper() or "." in owner else NO_TYPE
        holder = self.class_named(found.name, found.scope, m) if found.name else -1
        holder = self.project.field_owner(holder, last) if holder >= 0 else -1
        if holder >= 0:
            return self._field_type(holder, last)
        if owner in BOXES:
            return Typed(BOXES[owner], (), t)
        return NO_TYPE if CONSTANT.fullmatch(last) else Typed(name, (), t)

    def _of_inner(self, m, shape, depth):
        t = self.class_of(m, shape[2])
        return Typed(shape[1], (), t if t >= 0 else self.project.method_type[m])

    def _of_element(self, m, shape, depth):
        name, args, scope = self.type_of(m, shape[1], depth)
        return Typed(name[:-2], args, scope) if name.endswith("[]") else NO_TYPE

    def _of_lambda(self, m, shape, depth):
        return Typed(LAMBDA, (self.type_of(m, shape[1], depth),), self.project.method_type[m])

    def _of_arithmetic(self, m, shape, depth):
        a, b = (self.type_of(m, x, depth).name for x in shape[1:])
        t = self.project.method_type[m]
        if "String" in (a, b):
            return Typed("String", (), t)
        a, b = BOXES.get(a, a), BOXES.get(b, b)
        if a not in WIDER or b not in WIDER:
            return NO_TYPE
        return Typed(next((x for x in ("double", "float", "long") if x in (a, b)), "int"), (), t)

    def _of_field(self, m, shape, depth):
        _, owner, name = shape
        if owner != THIS and name == "length" and self.type_of(m, owner, depth).name.endswith("[]"):
            return Typed("int", (), self.project.method_type[m])
        place = self.place(m, shape)
        if isinstance(place, VariablePlace):
            return self.type_of(place.method, ("local", place.name), depth)
        if place is None:
            return self._of_outside_name(m, name) if owner == THIS else NO_TYPE
        declared = self._field_type(place.owner, name)
        if owner != THIS and self.bounds(declared.name, place.owner, -1):
            holder = self.type_of(m, owner, depth)
            return self._actual(declared.name, self.class_named(holder.name, holder.scope, m), holder, place.owner) or declared
        return declared

    def _of_outside_name(self, m, name):
        """A bare name that is neither a variable nor a field of the classes around: a static import or a class."""
        project, t = self.project, self.project.method_type[m]
        members, wildcard = project.static_imports[project.type_file[t]]
        for cls in [members[name]] if name in members else wildcard:
            owner = self.static_owner(cls)
            owner = project.field_owner(owner, name) if owner >= 0 else -1
            if owner >= 0:
                return self._field_type(owner, name)
        return Typed(name, (), t) if project.looks_like_type(name) and not CONSTANT.fullmatch(name) else NO_TYPE

    def static_owner(self, cls):
        """Class of a static import, a nested one is written with a dot."""
        return self.project.type_id.get(cls, self.project.type_id.get("$".join(cls.rsplit(".", 1)), -1))

    def _of_local(self, m, shape, depth):
        values, name = self.project.values[m], shape[1]
        declared = values.locals.get(name)
        if declared and declared.name:
            return Typed(*declared, self.project.method_type[m])
        for value in values.assignments.get(name, ()):
            found = self._of_assigned(m, name, value.sources, depth)
            if found.name:
                return found
        return NO_TYPE

    def _of_assigned(self, m, name, sources, depth):
        """Type of a variable declared without one, by what is assigned to it."""
        loop = next((s for s in sources if s[0] == "elements"), None)
        if loop:
            found = self.type_of(m, loop[1], depth)
        elif len(sources) == 1:
            (source,) = sources
            found = self.type_of(m, source, depth) if source[0] in ("call", "field") or source[0] == "local" and source[1] != name else NO_TYPE
        else:
            return NO_TYPE
        t = self.class_named(found.name, found.scope, m) if found.name and found.scope >= 0 else -1
        if loop and found.name.endswith("[]"):
            return Typed(found.name[:-2], (), found.scope)
        if loop and t >= 0:
            found, t = self.library_type(t), -1
        if found.args and t < 0:                        # an element of a container
            return Typed(*found.args[-1][:2], found.scope)
        return found

    # ---------- type arguments ----------
    def _actual(self, name, t, given, owner):
        """What the type variable `name` of the class `owner` stands for in an object of the class t with the given type arguments."""
        project = self.project
        if t < 0:
            return None
        queue, seen = [(t, given.args, given.scope)], {t}
        while queue:
            t, args, scope = queue.pop(0)
            env = {v: Typed(*a[:2], scope) for v, a in zip(project.types[t].type_params, args)}
            if t == owner:
                return env.get(name)
            for up, up_args in zip(project.types[t].supers, project.types[t].super_args):
                u = project.resolve(up, t)
                if u >= 0 and u not in seen:
                    seen.add(u)
                    passed = any(a.name in env for a in up_args)
                    queue.append((u, tuple(TypeRef(*env[a.name][:2]) if a.name in env else a for a in up_args), scope if passed else t))
        return None

    def library_type(self, t):
        """The library supertype of a project class with the type arguments that the class gives it."""
        for u in self.project.ancestors[t]:
            decl = self.project.types[u]
            for up, args in zip(decl.supers, decl.super_args):
                if args and self.project.resolve(up, u) < 0:
                    return Typed(up, args, u)
        return NO_TYPE

    def _fixed(self, found):
        """The same type without the class where it is written, None when it is unknown."""
        if not found.name:
            return None
        t = self.class_named(found.name, found.scope) if found.scope >= 0 else -1
        return TypeRef(f"#{t}" if t >= 0 else found.name, tuple(self._fixed(Typed(*a[:2], found.scope)) or a for a in found.args))

    def _inferred(self, m, call, target, variable, depth):
        """What a type variable of the called method stands for, by the arguments of the call."""
        values = self.project.values[target]
        for param, shape in zip(values.params, call.arg_shapes):
            declared, k = values.locals.get(param, TypeRef("")), -1
            if declared.name != variable:
                k = next((k for k, a in enumerate(declared.args) if a[0] == variable), -1)
                if k < 0:
                    continue
            found = self.type_of(m, shape, depth)
            if k >= 0:
                found = Typed(*found.args[k][:2], found.scope) if k < len(found.args) and found.name != LAMBDA else NO_TYPE
            if found.name and found.name != LAMBDA and not self.bounds(found.name, found.scope, m):
                return found
        return NO_TYPE

    # ---------- results of calls ----------
    def _of_call(self, m, shape, depth):
        i = shape[1]
        call = self.project.values[m].calls.get(i)
        if call is None:
            return NO_TYPE
        targets = self.targets.of(m, i)
        if targets and (m, i) not in self.targets.open:
            return self._declared_result(m, call, targets[0], depth)
        return self._library_result(m, call, depth)

    def _declared_result(self, m, call, target, depth):
        decl, owner = self.project.methods[target], self.project.method_type[target]
        if decl.name == CONSTRUCTOR:
            return self._own_class(owner)
        name, args = decl.returns
        variable = name.rstrip("[]")
        arrays = name[len(variable):]
        if any(a[0] in decl.type_params for a in args):
            args = tuple(self._fixed(self._inferred(m, call, target, a[0], depth)) or a if a[0] in decl.type_params else a for a in args)
        if variable in decl.type_params:
            found = self._inferred(m, call, target, variable, depth)
            return Typed(found.name + arrays, *found[1:]) if found.name else Typed(decl.type_params[variable][0] + arrays, (), owner)
        if call.receiver not in (THIS, SUPER) and self.bounds(variable, owner, -1):
            receiver = self.type_of(m, call.receiver, depth)
            t = self.class_named(receiver.name, receiver.scope, m) if receiver.name and receiver.scope >= 0 else -1
            found = self._actual(variable, t, receiver, owner) if t >= 0 else None
            if found and found.name:
                return Typed(found.name + arrays, *found[1:])
        return Typed(name, args, owner)

    def _library_result(self, m, call, depth):
        here = self.project.method_type[m]
        if call.name == CONSTRUCTOR:
            return self._of_class(m, call.receiver, depth) if call.receiver[0] == "class" else Typed(self._created_name(call.receiver), (), here)
        if call.name in RESULTS_BY_NAME:
            return Typed(RESULTS_BY_NAME[call.name], (), here)
        name, args, scope = self.type_of(m, call.receiver, depth)
        if (name, call.name) in RESULTS:
            return Typed(RESULTS[name, call.name], (), here)
        t = self.class_named(name, scope, m) if name and scope >= 0 else -1
        if t >= 0:
            name, args, scope = self.library_type(t)
        if call.name in MADE_BY_FUNCTION:
            made = next((self.type_of(m, x, depth) for x in call.arg_shapes if x[0] in ("call", "lambda")), NO_TYPE)
            made = made.args[0] if made.name == LAMBDA else made
            return Typed(name, (TypeRef(made.name, made.args),), made.scope) if made.name and name else NO_TYPE
        return self._from_container(call.name, name, args, scope) if args else NO_TYPE

    @staticmethod
    def _created_name(receiver):
        return receiver[1] if receiver[0] in ("type", "inner") else ""

    @staticmethod
    def _from_container(method, name, args, scope):
        if method in SAME_ELEMENTS and (method != "peek" or name.endswith("Stream")):
            return Typed(SAME_ELEMENTS_TYPE.get(method, name), args, scope)
        element = args[0] if method in ONE_KEY else args[-1]
        if method in ("keySet", "navigableKeySet"):
            return Typed("Set", (element,), scope)
        if method == "values" or method == "get" and name.endswith("Multimap"):
            return Typed("Collection", (element,), scope)
        return Typed(*element[:2], scope) if method in ONE_ELEMENT else NO_TYPE

    def classes_created(self, m):
        """Project classes whose objects the method creates, anonymous ones included."""
        if m not in self._created:
            calls = self.project.values[m].calls.values()
            made = {self.class_of(m, c.receiver) for c in calls if c.name == CONSTRUCTOR and c.receiver[0] in ("type", "inner", "class")}
            self._created[m] = (made | self._inner.get(m, set())) - {-1}
        return self._created[m]

    _BY_KIND = {"this": _of_this, "super": _of_super, "class": _of_class, "type": _of_written, "inner": _of_inner, "element": _of_element, "lambda": _of_lambda,
                "arithmetic": _of_arithmetic, "field": _of_field, "local": _of_local, "call": _of_call}
