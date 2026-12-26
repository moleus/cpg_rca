"""What a written name of a type means: a class of the project, a type of the JDK, a type of another library, a type variable."""

from typing import NamedTuple

from .java import COMMON, JAVA_LANG
from .jdk import simple, table

STANDARD_PACKAGES = ("java.", "javax.")
JDK_PACKAGES = (*STANDARD_PACKAGES, "org.w3c.", "org.xml.")
LAMBDA = "λ"


class Typed(NamedTuple):
    """A type and the class inside which its name is written. A class of the project that has no usable name is '#' and its number."""
    name: str
    args: tuple = ()
    scope: int = -1


NO_TYPE = Typed("")


class LibraryParent(NamedTuple):
    """A supertype without a source."""
    name: str               # as written
    args: tuple
    full: str               # binary name in the JDK, None for a type of another library
    scope: int              # class that names it


class Names:
    def __init__(self, project):
        self.project, self.jdk = project, table()
        self._imported = {name for exact, _ in project.imports for name in exact.values()}
        self._variables = {name for decl in (*project.types, *project.methods) for name in decl.type_params}
        self._jdk_names, self._library_parents = {}, {}
        self.library_supers = [self._library_supers(t) for t in range(len(project.types))]

    # ---------- classes of the project and type variables ----------
    def class_named(self, name, scope, m=-1):
        """Project class of a name written inside the class `scope`, -1 for others; a type variable of the class or of method m stands for its bound."""
        project = self.project
        if name[:1] == "#":
            return int(name[1:].rstrip("[]"))
        if "." in name:
            t = project.resolve(name, scope)
            return project.constant(name, scope) if t < 0 else t
        around = m if project.local_class else -1
        while around >= 0:
            if (around, name) in project.local_class:
                return project.local_class[around, name]
            around = project.declared_in[project.method_type[around]]
        bounds = self.bounds(name, scope, m)
        if bounds:
            return next((t for t in (self._class_of_bound(up, name, scope, m) for up in bounds) if t >= 0), -1)
        return project.resolve(name, scope)

    def class_of(self, found, m=-1):
        """Project class of a Typed, -1 for others."""
        return self.class_named(found[0], found[2], m) if found[0] and found[2] >= 0 else -1

    def _class_of_bound(self, bound, name, scope, m):
        t = self.project.resolve(bound, scope)
        if t < 0 and bound != name:
            t = next((x for x in (self.project.resolve(u, scope) for u in self.bounds(bound, scope, m) or ()) if x >= 0), -1)
        return t

    def bounds(self, name, scope, m=-1):
        """Names of the bounds of a type variable, None for other names."""
        variable = name.rstrip("[]")
        decl = self._declaring(variable, scope, m, "type_params") if variable in self._variables else None
        return decl.type_params[variable] if decl else None

    def bound_args(self, name, scope, m=-1):
        """The bound of a type variable as a TypeRef when it has type arguments, else None."""
        variable = name.rstrip("[]")
        decl = self._declaring(variable, scope, m, "bound_args") if variable in self._variables else None
        return decl.bound_args[variable] if decl else None

    def _declaring(self, variable, scope, m, table_name):
        """The method or the class around that has the variable in its table."""
        project = self.project
        if m >= 0 and variable in getattr(project.methods[m], table_name):
            return project.methods[m]
        while scope >= 0:
            if variable in getattr(project.types[scope], table_name):
                return project.types[scope]
            scope = project.outer[scope]
        return None

    # ---------- types of libraries ----------
    def jdk_name(self, name, scope):
        """Binary name of a written type of the JDK, None for a type of the project or of another library."""
        key = (name, scope)
        if key not in self._jdk_names:
            self._jdk_names[key] = self._find_jdk_name(name, scope)
        return self._jdk_names[key]

    def _find_jdk_name(self, name, scope):
        if not name or name[-1] == "]" or name[0] in "#λ" or scope < 0:
            return None
        head = name.split(".")[0]
        if head != name and head[:1].islower():
            return self.jdk.binary_name(name)
        if self.project.resolve(head, scope) >= 0:
            return None
        exact, wildcard = self.project.imports[self.project.type_file[scope]]
        if head in exact:
            return self.jdk.binary_name(exact[head] + name[len(head):])
        packages = ["java.lang"] + [w for w in wildcard if w.startswith(JDK_PACKAGES)]
        return next(filter(None, (self.jdk.binary_name(f"{package}.{name}") for package in packages)), None)

    def library_name(self, name, scope):
        """Full name of a library type when an import gives it, otherwise the simple name. Standard library types have simple names."""
        if name.startswith(STANDARD_PACKAGES):
            return simple(name)
        head, full = name.split(".")[0], ""
        if scope >= 0:
            exact, wildcard = self.project.imports[self.project.type_file[scope]]
            full = exact.get(head) or next((f"{w}.{head}" for w in wildcard if f"{w}.{head}" in self._imported), "")
            if not full and head not in COMMON and not self.jdk.usual_name(head):
                full = next((f"{w}.{head}" for w in wildcard if not w.startswith(STANDARD_PACKAGES)), "")
        return simple(name) if not full or full.startswith(STANDARD_PACKAGES) else full + name[len(head):]

    def is_standard(self, name, scope):
        """Is it surely a type of java.* or javax.*?"""
        head = name.split(".")[0]
        exact, wildcard = self.project.imports[self.project.type_file[scope]]
        full = name if head[:1].islower() else exact.get(head, "")
        if full:
            return full.startswith(STANDARD_PACKAGES)
        return head in JAVA_LANG or any(w.startswith(STANDARD_PACKAGES) for w in wildcard) and self.jdk.usual_name(head) is not None

    # ---------- supertypes without a source ----------
    def library_parents(self, t):
        """LibraryParents of the class and of its project supertypes."""
        if t not in self._library_parents:
            project, out = self.project, []
            for u in project.ancestors[t]:
                decl = project.types[u]
                for k, name in enumerate(decl.supers):
                    if project.resolve(name, u) < 0:
                        out.append(LibraryParent(name, decl.super_args[k] if k < len(decl.super_args) else (), self.jdk_name(name, u), u))
            self._library_parents[t] = out
        return self._library_parents[t]

    def _library_supers(self, t):
        """Simple names of all library supertypes."""
        out = set()
        for parent in self.library_parents(t):
            out.add(simple(parent.name))
            if parent.full:
                out |= self.jdk.simple_supers(parent.full)
        if any(self.project.types[u].kind == "enum" for u in self.project.ancestors[t]):
            out |= {"Comparable", "Serializable", "Enum"}
        return out

    def has_unknown_parent(self, t):
        """Does the class have a supertype that neither the project nor the table of the JDK knows?"""
        return any(parent.full is None for parent in self.library_parents(t))

    def library_superclass(self, t):
        """The superclass without a source of the class or of its project supertypes, or None."""
        for u in self.project.ancestors[t]:
            decl = self.project.types[u]
            if decl.extends_class and self.project.resolve(decl.supers[0], u) < 0:
                return LibraryParent(decl.supers[0], (), self.jdk_name(decl.supers[0], u), u)
        return None

    def library_type(self, t, method=""):
        """The library supertype with the type arguments that the class gives it, as a Typed: the one that has the method, else the first one."""
        first = NO_TYPE
        for parent in self.library_parents(t):
            if parent.args:
                if not method or parent.full and self.jdk.methods(parent.full, method):
                    return Typed(parent.name, parent.args, parent.scope)
                if first is NO_TYPE:
                    first = Typed(parent.name, parent.args, parent.scope)
        return first
