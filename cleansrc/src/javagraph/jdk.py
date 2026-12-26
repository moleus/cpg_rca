"""Types of the JDK: supertypes, methods and fields, from the table jdk.zip that jdk_table.py wrote from class files.

A class has its binary name, java.util.Map$Entry. A package is read when a name of it is asked for.
"""

import json
import zipfile
from functools import cached_property, lru_cache
from pathlib import Path
from typing import NamedTuple

from .syntax import TypeRef

TABLE = Path(__file__).with_name("jdk.zip")
OBJECT = "java.lang.Object"
# Packages whose types are known by a simple name when nothing says where the name comes from.
USUAL_PACKAGES = ("java.lang", "java.util", "java.util.function", "java.util.concurrent", "java.util.stream", "java.io", "java.nio.file", "java.math",
                  "java.net")


class JdkMethod(NamedTuple):
    owner: str              # class that declares it
    name: str
    params: tuple           # TypeRefs; a wildcard is its bound, `?` has no name
    returns: TypeRef
    type_params: dict       # variable -> its first bound
    variables: dict         # the same with the variables of the class
    erased: tuple           # names of the parameter types without type variables
    is_static: bool
    is_final: bool
    is_abstract: bool
    is_varargs: bool


class JdkField(NamedTuple):
    owner: str
    type: TypeRef
    is_static: bool


class JdkClass:
    def __init__(self, name, record):
        flags, params, parent, interfaces, methods, fields = record
        self.name, self.is_interface, self.is_final = name, "I" in flags, "F" in flags
        self.bounds = {v: read_type(bounds[0]) for v, bounds in params}
        self.params = tuple(self.bounds)
        parents = [read_type(x) for x in [parent, *interfaces] if x]
        self.supers = parents or ([TypeRef(OBJECT)] if name != OBJECT else [])
        self.fields = fields
        self._methods = {}
        for m in methods:
            self._methods.setdefault(m[0], []).append(m)

    @cached_property
    def abstract_methods(self):
        return [m for name in self._methods for m in self.methods(name) if m.is_abstract]

    def methods(self, name):
        """The methods with the name that the class itself declares."""
        found = self._methods.get(name, [])
        if found and isinstance(found[0], list):
            found = self._methods[name] = [self._method(*m) for m in found]
        return found

    def _method(self, name, params, returns, flags, type_params):
        own = {v: read_type(bounds[0]) for v, bounds in type_params}
        variables, params = self.bounds | own, tuple(map(read_type, params))
        return JdkMethod(self.name, name, params, read_type(returns), own, variables, tuple(erased(p.name, variables) for p in params),
                         "s" in flags, "f" in flags, "a" in flags, "v" in flags)


