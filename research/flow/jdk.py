"""Types of the JDK: supertypes, methods and fields, from the table that jdkgen.py wrote (jdk.zip). A package is read when a name of it is asked for.
Names are the binary names with dots before the package and $ before a nested class, as in the class files."""

import json
import re
import zipfile
from pathlib import Path

TABLE = Path(__file__).with_name("jdk.zip")
USUAL = ("java.lang", "java.util", "java.util.function", "java.util.concurrent", "java.util.stream", "java.io", "java.nio.file", "java.math", "java.net")
TYPE = re.compile(r"[\w.$]+")


class Table:
    def __init__(self, path=TABLE):
        self.zip = zipfile.ZipFile(path)
        self.names = json.loads(self.zip.read("index"))          # package -> simple names
        self.listed = {p: set(v) for p, v in self.names.items()}
        self.read, self.super_memo, self.method_memo, self.usual = {}, {}, {}, {}
        for package in USUAL:
            for n in self.names.get(package, ()):
                self.usual.setdefault(n, f"{package}.{n}")

    def has(self, full):
        package, _, simple = full.rpartition(".")
        return simple in self.listed.get(package, ())

    def get(self, full):
        """[flags, type parameters, superclass, interfaces, methods, fields]"""
        package, _, simple = full.rpartition(".")
        if package not in self.read:
            self.read[package] = json.loads(self.zip.read(package))
        return self.read[package][simple]

    def nested(self, dotted):
        """java.util.Map.Entry -> java.util.Map$Entry, None for a name that is not a type of the JDK."""
        dotted = dotted.replace("$", ".")
        parts = dotted.split(".")
        for i in range(1, len(parts)):
            full = ".".join(parts[:i]) + "." + "$".join(parts[i:])
            if self.has(full):
                return full
        return None

    def ups(self, full):
        """Direct supertypes, as written types."""
        record = self.get(full)
        out = ([record[2]] if record[2] else []) + record[3]
        return out if out or full == "java.lang.Object" else ["java.lang.Object"]

    def supers(self, full):
        """All supertypes."""
        if full not in self.super_memo:
            out = self.super_memo[full] = {}
            for up in self.ups(full):
                name = up.split("<")[0]
                if self.has(name):
                    out[name] = None
                    out.update(self.supers(name))
        return self.super_memo[full]

    def simple_supers(self, full):
        return {n.rpartition(".")[2].rsplit("$", 1)[-1] for n in self.supers(full)}

    def parameters(self, full):
        return [name for name, _ in self.get(full)[1]]

    def methods(self, full, name):
        """[(declaring class, [name, parameters, result, flags, type parameters])] that an object of the class has; a method hides the one it overrides."""
        key = (full, name)
        if key not in self.method_memo:
            out, seen = [], set()
            for c in (full, *self.supers(full)):
                variables = dict(self.get(c)[1])
                for m in self.get(c)[4]:
                    if m[0] == name:
                        own = variables | dict(m[4])
                        signature = tuple(erasure(p, own) for p in m[1])
                        if signature not in seen:
                            seen.add(signature)
                            out.append((c, m))
            self.method_memo[key] = out
        return self.method_memo[key]

    def field(self, full, name):
        """(declaring class, type, static) or None."""
        for c in (full, *self.supers(full)):
            f = self.get(c)[5].get(name)
            if f:
                return c, f[0], f[1]
        return None

    def overridable(self, full, name, argc):
        """Can a subclass of the type override a method with this name and number of parameters? Final and static methods it cannot."""
        return any(len(m[1]) == argc and "s" not in m[3] and "f" not in m[3] for _, m in self.methods(full, name)) and "F" not in self.get(full)[0]

    def substituted(self, full, args, owner):
        """What the type parameters of the supertype owner stand for in an object of full<args>: {name: written type}."""
        queue, seen = [(full, dict(zip(self.parameters(full), args)))], {full}
        while queue:
            c, env = queue.pop(0)
            if c == owner:
                return env
            for up in self.ups(c):
                name, given = split(up)
                if self.has(name) and name not in seen:
                    seen.add(name)
                    queue.append((name, dict(zip(self.parameters(name), [replace(a, env) for a in given]))))
        return {}


def split(written):
    """'java.util.Map<K,java.util.List<V>>[]' -> ('java.util.Map[]', ['K', 'java.util.List<V>'])"""
    start = written.find("<")
    if start < 0:
        return written, []
    end = written.rfind(">")
    args, depth, last = [], 0, start + 1
    for i in range(start + 1, end):
        depth += {"<": 1, ">": -1}.get(written[i], 0)
        if written[i] == "," and not depth:
            args.append(written[last:i])
            last = i + 1
    args.append(written[last:end])
    return written[:start] + written[end + 1:], args


def replace(written, env):
    """The type with the variables of env put in; a variable without a value stays."""
    return TYPE.sub(lambda m: env.get(m.group(), m.group()), written) if env else written


def erasure(written, variables):
    name = split(written)[0]
    array = name[name.find("["):] if "[" in name else ""
    name = name[: len(name) - len(array)]
    if name in variables:
        return erasure(variables[name][0], {k: v for k, v in variables.items() if k != name}) + array
    return name + array


_table = None


def table():
    global _table
    if _table is None:
        _table = Table()
    return _table
