"""Which methods of the project a call can enter: visible declarations, overloads by the types of the arguments, overrides in subtypes."""

from collections import defaultdict

from .expressions import THIS
from .java import COMMON, FINAL
from .jdk import simple
from .names import LAMBDA
from .overloads import Overloads
from .syntax import COMPONENTS, CONSTRUCTOR

COMPARISONS = (("equals", 1), ("hashCode", 0), ("compareTo", 1))
ON_EVERY_OBJECT = ("toString", "getClass", "clone", "notify", "notifyAll", "wait")
SAYS_NOTHING = ("equals", "hashCode", "toString", "close", "getClass")      # methods that do not tell library types apart
WITHOUT_BODY = ("Object", "Serializable", "Comparable", "Runnable", "Cloneable")
MAX_GUESSES = 12        # one method that is asked for does not tell more classes apart


class Calls:
    def __init__(self, types, targets):
        self.types, self.targets, self.names, self.project = types, targets, types.names, types.project
        self.overloads = Overloads(types)
        names, project = self.names, self.project
        self.implementors = defaultdict(list)       # simple name of a library type -> project classes that have it as a supertype
        for t, supers in enumerate(names.library_supers):
            for name in supers:
                self.implementors[name].append(t)
        self.unclear = [t for t in range(len(project.types)) if names.has_unknown_parent(t)]
        self.guessed = {}                           # library type -> project classes that are probably of this type
        self.library_calls = []                     # (method, call, library type)
        self.asked = defaultdict(set)               # library type outside the JDK -> {(method, number of arguments)} that the project calls on it
        self.inherited_bodies = {}                  # call -> project classes whose method is inherited from a library class
        self._jdk_types = set()                     # library types that are in the table of the JDK
        self._on_library_object = []                # (method, call, library type)
        self._declared, self._versions, self._library_bodies, self._foreign, self._of_library, self._parent_names = {}, {}, {}, {}, {}, {}
        self._inherited = {}
        for m in range(len(project.methods)):
            self._resolve(m)
        self._guess_supertypes()
        targets.complete = True
        self.implicit = defaultdict(list)           # constructor -> field initializers of its class and the constructor of the superclass
        for t in range(len(project.types)):
            self._add_implicit(t)

    def _resolve(self, m):
        """The type of a receiver may need the targets of an earlier call of the same method, so the list grows call by call."""
        anonymous, calls = self.targets.of_method[m], self.project.values[m].calls
        self.targets.of_method[m] = found = []
        for i, site in enumerate(self.project.methods[m].calls):
            found.append(self._find(m, i, calls[i], site.name, site.arity) if i in calls else anonymous[i])

    # ---------- one call ----------
    def _find(self, m, i, call, name, arity):
        if name == COMPONENTS:
            return self._accessors(self.types.class_of(m, call.receiver))
        if call.receiver == THIS and name != CONSTRUCTOR:
            return self._find_own(m, i, call, name, arity)
        found, names = self.types.type_of(m, call.receiver), self.names
        bounds = names.bounds(found.name, found.scope, m) if found.name and found.scope >= 0 and not found.name.endswith("]") else None
        t = names.class_of(found, m)
        if bounds and bounds[0] != "Object" and t < 0:
            found = found._replace(name=bounds[0])          # T extends Collection<?>: the calls are the calls of the bound
            t = names.class_of(found, m)
        if name == CONSTRUCTOR:
            if t >= 0:
                return self.overloads.fitting(m, call, self.constructors(t, arity))
            if found.name:
                self.library_calls.append((m, i, names.library_name(found.name, found.scope)))
            return []
        if found.name.endswith("[]"):
            return []
        if t >= 0:
            return self._find_in_class(m, i, call, t, name, arity)
        if found.name and found.name not in ("Object", LAMBDA) and not names.bounds(found.name, found.scope, m):
            return self._find_behind_library_type(m, i, call, found, name, arity)
        if arity >= 0 and name not in ON_EVERY_OBJECT and (name, arity) not in COMPARISONS:
            self.targets.by_name.add((m, i))
            return self.overloads.fitting_in_each_class(m, call, self._all_named(name, arity))
        return []

    def _accessors(self, record):
        """What a record pattern runs."""
        components = self.project.types[record].fields if record >= 0 else ()
        return [m for name in components for m in self.declared(record, name, 0) if not self.project.methods[m].is_static]

    def _find_own(self, m, i, call, name, arity):
        """A bare name: a method of the classes around, a static import, or a method inherited from a library class."""
        project, here = self.project, self.project.method_type[m]
        around = [here]
        while project.outer[around[-1]] >= 0:
            around.append(project.outer[around[-1]])
        for t in around:
            if self.declared(t, name, -1):
                found = self.declared(t, name, arity)
                if project.extends_library[t] and not self.overloads.suits(m, call, found):
                    break                           # the library parent has one more method with this name
                return self._choose(m, i, call, t, found)
            if project.extends_library[t] and self._library_has(t, name):    # an inherited method hides the classes around (JLS 15.12.1)
                self._enter_library(m, i, t)
                return self._fitting_or_none(m, call, self.in_subclasses(t, name, arity))
        found = self._static_imports(project.method_file[m], name, arity)
        if found:
            return self.overloads.fitting(m, call, found)
        for t in around:
            if project.extends_library[t]:
                self._enter_library(m, i, t)
                return self._fitting_or_none(m, call, self.in_subclasses(t, name, arity))
        return []

    def _library_has(self, t, name):
        """An instance method: a static method of an interface such as List.of is not inherited (JLS 8.4.8)."""
        key = t, name
        if key not in self._inherited:
            self._inherited[key] = any(not x.is_static for p in self.names.library_parents(t) if p.full for x in self.types.jdk.jdk.methods(p.full, name))
        return self._inherited[key]

    def _static_imports(self, file, name, arity):
        members, wildcard = self.project.static_imports[file]
        classes = [t for t in map(self.types.static_owner, members.get(name) or wildcard) if t >= 0]
        return [x for t in classes for x in self.declared(t, name, arity) if self.project.methods[x].is_static]

    def _find_in_class(self, m, i, call, t, name, arity):
        found, extends_library = self.declared(t, name, arity), self.project.extends_library[t]
        is_virtual = call.receiver[0] != "super"
        if found and not (extends_library and not self.overloads.suits(m, call, found)):
            return self._choose(m, i, call, t, found) if is_virtual else list(self.overloads.fitting(m, call, found))
        if extends_library:
            self._enter_library(m, i, t)
        return self._fitting_or_none(m, call, self.in_subclasses(t, name, arity) if is_virtual else [])

    def _find_behind_library_type(self, m, i, call, found, name, arity):
        """A project class can implement the type."""
        library = self.names.library_name(found.name, found.scope)
        self.targets.open.add((m, i))
        self.library_calls.append((m, i, library))
        if call.receiver[0] == "super":
            return []                               # super.m() runs no override; what the parent calls is in the entries of the class
        full = self.names.jdk_name(found.name, found.scope)
        if full:
            self._jdk_types.add(library)
            methods = [x for x in self.foreign(library, name, arity) if self.types.jdk.overrides(x, full)]
        else:
            self.asked[library].add((name, arity))              # before foreign(), which looks at it
            self._on_library_object.append((m, i, library))
            methods = self.foreign(library, name, arity)
        return self.overloads.fitting_in_each_class(m, call, methods)

    def _enter_library(self, m, i, t):
        """The call runs a method that the project class inherited from a library class."""
        self.targets.open.add((m, i))
        self.library_calls += [(m, i, self.names.library_name(p.name, p.scope)) for p in self.names.library_parents(t)]

    def _choose(self, m, i, call, t, found):
        """The overloads that accept the arguments, with their overrides."""
        found = [(x, self.versions(t, x)) for x in self.overloads.fitting(m, call, found)]
        for x, _ in found:
            if (t, x) in self._library_bodies:
                self.inherited_bodies[m, i] = self._library_bodies[t, x]
        return found[0][1] if len(found) == 1 else list(dict.fromkeys(v for _, versions in found for v in versions))

    def _fitting_or_none(self, m, call, found):
        return self.overloads.fitting(m, call, found) if self.overloads.suits(m, call, found) else []

    # ---------- declarations and overrides ----------
    def declared(self, t, name, arity):
        """Methods with this name that an object of class t has: the nearest declaration of every signature."""
        key = (t, name, arity)
        if key not in self._declared:
            project, out = self.project, []
            for u in project.ancestors[t]:
                for m in project.own_methods[u].get(name, ()):
                    decl = project.methods[m]
                    is_inherited = u == t or not decl.is_private and not (decl.is_static and project.is_interface(u))
                    if is_inherited and takes(decl, arity) and not any(self.overloads.overrides(m, x) for x in out):
                        out.append(m)
            self._declared[key] = out
        return self._declared[key]

    def constructors(self, t, arity):
        """What `new` runs. A class without a constructor runs its field initializers and the constructor of its superclass."""
        project = self.project
        own = project.own_methods[t].get(CONSTRUCTOR, ())
        written = [m for m in own if not project.methods[m].is_initializer]
        if written:
            return [m for m in written if takes(project.methods[m], arity)]
        passed = arity if project.types[t].kind == "anonymous" else 0
        return list(own) + [m for up in project.supers[t] if not project.is_interface(up) for m in self.constructors(up, passed)]

    def _add_implicit(self, t):
        project = self.project
        own = project.own_methods[t].get(CONSTRUCTOR, ())
        initializers = [m for m in own if project.methods[m].is_initializer]
        for m in own:
            if m in initializers:
                continue
            first = next((c.target for c in project.methods[m].calls if c.name == CONSTRUCTOR and c.target in ("this", "super")), None)
            if first != "this":
                self.implicit[m] += initializers
            if first is None:
                self.implicit[m] += [x for up in project.supers[t][:1] for x in self.constructors(up, 0)]

    def versions(self, t, m):
        """Bodies that can run when the declared method m is called on an object of class t."""
        key = (t, m)
        if key not in self._versions:
            project, decl, overrides = self.project, self.project.methods[m], self.overloads.overrides
            out, in_library = {m: None}, []
            if not decl.is_static and not decl.is_private and decl.name != CONSTRUCTOR:
                line, tree = project.ancestors[t], project.descendants(t)
                for u in tree:
                    own = [x for x in project.own_methods[u].get(decl.name, ()) if not project.methods[x].is_private and overrides(m, x)]
                    out.update(dict.fromkeys(own))
                    if own:
                        continue
                    if not project.is_interface(u) and self._body_in_library(u, m):
                        in_library.append(u)
                    for up in project.supers[u]:        # the body comes from a parent that is not related to t
                        if up not in tree and up not in line:
                            out.update(dict.fromkeys([x for x in self.declared(up, decl.name, len(decl.params)) if overrides(m, x)][:1]))
            self._versions[key] = list(out)
            if in_library:
                self._library_bodies[key] = in_library
        return self._versions[key]

    def _body_in_library(self, t, m):
        """Does the class inherit the body of the method from a library class?"""
        project, name = self.project, self.project.methods[m].name
        for u in project.ancestors[t]:
            decl = project.types[u]
            if decl.kind == "interface":
                return False
            if any(self.overloads.overrides(m, x) and not project.methods[x].is_abstract for x in project.own_methods[u].get(name, ())):
                return False
            if decl.kind in ("class", "anonymous") and decl.supers and project.resolve(decl.supers[0], u) < 0:
                return simple(decl.supers[0]) not in WITHOUT_BODY
        return False

    def in_subclasses(self, t, name, arity):
        """The method is inherited from a library class; its other bodies are in the project subclasses."""
        return list(dict.fromkeys(m for u in self.project.descendants(t) for m in self.declared(u, name, arity) if not self.project.methods[m].is_static))

    def _all_named(self, name, arity):
        """The class of the object is not known: every method with the name."""
        return [m for m in self.project.by_name.get(name, ()) if len(self.project.methods[m].params) == arity]

    # ---------- library types ----------
    def foreign(self, library, name, arity):
        """Project methods that a call on an object of a library type can enter."""
        key = (library, name, arity)
        if key not in self._foreign:
            self._foreign[key] = list(dict.fromkeys(m for t in self.classes_of_library_type(library) for m in self.declared(t, name, arity)
                                                    if not self.project.methods[m].is_static))
        return self._foreign[key]

    def classes_of_library_type(self, library):
        """Project classes whose objects can stand behind a library type."""
        if library not in self._of_library:
            last, is_full = simple(library), "." in library
            out = self.implementors.get(last, [])
            if is_full:                             # another library can have a type with the same simple name
                out = [t for t in out if not any(x != library and x.endswith("." + last) for x in self._names_of_parents(t))]
            out = out + self.guessed.get(library, [])
            if is_full and library not in self.asked:       # only the library uses the type: the classes that extend something of the same library
                home = library.split(".")[:-1][:3]
                out = out + [t for t in self.unclear if t not in out and any(same_library(x, home) for x in self._names_of_parents(t))]
            self._of_library[library] = out
        return self._of_library[library]

    def _names_of_parents(self, t):
        if t not in self._parent_names:
            parents = [(up, u) for u in self.project.ancestors[t] for up in self.project.types[u].supers]
            self._parent_names[t] = [self.names.library_name(up, u) for up, u in parents]
        return self._parent_names[t]

    def _guess_supertypes(self):
        """class Parser extends LibraryBase, and LibraryBase may well be a LibraryParser: there is no source to look at. The class counts as a
        LibraryParser when it has the methods that the project calls on a LibraryParser."""
        project = self.project
        has = {t: {(name, len(project.methods[m].params)) for u in project.ancestors[t] for name, ms in project.own_methods[u].items() for m in ms
                   if not project.methods[m].is_static} for t in self.unclear}
        for library, asked in self.asked.items():
            asked = {x for x in asked if x[0] not in SAYS_NOTHING}
            if library in COMMON or library in FINAL or library in self._jdk_types or not asked:
                continue
            fit = [t for t in self.unclear if simple(library) not in self.names.library_supers[t] and len(asked & has[t]) >= min(3, len(asked))]
            if len(asked) > 1 or len(fit) <= MAX_GUESSES:
                self.guessed[library] = fit
        self._foreign.clear()
        self._of_library.clear()
        for m, i, library in self._on_library_object:
            if self.guessed.get(library):
                site, call = project.methods[m].calls[i], project.values[m].calls[i]
                self.targets.of_method[m][i] = self.overloads.fitting_in_each_class(m, call, self.foreign(library, site.name, site.arity))


def takes(decl, arity):
    """Can the method be called with this number of arguments? -1 is any number."""
    n = len(decl.params)
    return arity < 0 or n == arity or decl.is_varargs and n - 1 <= arity


def same_library(name, home):
    """Do the packages agree in their first three parts?"""
    package = name.split(".")[:-1]
    return len(package) > 1 and package[:3][:len(home)] == home[:len(package)]