class JdkTable:
    def __init__(self, path=TABLE):
        self._zip = zipfile.ZipFile(path)
        self._names = {package: set(names) for package, names in json.loads(self._zip.read("index")).items()}
        self._packages, self._classes, self._supers, self._usual_supers, self._methods = {}, {}, {}, {}, {}
        self._usual = {}                # simple name -> binary name, in the usual packages
        for package in USUAL_PACKAGES:
            for name in self._names[package]:
                self._usual.setdefault(name, f"{package}.{name}")

    # ---------- names ----------
    def has(self, name):
        package, _, simple = name.rpartition(".")
        return simple in self._names.get(package, ())

    def binary_name(self, dotted):
        """java.util.Map.Entry -> java.util.Map$Entry, None for a name that is not a type of the JDK."""
        parts = dotted.replace("$", ".").split(".")
        names = (".".join(parts[:i]) + "." + "$".join(parts[i:]) for i in range(1, len(parts)))
        return next(filter(self.has, names), None)

    def usual_name(self, name):
        """Binary name of a type that is known only by its name in the text: List is java.util.List and not java.awt.List."""
        if name[:1].islower() and "." in name:
            return self.binary_name(name)
        head, _, rest = name.partition(".")
        outer = "java.util.Map$Entry" if head == "Entry" else self._usual.get(head)
        return self.binary_name(f"{outer}.{rest}") if outer and rest else outer

    def usual_supers(self, name):
        """Simple names of the supertypes of a type that is known only by its name in the text, None for a type that is not known."""
        if name not in self._usual_supers:
            full = self.usual_name(name)
            self._usual_supers[name] = frozenset(self.simple_supers(full) - {"Object"}) if full else None
        return self._usual_supers[name]

    # ---------- classes ----------
    def get(self, name):
        if name not in self._classes:
            package, _, simple = name.rpartition(".")
            if package not in self._packages:
                self._packages[package] = json.loads(self._zip.read(package))
            self._classes[name] = JdkClass(name, self._packages[package][simple])
        return self._classes[name]

    def supers(self, name):
        """All supertypes, a class before its own supertypes."""
        if name not in self._supers:
            out = self._supers[name] = {}
            for up in self.get(name).supers:
                if self.has(up.name):
                    out[up.name] = None
                    out.update(self.supers(up.name))
        return self._supers[name]

    def simple_supers(self, name):
        return {simple(up.replace("$", ".")) for up in self.supers(name)}

    def is_subtype(self, name, wanted):
        return name == wanted or wanted in self.supers(name)

    def methods(self, name, method):
        """Methods that an object of the class has; a method hides the one it overrides."""
        key = (name, method)
        if key not in self._methods:
            found = {}
            for c in (name, *self.supers(name)):
                for m in self.get(c).methods(method):
                    found.setdefault(m.erased, m)
            self._methods[key] = list(found.values())
        return self._methods[key]

    def field(self, name, field):
        """JdkField or None."""
        for c in (name, *self.supers(name)):
            found = self.get(c).fields.get(field)
            if found:
                return JdkField(c, read_type(found[0]), bool(found[1]))
        return None

    def functional_method(self, name):
        """The one method of an interface that a lambda gives a body to, or None."""
        if not self.has(name) or not self.get(name).is_interface:
            return None
        found = [m for c in (name, *self.supers(name)) if c != OBJECT for m in self.get(c).abstract_methods if m.name not in ("equals", "hashCode", "toString")]
        return found[0] if len({m.name for m in found}) == 1 else None

    def arguments_of_super(self, name, args, wanted):
        """What the type variables of the supertype `wanted` stand for in an object of name<args>: {variable: TypeRef}."""
        queue, seen = [(name, args)], {name}
        while queue:
            c, args = queue.pop(0)
            env = dict(zip(self.get(c).params, args))
            if c == wanted:
                return env
            for up in self.get(c).supers:
                if up.name not in seen and self.has(up.name):
                    seen.add(up.name)
                    queue.append((up.name, [substitute(a, env) for a in up.args]))
        return {}


# ---------- written types ----------
@lru_cache(None)
def read_type(text):
    """'java.util.Map<K,+java.util.List<V>>[]' as a TypeRef with the name java.util.Map[]."""
    text = text.lstrip("+-")
    start, end = text.find("<"), text.rfind(">")
    if start < 0:
        return TypeRef("" if text == "*" else text)
    args, depth, last = [], 0, start + 1
    for i in range(start + 1, end):
        depth += {"<": 1, ">": -1}.get(text[i], 0)
        if text[i] == "," and not depth:
            args.append(text[last:i])
            last = i + 1
    return TypeRef(text[:start] + text[end + 1:], tuple(map(read_type, [*args, text[last:end]])))


def without_array(name):
    """('T[][]') -> ('T', '[][]')"""
    base = name.split("[")[0]
    return base, name[len(base):]


def substitute(kind, env):
    """The type with the variables of env put in; a variable without a value stays."""
    if not env:
        return kind
    base, array = without_array(kind.name)
    if base in env:
        return TypeRef(env[base].name + array, env[base].args)
    return TypeRef(kind.name, tuple(substitute(a, env) for a in kind.args)) if kind.args else kind


def erased(name, variables):
    """Name of the type that stands for a type variable at run time."""
    base, array = without_array(name)
    if base in variables:
        return erased(variables[base].name, {v: bound for v, bound in variables.items() if v != base}) + array
    return name


def simple(name):
    return name.rsplit(".", 1)[-1]


def source_name(name):
    """The name of a type of the table as the code writes it: String, java.util.Map.Entry."""
    dotted = name.replace("$", ".")
    return dotted[10:] if dotted.startswith("java.lang.") and "." not in dotted[10:] else dotted


@lru_cache(1)
def table():
    return JdkTable()
