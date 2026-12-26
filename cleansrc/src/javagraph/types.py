"""Type of an expression: declared types, results of calls, type arguments. What is not known stays unknown, nothing is guessed."""

from collections import defaultdict
from typing import NamedTuple

from .expressions import SUPER, THIS
from .java import BOXED, BOXES, CONSTANT, MADE_BY_FUNCTION, ONE_ELEMENT, ONE_KEY, RESULTS, RESULTS_BY_NAME, SAME_ELEMENTS, SAME_ELEMENTS_TYPE, WIDER
from .jdk import simple
from .jdk_types import NOT_AN_ELEMENT, JdkTypes
from .names import LAMBDA, NO_TYPE, Names, Typed
from .syntax import CONSTRUCTOR, TypeRef
from .values import METHOD_REFERENCE

MAX_DEPTH = 8
WIDEST_FIRST = ("double", "float", "long", "int")
INHERITED_CONTENT = "this"      # no field can have this name: what the methods of a library parent keep in the object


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
        self.by_name = set()        # calls on an object of unknown type: every method with the name
        self.complete = False

    @staticmethod
    def _anonymous_bodies(project, m):
        first = project.first_type[project.method_file[m]]
        return [project.methods_of(first + c.target) if isinstance(c.target, int) else [] for c in project.methods[m].calls]

    def of(self, m, i):
        found = self.of_method[m]
        return found[i] if 0 <= i < len(found) else ()

    def is_library(self, m, i):
        """Can the call enter a method without a source?"""
        return not self.of(m, i) or (m, i) in self.open


