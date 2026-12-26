"""All classes of a source tree: which class a written name means, supertypes and subtypes, fields. Classes and methods are numbers.

Only names that belong to the project are resolved. A name of a library type gives -1.
"""

import re
from collections import defaultdict

from .syntax import CONSTRUCTOR, STATIC_BLOCK, simple_class_name

TEST = re.compile(r"(^|/)(test|tests|testing|it|itest|itests|jmh|testFixtures|test-\w+|\w+-tests?|src/test\w*|testutils?)(/|$)|"
                  r"(^|/)(Test\w*|\w*(Test|Tests|TestCase|TestBase|IT|ITCase|Benchmark))\.java$|(package|module)-info\.java$")
MAX_SUPERTYPES = 40         # an inherited member class is looked for in so many supertypes
GENERATED = re.compile(r"(^|/)(gen|generated|gen-java\w*|gen-javabean|generated-sources|thrift-gen|proto-gen)(/|$)")


def is_production(path):
    return path.endswith(".java") and not TEST.search(path) and not GENERATED.search(path)


class Project:
    def __init__(self, files):
        """files: [(path, SourceFile, [MethodValues])]"""
        self.paths = [path for path, _, _ in files]
        self.files = [source for _, source, _ in files]
        # classes
        self.types, self.type_file, self.outer, self.full_names, self.declared_in = [], [], [], [], []
        self.own_methods = []           # class -> {name: [methods]}
        self.first_type = []            # file -> its first class
        # methods
        self.methods, self.values, self.method_type, self.method_file = [], [], [], []
        for number, (_, source, values) in enumerate(files):
            self._add_file(number, source, values)
        self.type_id = {}
        for t, name in enumerate(self.full_names):
            self.type_id.setdefault(name, t)
        self.by_name = defaultdict(list)            # name -> methods
        for own in self.own_methods:
            for name, ms in own.items():
                if name[0] != "<":
                    self.by_name[name] += ms
        self.lower_case = {x for x in (simple_class_name(t.name) for t in self.types) if x[:1].islower()}     # classes named against the custom
        self._local = {}                            # (full name of the class around, name) -> a class declared in a method
        self.local_class = {}                       # (method, name) -> the same class
        for t, full in enumerate(self.full_names):
            around, _, last = full.rpartition("$")
            if around and last[:1].isdigit() and not last.isdigit():
                self._local.setdefault((around, simple_class_name(last)), t)
                self.local_class[self.declared_in[t], simple_class_name(last)] = t
        self._read_imports()
        self._names = [{} for _ in files]           # file -> {name: class}, what resolve has found
        self._visible = {}
        self.supers = [None] * len(self.types)      # direct supertypes that belong to the project
        self.subs = defaultdict(list)
        for t in range(len(self.types)):
            for s in self._supers(t):
                self.subs[s].append(t)
        self.ancestors = [self._ancestors(t) for t in range(len(self.types))]
        # Is a supertype missing in the project?
        self.extends_library = [any(len(self.supers[u]) < len(self.types[u].supers) for u in line) for line in self.ancestors]
        self._descendants, self._field_owner = {}, {}

    def _add_file(self, number, source, values):
        first_type, first_method = len(self.types), len(self.methods)
        prefix = source.package + "." if source.package else ""
        self.first_type.append(first_type)
        for t in source.types:
            self.types.append(t)
            self.type_file.append(number)
            self.outer.append(first_type + t.outer if t.outer >= 0 else -1)
            self.full_names.append(prefix + t.name)
            self.declared_in.append(first_method + t.method if t.method >= 0 else -1)
            self.own_methods.append({})
        for m, v in zip(source.methods, values):
            self.own_methods[first_type + m.owner].setdefault(m.name, []).append(len(self.methods))
            self.methods.append(m)
            self.values.append(v)
            self.method_type.append(first_type + m.owner)
            self.method_file.append(number)

    def _read_imports(self):
        self.imports = []                           # file -> ({simple name: full name}, [packages and classes imported with *])
        self.static_imports = []                    # file -> ({member: [classes]}, [classes whose members are imported with *])
        for source in self.files:
            exact, wildcard, members, all_members = {}, [], {}, []
            for name, is_static, is_wildcard in source.imports:
                owner, _, last = name.rpartition(".")
                if is_wildcard:
                    wildcard.append(name)
                    if is_static:
                        all_members.append(name)
                    continue
                if is_static:
                    members.setdefault(last, []).append(owner)
                    if f"{owner}${last}" in self.type_id:       # a nested class can be imported as a static member
                        exact.setdefault(last, name)
                else:
                    exact[last] = name
            self.imports.append((exact, wildcard))
            self.static_imports.append((members, all_members))

    # ---------- methods ----------
    def path(self, m):
        return self.paths[self.method_file[m]]

    def label(self, m):
        return f"{self.types[self.method_type[m]].name}.{self.methods[m].name}"

    def methods_of(self, t):
        return [m for ms in self.own_methods[t].values() for m in ms]

    def is_interface(self, t):
        return self.types[t].kind == "interface"

    def find_frame(self, cls, name, line):
        """Method of a line `at cls.name(File.java:line)` of a stack trace, or -1. line is 0 when it is not known."""
        name = re.sub(r"^lambda\$(\w+?|new|static)\$\d+$", r"\1", name)
        name = {"new": CONSTRUCTOR, "static": STATIC_BLOCK}.get(name, name)
        t, known = self.type_id.get(cls, -1), cls
        while t < 0 and "$" in known:
            known = known.rsplit("$", 1)[0]
            t = self.type_id.get(known, -1)
        if t < 0:
            return -1
        found = self.own_methods[t].get(name, [])
        if not found and known != cls:              # an anonymous class with another number: every class of the file
            first = self.first_type[self.type_file[t]]
            found = [m for u in range(first, first + len(self.files[self.type_file[t]].types)) for m in self.own_methods[u].get(name, ())]
        if not found:
            found = next((self.own_methods[s][name] for s in self.supers[t] if name in self.own_methods[s]), [])
        if not found:
            return -1
        size = lambda m: self.methods[m].end - self.methods[m].start
        if line <= 0:
            return max(found, key=size)
        inside = [m for m in found if self.methods[m].start <= line <= self.methods[m].end]
        return inside[-1] if inside else min(found, key=lambda m: min(abs(self.methods[m].start - line), abs(self.methods[m].end - line)))

    # ---------- names of classes ----------
    def looks_like_type(self, name):
        return name[:1].isupper() or name[:1] == "$" or name in self.lower_case

    def resolve(self, name, t):
        """Class that the name means inside class t, -1 when it is not a class of the project."""
        name = name.rstrip("[]")
        if not name or name[0].islower() and "." not in name and name not in self.lower_case:
            return -1
        found = self._names[self.type_file[t]]
        key = (name, t) if self.outer[t] >= 0 or self.types[t].supers else name
        if key not in found:
            found[key] = -1
            found[key] = self._resolve(name, t)
        return found[key]

    def _resolve(self, name, t):
        head, _, tail = name.partition(".")
        if head[:1].islower() and head not in self.lower_case:
            return self._full_name(name)
        found = self._visible_inside(head, t)
        exact, wildcard = self.imports[self.type_file[t]]
        if found < 0 and head in exact:
            found = self._imported(exact[head])
            if found < 0:
                return -1                           # imported from a library
        if found < 0:
            found = self.type_id.get(self._prefix(t) + head, -1)
        if found < 0:
            found = next((x for x in (self.type_id.get(f"{w}.{head}", self.type_id.get(f"{w}${head}", -1)) for w in wildcard) if x >= 0), -1)
        if found < 0:
            found = self._local_class(head, t)
        for part in tail.split(".") if tail else ():
            if found >= 0:
                found = self.type_id.get(f"{self.full_names[found]}${part}", self._inherited(part, found))
        return found

    def _prefix(self, t):
        package = self.files[self.type_file[t]].package
        return package + "." if package else ""

    def _full_name(self, name):
        """a.b.Outer.Inner. A package can have a capital letter too, so every cut is tried."""
        parts = name.split(".")
        cuts = (".".join(parts[:i]) + "".join("$" + p for p in parts[i:]) for i in range(1, len(parts) + 1))
        return next((self.type_id[cut] for cut in cuts if cut in self.type_id), -1)

    def _imported(self, full):
        parts = full.split(".")
        cuts = (".".join(parts[:i]) + "".join("$" + p for p in parts[i:]) for i in range(len(parts), 0, -1))
        return next((self.type_id[cut] for cut in cuts if cut in self.type_id), -1)

    def _visible_inside(self, head, t):
        """A class around t, a class declared in one of them, or a member class that one of them inherits. They hide imports and the package."""
        prefix, scope = self._prefix(t), self.types[t].name
        while scope:
            found = self.type_id.get(prefix + scope if simple_class_name(scope) == head else f"{prefix}{scope}${head}", -1)
            if found >= 0:
                return found
            scope = scope.rpartition("$")[0]
        while t >= 0:
            found = self._inherited(head, t)
            if found >= 0:
                return found
            t = self.outer[t]
        return -1

    def _inherited(self, name, t):
        """A member class that t inherits, -1 when there is none."""
        seen, queue = {t}, [t]
        while queue and len(seen) < MAX_SUPERTYPES:
            for s in self._supers(queue.pop(0)):
                if s not in seen:
                    seen.add(s)
                    queue.append(s)
                    found = self.type_id.get(f"{self.full_names[s]}${name}", -1)
                    if found >= 0:
                        return found
        return -1

    def _local_class(self, head, t):
        """A class declared in a method, named inside another class of the same method."""
        around = self.full_names[t]
        while around:
            if (around, head) in self._local:
                return self._local[around, head]
            around = around.rpartition("$")[0]
        return -1

    def constant(self, name, t):
        """Class of a constant written like a class: Color.BLUE, Foo.INSTANCE."""
        owner, _, last = name.rpartition(".")
        found = self.resolve(owner, t)
        if found < 0 and "." in owner:
            found = self.constant(owner, t)
        return self._class_of_field(found, last) if found >= 0 else -1

    # ---------- supertypes and subtypes ----------
    def _supers(self, t):
        if self.supers[t] is None:
            self.supers[t] = []
            self.supers[t] = [s for s in [self.resolve(name, t) for name in self.types[t].supers] if s >= 0 and s != t]
        return self.supers[t]

    def _ancestors(self, t):
        """The class and its supertypes: the classes first, as the language looks a method up, then the interfaces, nearest first."""
        out, up = {}, t
        while up is not None and up not in out:
            out[up] = None
            up = next((u for u in self.supers[up] if not self.is_interface(u)), None)
        queue = list(out)
        while queue:
            for u in self.supers[queue.pop(0)]:
                if u not in out:
                    out[u] = None
                    queue.append(u)
        return out

    def library_parents(self, t):
        """Direct supertypes, as written, that do not belong to the project."""
        return [name for name in self.types[t].supers if self.resolve(name, t) < 0]

    def descendants(self, t):
        """The class and its subtypes."""
        if t not in self._descendants:
            out, queue = {t: None}, [t]
            while queue:
                for u in self.subs.get(queue.pop(0), ()):
                    if u not in out:
                        out[u] = None
                        queue.append(u)
            self._descendants[t] = out
        return self._descendants[t]

    # ---------- fields ----------
    def field_owner(self, t, name):
        """The class t or its supertype that declares the field, -1 when none does. A private field is not inherited."""
        key = (t, name)
        if key not in self._field_owner:
            found = (u for u in self.ancestors[t] if name in self.types[u].fields and (u == t or name not in self.types[u].private_fields))
            self._field_owner[key] = next(found, -1)
        return self._field_owner[key]

    def visible_field(self, t, name):
        """Class that declares the field a bare name means inside class t, -1 when there is none."""
        key = (t, name)
        if key not in self._visible:
            found, scope = -1, t
            while scope >= 0 and found < 0:
                seen, queue = {scope}, [scope]
                while queue and found < 0:
                    u = queue.pop(0)
                    if name in self.types[u].fields:
                        found = u
                    new = [s for s in self._supers(u) if s not in seen]
                    seen.update(new)
                    queue += new
                scope = self.outer[scope]
            self._visible[key] = found
        return self._visible[key]

    def _class_of_field(self, t, name):
        owner = self.visible_field(t, name)
        return self.resolve(self.types[owner].fields[name].name, owner) if owner >= 0 else -1

    def field_classes(self, m):
        """Classes that declare the fields the method uses."""
        t = self.method_type[m]
        owners = (self.visible_field(self._owner_class(owner, t), name) if owner else self.visible_field(t, name)
                  for owner, name in {*self.methods[m].reads, *self.methods[m].writes})
        return {u for u in owners if u >= 0}

    def _owner_class(self, owner, t):
        """Class of the object that syntax.BodyReader.owner_of describes, -1 when it is unknown."""
        kind, name = owner[0], owner[1:]
        if kind == "T":
            found = self.resolve(name[1:], t)
            return self.constant(name[1:], t) if found < 0 and "." in name else found
        if kind == "?":
            if self.visible_field(t, name) >= 0:
                return self._class_of_field(t, name)
            return self.resolve(name, t) if self.looks_like_type(name) else -1
        return self.supers[t][0] if kind == "^" and self.supers[t] else -1
