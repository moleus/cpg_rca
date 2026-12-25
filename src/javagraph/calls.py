"""Which methods of the project a call can enter: visible declarations, overloads by the types of the arguments, overrides in subtypes."""

from collections import defaultdict

from .java import BOXES, COMMON, FINAL, SUPERTYPES, WIDER, simple
from .syntax import CONSTRUCTOR
from .types import LAMBDA, Typed
from .values import METHOD_REFERENCE, NULL, SUPER, THIS, UNKNOWN

NO, BY_BOXING, MAYBE, YES = range(4)            # can a parameter take an argument
COMPARISONS = (("equals", 1), ("hashCode", 0), ("compareTo", 1))
ON_EVERY_OBJECT = ("toString", "getClass", "clone", "notify", "notifyAll", "wait")
SAYS_NOTHING = ("equals", "hashCode", "toString", "close", "getClass")      # methods that do not tell library types apart


class Calls:
    def __init__(self, project, types, targets):
        self.project, self.types, self.targets = project, types, targets
        self.implementors = defaultdict(list)       # simple name of a library type -> project classes that have it as a supertype
        for t, names in enumerate(project.library_supers):
            for name in names:
                self.implementors[name].append(t)
        self.unclear = [t for t, names in enumerate(project.library_supers) if any(x not in SUPERTYPES and x not in COMMON and x != "Enum" for x in names)]
        self.guessed = {}                           # library type -> project classes that are probably of this type
        self.library_calls = []                     # (method, call, library type)
        self.asked = defaultdict(set)               # library type -> {(method, number of arguments)} that the project calls on it
        self.inherited_bodies = {}                  # call -> project classes whose method is inherited from a library class
        self._on_library_object = []                # (method, call, library type)
        self._declared, self._versions, self._library_bodies, self._foreign, self._of_library = {}, {}, {}, {}, {}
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
        if call.receiver == THIS and name != CONSTRUCTOR:
            return self._find_own(m, i, call, name, arity)
        found = self.types.type_of(m, call.receiver)
        t = self.types.class_named(found.name, found.scope, m) if found.name and found.scope >= 0 else -1
        if name == CONSTRUCTOR:
            if t >= 0:
                return self.fitting(m, call, self.constructors(t, arity))
            if found.name:
                self.library_calls.append((m, i, self.types.library_name(found.name, found.scope)))
            return []
        if found.name.endswith("[]"):
            return []
        if t >= 0:
            return self._find_in_class(m, i, call, t, name, arity)
        if found.name and found.name not in ("Object", LAMBDA) and not self.types.bounds(found.name, found.scope, m):
            library = self.types.library_name(found.name, found.scope)
            self.targets.open.add((m, i))
            self.asked[library].add((name, arity))
            self._on_library_object.append((m, i, library))
            self.library_calls.append((m, i, library))
            return self.fitting(m, call, self.foreign(library, name, arity))
        if arity >= 0 and name not in ON_EVERY_OBJECT and (name, arity) not in COMPARISONS:
            return self.fitting(m, call, self._all_named(name, arity, 60 if found.name else 6))      # the type is not known
        return []

    def _find_own(self, m, i, call, name, arity):
        """A bare name: a method of the classes around, a static import, or a method inherited from a library class."""
        project, here = self.project, self.project.method_type[m]
        around = [here]
        while project.outer[around[-1]] >= 0:
            around.append(project.outer[around[-1]])
        for t in around:
            if self.declared(t, name, -1):
                found = self.declared(t, name, arity)
                if project.extends_library[t] and not self._suits(m, call, found):
                    break                           # the library parent has one more method with this name
                return self._choose(m, i, call, t, found)
        members, wildcard = project.static_imports[project.method_file[m]]
        for cls in [members[name]] if name in members else wildcard:
            t = self.types.static_owner(cls)
            if t >= 0 and self.declared(t, name, arity):
                return self._choose(m, i, call, t, self.declared(t, name, arity))
        for t in around:
            if project.extends_library[t]:
                self._enter_library(m, i, t)
                return self._fitting_or_none(m, call, self.in_subclasses(t, name, arity))
        return []

    def _find_in_class(self, m, i, call, t, name, arity):
        found, extends_library = self.declared(t, name, arity), self.project.extends_library[t]
        is_virtual = call.receiver != SUPER
        if found and not (extends_library and not self._suits(m, call, found)):
            return self._choose(m, i, call, t, found) if is_virtual else list(self.fitting(m, call, found))
        if extends_library:
            self._enter_library(m, i, t)
        return self._fitting_or_none(m, call, self.in_subclasses(t, name, arity) if is_virtual else [])

    def _enter_library(self, m, i, t):
        """The call runs a method that the project class inherited from a library class."""
        self.targets.open.add((m, i))
        for u in self.project.ancestors[t]:
            self.library_calls += [(m, i, self.types.library_name(up, u)) for up in self.project.library_parents(u)]

    # ---------- declarations and overrides ----------
    def declared(self, t, name, arity):
        """Methods with this name that an object of class t has: the nearest declaration of every signature."""
        key = (t, name, arity)
        if key not in self._declared:
            out = []
            for u in self.project.ancestors[t]:
                for m in self.project.own_methods[u].get(name, ()):
                    if self._takes(m, arity) and not any(self._same_signature(m, x) for x in out):
                        out.append(m)
            self._declared[key] = out
        return self._declared[key]

    def _takes(self, m, arity):
        params = self.project.methods[m].params
        return arity < 0 or len(params) == arity or bool(params) and params[-1].endswith("[]") and len(params) - 1 <= arity

    def _same_signature(self, upper, lower):
        """Does the lower method override the upper one?"""
        project = self.project
        a, b = project.methods[upper].params, project.methods[lower].params
        if a == b:
            return True
        t_upper, t_lower = project.method_type[upper], project.method_type[lower]
        if len(a) != len(b) or t_upper == t_lower:
            return False
        plain = lambda m: [simple(p) for p in project.methods[m].params]
        a, b, name = plain(upper), plain(lower), project.methods[upper].name
        if a == b:
            return True
        bounds = self.types.bounds
        if not all(x == y or x not in WIDER and y not in WIDER and (bounds(x, t_upper, upper) or bounds(y, t_lower, lower)) for x, y in zip(a, b)):
            return False
        # A type variable fits everything: an exact match with another overload is the better answer.
        others = lambda t, m: [plain(x) for x in project.own_methods[t].get(name, ()) if x != m]
        return b not in others(t_upper, upper) and a not in others(t_lower, lower)

    def constructors(self, t, arity):
        """What `new` runs. A class without a constructor runs its field initializers and the constructor of its superclass."""
        project = self.project
        own = project.own_methods[t].get(CONSTRUCTOR, ())
        written = [m for m in own if not project.methods[m].is_initializer]
        if written:
            return [m for m in written if self._takes(m, arity)]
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
            project, decl = self.project, self.project.methods[m]
            out, in_library = {m: None}, []
            if not decl.is_static and decl.name != CONSTRUCTOR:
                line, tree = project.ancestors[t], project.descendants(t)
                for u in tree:
                    own = [x for x in project.own_methods[u].get(decl.name, ()) if self._same_signature(m, x)]
                    out.update(dict.fromkeys(own))
                    if own:
                        continue
                    if not project.is_interface(u) and self._body_in_library(u, m):
                        in_library.append(u)
                    for up in project.supers[u]:        # the body comes from a parent that is not related to t
                        if up not in tree and up not in line:
                            out.update(dict.fromkeys([x for x in self.declared(up, decl.name, len(decl.params)) if self._same_signature(m, x)][:1]))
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
            if any(self._same_signature(m, x) and not project.methods[x].is_abstract for x in project.own_methods[u].get(name, ())):
                return False
            if decl.kind in ("class", "anonymous") and decl.supers and project.resolve(decl.supers[0], u) < 0:
                return simple(decl.supers[0]) not in ("Object", "Serializable", "Comparable", "Runnable", "Cloneable")
        return False

    def in_subclasses(self, t, name, arity):
        """The method is inherited from a library class; its other bodies are in the project subclasses."""
        return list(dict.fromkeys(m for u in self.project.descendants(t) for m in self.declared(u, name, arity) if not self.project.methods[m].is_static))

    def _all_named(self, name, arity, limit):
        """All methods with this name, when there are few of them."""
        found = [m for m in self.project.by_name.get(name, ()) if len(self.project.methods[m].params) == arity]
        return found if len(found) <= limit else []

    # ---------- overloads ----------
    def _choose(self, m, i, call, t, found):
        """The overloads that accept the arguments, with their overrides."""
        found = [(x, self.versions(t, x)) for x in self.fitting(m, call, found)]
        for x, _ in found:
            if (t, x) in self._library_bodies:
                self.inherited_bodies[m, i] = self._library_bodies[t, x]
        return found[0][1] if len(found) == 1 else list(dict.fromkeys(v for _, versions in found for v in versions))

    def _suits(self, m, call, found):
        """Can at least one of the methods take the arguments?"""
        if call.name == METHOD_REFERENCE:
            return True
        given = [self.types.type_of(m, x) for x in call.arg_shapes]
        return any(self._rank(m, call, given, x) for x in found)

    def _fitting_or_none(self, m, call, found):
        return self.fitting(m, call, found) if self._suits(m, call, found) else []

    def fitting(self, m, call, found):
        """Of the methods with one name those that accept the arguments; the most specific one when the types of all arguments are known."""
        methods = self.project.methods
        always = [x for x in found if methods[x].is_initializer]
        if always:
            return always + self.fitting(m, call, [x for x in found if x not in always])
        if call.name == METHOD_REFERENCE or len({methods[x].params for x in found}) < 2:
            return found
        given = [self.types.type_of(m, x) for x in call.arg_shapes]
        ranks = {x: rank for x in found if (rank := self._rank(m, call, given, x))}
        if not ranks:
            return found
        if not all(g.name or shape == NULL for g, shape in zip(given, call.arg_shapes)):
            return list(ranks)
        best = max(ranks.values())
        fit = [x for x, rank in ranks.items() if rank == best]
        return [x for x in fit if not any(self._more_specific(y, x) for y in fit if y != x)] or fit

    def _rank(self, m, call, given, target):
        """NO when the method cannot take the arguments, YES when it surely can."""
        params, n = self.project.methods[target].params, len(call.arg_shapes)
        takes_any_number = bool(params) and params[-1].endswith("[]")
        if len(params) == n:
            rank = min((self._accepts(m, *x, target) for x in zip(call.arg_shapes, given, params)), default=YES)
            if rank or not takes_any_number:
                return rank
        if not takes_any_number or n < len(params) - 1:
            return NO
        fixed = len(params) - 1
        spread = params[:fixed] + (params[-1][:-2],) * (n - fixed)
        return min([BY_BOXING] + [self._accepts(m, *x, target) for x in zip(call.arg_shapes, given, spread)])

    def _more_specific(self, a, b):
        """Is every parameter of a a proper subtype of the parameter of b, or the same?"""
        project = self.project
        params_a, params_b = project.methods[a].params, project.methods[b].params
        if len(params_a) != len(params_b) or params_a == params_b:
            return False
        t_a, t_b = project.method_type[a], project.method_type[b]
        return all(x == y or self._accepts(a, UNKNOWN, Typed(x, (), t_a), y, b) == YES and self._accepts(b, UNKNOWN, Typed(y, (), t_b), x, a) != YES
                   for x, y in zip(params_a, params_b))

    def _accepts(self, m, shape, given, param, target):
        """Can the parameter of the target take an argument of method m: NO, BY_BOXING, MAYBE or YES."""
        name, _, scope = given
        if shape == NULL:
            return NO if param in WIDER else YES
        if not name or name == LAMBDA:
            is_code = name == LAMBDA or shape[0] == "lambda"
            return NO if is_code and (param in WIDER or param in FINAL or param.endswith("[]")) else MAYBE
        name = simple(name) if name[:1].islower() else name
        param = simple(param) if param[:1].islower() else param
        t_target = self.project.method_type[target]
        if param == name and (name in WIDER or name in FINAL):
            return YES
        limit = self.types.bounds(param, t_target, target)
        if param == "Object" or limit and not param.endswith("[]"):
            if param != "Object" and limit != ("Object",) and name not in WIDER:
                return YES if any(x == param or self._accepts(m, shape, given, x, target) for x in limit) else NO
            return BY_BOXING if name in WIDER else YES
        if name in WIDER:
            boxed = BOXES.get(param) == name or param in ("Number", "Comparable", "Serializable")
            return YES if param in WIDER[name] else BY_BOXING if boxed else NO
        if param in WIDER:
            if name in BOXES and (BOXES[name] == param or param in WIDER[BOXES[name]]):
                return BY_BOXING
            return MAYBE if self.types.bounds(name, scope, m) else NO
        if name in FINAL:
            return YES if param in FINAL[name] else NO
        if name.endswith("[]") or param.endswith("[]"):
            return self._accepts_array(m, shape, name, scope, param, target)
        return self._accepts_object(m, name, scope, param, t_target)

    def _accepts_array(self, m, shape, name, scope, param, target):
        if name.endswith("[]") and param.endswith("[]"):
            x, y = name[:-2], param[:-2]
            if x in WIDER or y in WIDER:
                return YES if x == y else NO
            return self._accepts(m, shape, Typed(x, (), scope), y, target)
        if name == "Object" or self.types.bounds(name, scope, m):
            return MAYBE
        return YES if param in ("Cloneable", "Serializable") else NO

    def _accepts_object(self, m, name, scope, param, t_target):
        """Both are classes: of the project, where the supertypes are known, or of a library."""
        given, wanted = self.types.class_named(name, scope, m), self.project.resolve(param, t_target)
        if given >= 0 and wanted >= 0:
            return YES if wanted in self.project.ancestors[given] else NO
        wanted_name = simple(param)
        if given >= 0:
            supers = self.project.library_supers[given]
            if wanted_name in supers:
                return YES
            all_known = all(x in SUPERTYPES for x in supers) and wanted_name not in ("Serializable", "Cloneable", "RandomAccess")
            return NO if param in FINAL or all_known else MAYBE
        if self.types.bounds(name, scope, m):
            return MAYBE
        name = simple(name)
        if wanted >= 0:
            return NO if name in SUPERTYPES or name == "Object" else MAYBE
        if name == wanted_name or wanted_name in SUPERTYPES.get(name, ()):
            return YES
        return NO if param in FINAL or name == "Object" or name in SUPERTYPES and wanted_name in SUPERTYPES else MAYBE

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
                out = [t for t in out if not any(x != library and x.endswith("." + last) for x in self._library_parent_names(t))]
            out = out + self.guessed.get(library, [])
            if is_full and library not in self.asked:       # only the library uses the type: the classes that extend something of the same library
                home = library.split(".")[:-1][:3]
                out = out + [t for t in self.unclear if t not in out and any(same_library(x, home) for x in self._library_parent_names(t))]
            self._of_library[library] = out
        return self._of_library[library]

    def _library_parent_names(self, t):
        return [self.types.library_name(up, u) for u in self.project.ancestors[t] for up in self.project.types[u].supers]

    def _guess_supertypes(self):
        """class Parser extends LibraryBase, and LibraryBase may well be a LibraryParser: there is no source to look at. The class counts as a
        LibraryParser when it has the methods that the project calls on a LibraryParser."""
        project = self.project
        has = {t: {(name, len(project.methods[m].params)) for u in project.ancestors[t] for name, ms in project.own_methods[u].items() for m in ms
                   if not project.methods[m].is_static} for t in self.unclear}
        for library, asked in self.asked.items():
            asked = {x for x in asked if x[0] not in SAYS_NOTHING}
            if library in COMMON or library in FINAL or not asked:
                continue
            fit = [t for t in self.unclear if simple(library) not in project.library_supers[t] and len(asked & has[t]) >= min(3, len(asked))]
            if len(asked) > 1 or len(fit) <= 12:
                self.guessed[library] = fit
        self._foreign.clear()
        self._of_library.clear()
        for m, i, library in self._on_library_object:
            if self.guessed.get(library):
                site, call = project.methods[m].calls[i], project.values[m].calls[i]
                self.targets.of_method[m][i] = self.fitting(m, call, self.foreign(library, site.name, site.arity))


def same_library(name, home):
    """Do the packages agree in their first three parts?"""
    package = name.split(".")[:-1]
    return len(package) > 1 and package[:3][:len(home)] == home[:len(package)]