class Types:
    def __init__(self, names: Names, targets: Targets):
        self.names, self.project, self.targets = names, names.project, targets
        self.jdk = JdkTypes(names, self)
        self._types, self._places, self._created, self._library_fields = {}, {}, {}, {}
        self._fields_named = defaultdict(list)      # name -> classes that declare a field with it
        for t, decl in enumerate(self.project.types):
            for name in decl.fields:
                self._fields_named[name].append(t)
        self._inner = defaultdict(set)              # method -> classes declared inside it
        for t, m in enumerate(self.project.declared_in):
            if m >= 0:
                self._inner[m].add(t)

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

    def places(self, m, holder):
        """The place, or every field with the name when the type of the object is not known."""
        place = self.place(m, holder)
        if place or holder[0] == "local":
            return [place]
        if holder[1] == THIS or self.type_of(m, holder[1]).name:
            return []
        return [FieldPlace(t, holder[2]) for t in self._fields_named.get(holder[2], ())]

    def _find_place(self, m, owner, name):
        if owner == THIS:
            return self._place_of_name(m, name)
        t = self._superclass(self.project.method_type[m]) if owner == SUPER else self.class_of(m, owner)
        if t < 0:
            t = self._field_of_library_parent(self.project.method_type[m], name) if owner == SUPER else -1
            return FieldPlace(t, name) if t >= 0 else None
        return self._field_of_object(t, name)

    def _superclass(self, t):
        return next((u for u in self.project.supers[t] if not self.project.is_interface(u)), -1)

    def _field_of_object(self, t, name):
        owner = self.project.field_owner(t, name)
        if owner < 0:
            owner = self._field_of_library_parent(t, name)
        return FieldPlace(owner, name) if owner >= 0 else None

    def _field_of_library_parent(self, t, name):
        """The project class whose parent in the JDK declares the field: the objects of the class keep it. -1 when there is none."""
        key = (t, name)
        if key not in self._library_fields:
            parents = (p for p in self.names.library_parents(t) if p.full)
            fields = ((p.scope, self.names.jdk.field(p.full, name)) for p in parents)
            self._library_fields[key] = next((scope for scope, field in fields if field and not field.is_static), -1)
        return self._library_fields[key]

    def _place_of_name(self, m, name):
        project, scope = self.project, self.project.method_type[m]
        while scope >= 0:
            place = self._field_of_object(scope, name)      # inherited members come before those of the class around
            if place:
                return place
            around = project.declared_in[scope]
            if around >= 0:                                 # a variable of the method that declares this class
                values = project.values[around]
                variable = values.captured.get(scope - project.first_type[project.type_file[scope]], {}).get(name, name)
                if variable in values.locals:
                    return VariablePlace(around, variable)
            scope = project.outer[scope]
        members, wildcard = project.static_imports[project.method_file[m]]
        owners = (project.field_owner(t, name) for t in map(self.static_owner, members.get(name) or wildcard) if t >= 0)
        owner = next((t for t in owners if t >= 0), -1)
        return FieldPlace(owner, name) if owner >= 0 else None

    def static_owner(self, cls):
        """Class of a static import, a nested one is written with a dot."""
        return self.project.type_id.get(cls, self.project.type_id.get("$".join(cls.rsplit(".", 1)), -1))

    # ---------- types ----------
    def class_of(self, m, shape):
        """Project class of the object, -1 when it is not one."""
        return self.names.class_of(self.type_of(m, shape), m)

    def type_of(self, m, shape, depth=0):
        """Type of an expression of method m, given as a shape of expressions.py."""
        if not self.targets.complete or depth:
            return self._find_type(m, shape, depth)
        key = (m, shape)
        if key not in self._types:
            self._types[key] = self._find_type(m, shape, 0)
        return self._types[key]

    def _find_type(self, m, shape, depth):
        find = self._BY_KIND.get(shape[0])
        return find(self, m, shape, depth + 1) if find and depth <= MAX_DEPTH else NO_TYPE

    def _here(self, m, name, args=()):
        return Typed(name, args, self.project.method_type[m])

    @staticmethod
    def _own_class(t):
        return Typed(f"#{t}", (), t)

    def _field_type(self, owner, name):
        return Typed(*self.project.types[owner].fields[name], owner)

    def _of_this(self, m, shape, depth):
        return self._own_class(self.project.method_type[m])

    def _of_super(self, m, shape, depth):
        project, t = self.project, self.project.method_type[m]
        if shape == SUPER and not project.types[t].extends_class and project.types[t].kind == "class":
            return Typed("Object", (), t)                   # no `extends`: the interfaces are not the superclass
        named = self.names.class_named(shape[1], t, m) if shape != SUPER else -1
        if named >= 0:
            if project.is_interface(named):
                return self._own_class(named)
            t = named
        if project.supers[t]:
            return self._own_class(project.supers[t][0])
        parents = project.types[t].supers
        return Typed(parents[0], (), t) if parents else NO_TYPE

    def _of_class(self, m, shape, depth):
        return self._own_class(self.project.first_type[self.project.method_file[m]] + shape[1])

    def _of_written(self, m, shape, depth):
        _, name, args = shape
        if args or "." not in name or name.endswith("[]") or self.project.resolve(name, self.project.method_type[m]) >= 0:
            return self._here(m, name, args)
        found = self._of_constant(m, *name.rpartition(".")[::2], depth)
        return found or self._here(m, name)

    def _of_constant(self, m, owner, name, depth):
        """Type of a constant written like a class: Color.BLUE. None when it is a name of a class."""
        found = self.type_of(m, ("type", owner, ()), depth) if owner[:1].isupper() or "." in owner else NO_TYPE
        t = self.names.class_named(found.name, found.scope, m) if found.name else -1
        holder = self.project.field_owner(t, name) if t >= 0 else -1
        if holder >= 0:
            return self._field_type(holder, name)
        full = self.names.jdk_name(owner, self.project.method_type[m]) if t < 0 else None
        field = self.jdk.field(full, name, self.project.method_type[m]) if full else None
        if field:
            return field
        if owner in BOXES:
            return self._here(m, BOXES[owner])
        is_constant = CONSTANT.fullmatch(name) or t < 0 and name.isupper() and simple(owner)[:1].isupper()
        return NO_TYPE if is_constant else None

    def _of_inner(self, m, shape, depth):
        t = self.class_of(m, shape[2])
        return Typed(shape[1], (), t if t >= 0 else self.project.method_type[m])

    def _of_element(self, m, shape, depth):
        name, args, scope = self.type_of(m, shape[1], depth)
        return Typed(name[:-2], args, scope) if name.endswith("[]") else NO_TYPE

    def _of_component(self, m, shape, depth):
        t = self.class_of(m, shape[2])
        fields = list(self.project.types[t].fields) if t >= 0 else ()
        return self._field_type(t, fields[shape[1]]) if shape[1] < len(fields) else NO_TYPE

    def _of_lambda(self, m, shape, depth):
        return self._here(m, LAMBDA, (self.type_of(m, shape[1], depth),))

    def _of_lambda_parameter(self, m, shape, depth):
        return self.jdk.lambda_parameter(m, *shape[1:], depth)

    def _of_choice(self, m, shape, depth):
        return self._common(m, [self.type_of(m, x, depth) for x in shape[1]])

    def _of_arithmetic(self, m, shape, depth):
        a, b = (self.type_of(m, x, depth).name for x in shape[1:])
        if "String" in (a, b):
            return self._here(m, "String")
        a, b = BOXES.get(a, a), BOXES.get(b, b)
        if a not in WIDER or b not in WIDER:
            return NO_TYPE
        return self._here(m, next((x for x in WIDEST_FIRST if x in (a, b)), "int"))

    def _common(self, m, found):
        """Type of a value that can come from several places: the nearest supertype of the project that all of them have, else the first known one."""
        found = [x for x in found if x.name]
        numbers = [BOXES.get(x.name, x.name) for x in found]
        if len(found) > 1 and any(x.name in WIDER for x in found) and all(x in WIDER for x in numbers):
            return Typed(next((x for x in WIDEST_FIRST if x in numbers), numbers[0]), (), found[0].scope)
        classes = {self.names.class_named(x.name, x.scope, m): None for x in found}
        if len(classes) > 1 and min(classes) >= 0:
            ancestors = self.project.ancestors
            shared = next((t for t in ancestors[next(iter(classes))] if all(t in ancestors[u] for u in classes)), -1)
            return self._own_class(shared) if shared >= 0 else NO_TYPE
        return found[0] if found else NO_TYPE

    # ---------- fields and variables ----------
    def _of_field(self, m, shape, depth):
        _, owner, name = shape
        if owner != THIS and name == "length" and self.type_of(m, owner, depth).name.endswith("[]"):
            return self._here(m, "int")
        place = self.place(m, shape)
        if isinstance(place, VariablePlace):
            return self.type_of(place.method, ("local", place.name), depth)
        if place is None or name not in self.project.types[place.owner].fields:
            return self._of_outside_field(m, owner, name, depth)
        declared = self._field_type(place.owner, name)
        if owner != THIS and self.names.bounds(declared.name, place.owner):
            holder = self.type_of(m, owner, depth)
            return self._actual(declared.name, self.names.class_named(holder.name, holder.scope, m), holder, place.owner) or declared
        return declared

    def _of_outside_field(self, m, owner, name, depth):
        """A field of a JDK class, or a bare name that is a class."""
        t = self.project.method_type[m]
        if owner != THIS:
            holder = self.type_of(m, owner, depth)
            full = self.names.jdk_name(holder.name, holder.scope)
            return full and self.jdk.field(full, name, holder.scope) or NO_TYPE
        found = self.jdk.inherited_field(t, name)
        if found:
            return found
        is_class = self.project.looks_like_type(name) and (not CONSTANT.fullmatch(name) or self.project.resolve(name, t) >= 0)
        return Typed(name, (), t) if is_class else NO_TYPE

    def _of_local(self, m, shape, depth):
        values, name = self.project.values[m], shape[1]
        declared = values.locals.get(name)
        if declared and declared.name:
            return self._here(m, *declared)
        if name in values.value_shapes:
            found = self.type_of(m, values.value_shapes[name], depth)
            if found.name or found.scope == NOT_AN_ELEMENT.scope:
                return found
        for value in values.assignments.get(name, ()):
            found = self._of_assigned(m, name, value.sources, depth)
            if found:
                return found
        return NO_TYPE

    def _of_assigned(self, m, name, sources, depth):
        """Type of a variable declared without one, by what is assigned to it. None when the assignment does not say."""
        loop = next((s for s in sources if s[0] == "elements"), None)
        found = NO_TYPE
        if loop or len(sources) == 1 and sources[0][0] in ("call", "field", "local") and sources[0] != ("local", name):
            found = self.type_of(m, loop[1] if loop else sources[0], depth)
        t = self.names.class_of(found, m)
        if loop and found.name.endswith("[]"):
            return Typed(found.name[:-2], (), found.scope)
        if loop and t >= 0:
            element = self.jdk.element_of(t)
            if element:
                return element
            found, t = self.names.library_type(t), -1
        if found.args and t < 0:                            # an element of a container
            return Typed(*found.args[-1][:2], found.scope)
        is_lambda_parameter = any(name in params for params in self.project.values[m].functions)
        return found if found.name and (loop or not is_lambda_parameter) else None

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

    def variable_in_subclass(self, name, t, owner):
        """What the class t puts in the place of the type variable `name` of its supertype `owner`."""
        return self._actual(name, t, Typed("", (), t), owner)

    def _fixed(self, found):
        """The same type without the class where it is written, None when it is unknown."""
        if not found.name:
            return None
        t = self.names.class_of(found)
        return TypeRef(f"#{t}" if t >= 0 else found.name, tuple(self._fixed(Typed(*a[:2], found.scope)) or a for a in found.args))

    def _inferred(self, m, call, target, variable, depth):
        """What a type variable of the called method stands for: the call says it, or the types of the arguments do."""
        variables = list(self.project.methods[target].type_params)
        if variable in variables[:len(call.type_witness)]:
            return self._here(m, *call.type_witness[variables.index(variable)])
        values, found = self.project.values[target], []
        for param, shape in zip(values.params, call.arg_shapes):
            declared, k = values.locals.get(param, TypeRef("")), -1
            if declared.name != variable:
                k = next((k for k, a in enumerate(declared.args) if a[0] == variable), -1)
                if k < 0:
                    continue
            given = self.type_of(m, shape, depth)
            if k >= 0:
                given = Typed(*given.args[k][:2], given.scope) if k < len(given.args) and given.name != LAMBDA else NO_TYPE
            if given.name and given.name != LAMBDA and not self.names.bounds(given.name, given.scope, m):
                found.append(given._replace(name=BOXED.get(given.name, given.name)))
        return self._common(m, found)

    # ---------- results of calls ----------
    def _of_call(self, m, shape, depth):
        i = shape[1]
        call = self.project.values[m].calls.get(i)
        if call is None:
            return NO_TYPE
        if not self.targets.is_library(m, i) and (m, i) not in self.targets.by_name:
            return self._declared_result(m, call, self.targets.of(m, i)[0], depth)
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
            if found.name:
                return Typed(found.name + arrays, *found[1:])
            bound = decl.type_params[variable][0]
            return Typed(bound + arrays, (), owner) if bound != "Object" else NO_TYPE
        if self.names.bounds(variable, owner) and (call.receiver not in (THIS, SUPER) or owner != self.project.method_type[m]):
            receiver = self.type_of(m, THIS if call.receiver == SUPER else call.receiver, depth)
            bound = self.names.bound_args(receiver.name, receiver.scope, m) if receiver.name else None
            if bound:                                       # T extends Element<T>: the type arguments of the bound
                receiver = Typed(*bound, receiver.scope)
            found = self._actual(variable, self.names.class_of(receiver, m), receiver, owner)
            if found and found.name:
                return Typed(found.name + arrays, *found[1:])
        return Typed(name, args, owner)

    def _library_result(self, m, call, depth):
        if call.name == CONSTRUCTOR:
            return self._of_class(m, call.receiver, depth) if call.receiver[0] == "class" else self._here(m, self._created_name(call.receiver))
        if call.name in RESULTS_BY_NAME:
            return self._here(m, RESULTS_BY_NAME[call.name])
        receiver = self.type_of(m, call.receiver, depth)
        t = self.names.class_of(receiver, m)
        if t >= 0 and self.project.types[t].kind == "enum" and (call.name, len(call.args)) in (("values", 0), ("valueOf", 1)):
            return Typed(f"#{t}[]" if call.name == "values" else f"#{t}", (), t)        # every enum has them without a text (JLS 8.9.3)
        parent = self.names.library_type(t, call.name) if t >= 0 else receiver
        full = self.names.jdk_name(parent.name, parent.scope)
        found = self.jdk.result(m, call, full, parent, depth) if full else None
        if found:
            return found
        if (receiver.name, call.name) in RESULTS:
            return self._here(m, RESULTS[receiver.name, call.name])
        name, args, scope = parent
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
            sites, made = self.project.methods[m].calls, set(self._inner.get(m, ()))
            for i, call in self.project.values[m].calls.items():
                is_new = call.name == CONSTRUCTOR and call.receiver[0] in ("type", "inner", "class")
                if is_new or call.name == METHOD_REFERENCE and sites[i].name == CONSTRUCTOR:      # Worker::new
                    made.add(self.class_of(m, call.receiver))
            self._created[m] = made - {-1}
        return self._created[m]

    _BY_KIND = {"this": _of_this, "super": _of_super, "class": _of_class, "type": _of_written, "inner": _of_inner, "element": _of_element, "lambda": _of_lambda,
                "arithmetic": _of_arithmetic, "field": _of_field, "local": _of_local, "call": _of_call, "component": _of_component, "choice": _of_choice,
                "lambda parameter": _of_lambda_parameter}
