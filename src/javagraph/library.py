"""Calls that nobody wrote: what a library method or the language itself runs on the objects it is given.

Many calls can run the same long list of methods (every equals of the project), so a list is kept once, as a group.
"""

from collections import defaultdict

from .java import (CALLS_NOTHING, CHANGES_RECEIVER, COMMON, COMPARES_KEYS, FINAL, ITERABLE_METHODS, MAKES_TEXT, STREAM_CALLBACKS, STREAM_METHODS,
                   STREAM_TYPES, SUPERTYPES, WIDER, simple)
from .syntax import CONSTRUCTOR
from .types import FieldPlace, VariablePlace
from .values import SUPER, THIS, UNKNOWN

KEY_METHODS = ("equals", "hashCode", "compareTo")
OBJECT_METHODS = (*KEY_METHODS, "toString")
INVOKERS = ("invoke", "invokeExact", "invokeWithArguments")


class Groups:
    """Lists of methods that are called together, and who can call them. Many calls run the same groups, so such calls are kept in one list, a bundle."""

    def __init__(self):
        self.methods = []                           # group -> its methods
        self.of_method = defaultdict(list)          # method -> groups that hold it
        self.bundles, self.bundles_of = [[]], []    # bundle -> [(method, call)], call is -1 for the language; group -> bundles that run it
        self.of_bundle = [()]                       # bundle -> its groups; bundle 0 runs nothing
        self._ids, self._bundle_ids = {}, {(): 0}

    def id_of(self, methods):
        """Number of the group, -1 for no methods."""
        key = tuple(methods)
        if not key:
            return -1
        if key not in self._ids:
            self._ids[key] = len(self.methods)
            self.methods.append(key)
            self.bundles_of.append([])
            for m in dict.fromkeys(key):
                self.of_method[m].append(self._ids[key])
        return self._ids[key]

    def add_call(self, call, groups):
        """The call can run these groups, -1 is an empty one. Returns the bundle."""
        groups = tuple(g for g in dict.fromkeys(groups) if g >= 0)
        if groups not in self._bundle_ids:
            self._bundle_ids[groups] = len(self.bundles)
            self.bundles.append([])
            self.of_bundle.append(groups)
            for g in groups:
                self.bundles_of[g].append(self._bundle_ids[groups])
        b = self._bundle_ids[groups]
        self.bundles[b].append(call)
        return b

    def callers(self, g):
        return [call for b in self.bundles_of[g] for call in self.bundles[b]]


class Library:
    def __init__(self, project, types, targets, calls):
        self.project, self.types, self.targets, self.calls = project, types, targets, calls
        self.groups = Groups()
        self.run_by_call = {}                       # call -> bundle that the library can run during it
        self.run_by_language = {}                   # method -> bundle run by string concatenation and for-each loops in it
        self.reads_objects = set()                  # methods that read objects from a stream
        self.named = [self._named_classes(f) for f in range(len(project.files))]      # file -> classes that its code names by a literal
        self._annotated = self._annotation_classes()
        self._on_objects, self._entries, self._elements, self._implied, self._single = {}, {}, {}, {}, {}
        self._object_group, self._entry_groups, self._library_objects = {}, {}, {}
        self._known_methods = None
        self._marks_overrides = [any(project.methods[m].is_override for m in project.methods_of(t)) for t in range(len(project.types))]
        self.held = Callbacks(self).classes         # place or call -> project classes whose objects the library object there got and can call
        self._open_libraries()
        self.serializable = [t for t, names in enumerate(project.library_supers) if names & {"Serializable", "Externalizable"}]
        self._streams = {way: self.groups.id_of(self._stream_callbacks(way)) for way in ("read", "write")}
        named = sorted(set().union(*self.named))
        self._constructors_by_name = [m for t in named for m in project.own_methods[t].get(CONSTRUCTOR, ()) if not project.methods[m].is_initializer]
        self._methods_by_name = self._found_by_name(named)
        for m in range(len(project.methods)):
            self._read_method(m)

    # ---------- names in the code ----------
    def _named_classes(self, file):
        project, source, first = self.project, self.project.files[file], self.project.first_type[file]
        out = set()
        for name in source.named_classes:
            t = project.type_id.get(name, -1) if "." in name else -1
            out.add(project.resolve(name, first) if t < 0 and source.types else t)
        return out - {-1}

    def _annotation_classes(self):
        """class -> classes that annotations inside it name: a library creates them."""
        project, out = self.project, {}
        for file, source in enumerate(project.files):
            for k, names in source.annotation_classes.items():
                if k >= 0:
                    t = project.first_type[file] + k
                    out[t] = [x for x in (project.resolve(name, t) for name in names) if x >= 0]
        return out

    def _found_by_name(self, named):
        """Methods that Method.invoke can run: public ones of the named classes, and those whose name is in a text of a file that looks methods up."""
        project = self.project
        texts = set().union(*[source.named_methods for source in project.files])
        out = [m for t in named for m in project.methods_of(t) if project.methods[m].name[0] != "<" and project.methods[m].is_public]
        return out + [m for own in project.own_methods for name in texts & own.keys() for m in own[name]]

    # ---------- libraries that keep the objects ----------
    def _open_libraries(self):
        """A library keeps the project objects it was given and calls them from any of its methods."""
        project, homes = self.project, defaultdict(dict)
        for t in self.calls.unclear:
            for u in project.ancestors[t]:
                for up in project.library_parents(u):
                    home = package_of(self.types.library_name(up, u))
                    if home:
                        homes[home][t] = None
        self.callbacks = {home: list(dict.fromkeys(m for t in ts for m in self.entries(t))) for home, ts in homes.items()}     # library -> project methods
        self.library_of = {}                        # project method -> library that can call it
        for home, ms in self.callbacks.items():
            for m in ms:
                self.library_of.setdefault(m, home)
        self.enters, self.calls_into = {}, defaultdict(list)        # call -> library, library -> calls
        for m, i, name in self.calls.library_calls:
            home = package_of(name)
            if home in self.callbacks:
                self.enters[m, i] = home
                self.calls_into[home].append((m, i))

    # ---------- methods of one class that the library knows ----------
    def entries(self, t):
        """Methods of a class that can override something declared outside the project: those marked @Override, and the others when the class marks none."""
        if t not in self._entries:
            project, out = self.project, {}
            if project.extends_library[t]:
                for u in [*project.ancestors[t], *project.descendants(t)]:
                    if project.extends_library[u]:
                        out.update(dict.fromkeys(m for m in project.methods_of(u) if self._can_override(m)))
            self._entries[t] = list(out)
        return self._entries[t]

    def _can_override(self, m):
        decl = self.project.methods[m]
        return decl.name[0] != "<" and not decl.is_static and (decl.is_override or not self._is_new(m))

    def _is_new(self, m):
        """The class marks its other overrides, this method has no mark, and nothing else says that a library knows it."""
        methods = self.project.methods
        if self._known_methods is None:
            self._known_methods = {x for asked in self.calls.asked.values() for x in asked} | {(d.name, len(d.params)) for d in methods if d.is_override}
        return self._marks_overrides[self.project.method_type[m]] and (methods[m].name, len(methods[m].params)) not in self._known_methods

    def on_objects(self, name, t=-1):
        """equals, hashCode, compareTo, toString or iterator of an object of class t; of any object when the class is not known."""
        key = (name, t)
        if key not in self._on_objects:
            arity = int(name in ("equals", "compareTo"))
            if t < 0:
                methods = self.project.methods
                found = [m for m in self.project.by_name.get(name, ()) if len(methods[m].params) == arity and not methods[m].is_static]
            else:
                declared = self.calls.declared(t, name, arity)
                found = self.calls.versions(t, declared[0]) if declared else self.calls.in_subclasses(t, name, arity)
            self._on_objects[key] = found
        return self._on_objects[key]

    def _iteration(self, t):
        """Methods that a for-each loop over the class runs."""
        out = list(self.on_objects("iterator", t))
        for m in list(out):
            for u in self.types.classes_created(m) | {self.project.method_type[m]}:
                out += [x for name in ("hasNext", "next") for x in self.calls.declared(u, name, 0)]
        return out

    def _stream_callbacks(self, way):
        """Methods that the library runs when it reads or writes objects: by name, and the constructor of a parent that is not serializable."""
        project, out, serializable = self.project, [], set(self.serializable)
        for t in self.serializable:
            for name, arity in STREAM_CALLBACKS[way]:
                out += [m for m in project.own_methods[t].get(name, ()) if len(project.methods[m].params) == arity]
            if way == "read":
                for u in project.ancestors[t]:
                    if u != t and u not in serializable or "Externalizable" in project.library_supers[u]:
                        out += self.calls.constructors(u, 0)
        return list(dict.fromkeys(out))

    # ---------- what the language runs ----------
    def implied(self, m, source):
        """Group of the methods that a ("text", object) or ("elements", object) source runs, -1 when there are none."""
        key = (m, source)
        if key not in self._implied:
            self._implied[key] = self.groups.id_of(self._texts(m, source[1]) if source[0] == "text" else self._elements_of(m, source[1]))
        return self._implied[key]

    def _texts(self, m, shape):
        """toString methods that run when the object becomes text."""
        name, args, scope = self.types.type_of(m, shape)
        if not name or name.rstrip("[]") in WIDER or name in FINAL or name.endswith("[]"):
            return []
        t = self.types.class_named(name, scope, m)
        if t >= 0:
            return self.on_objects("toString", t)
        if name == "Object" or self.types.bounds(name, scope, m):
            return self.on_objects("toString")
        out = list(self.calls.foreign(self.types.library_name(name, scope), "toString", 0))
        for arg in args:
            u = self.types.class_named(arg[0], scope, m) if arg[0] else -1
            out += self.on_objects("toString", u) if u >= 0 else []
        return out

    def _elements_of(self, m, shape):
        """Methods that a for-each loop over the object runs."""
        name, _, scope = self.types.type_of(m, shape)
        if not name or name.endswith("[]"):
            return []
        held = self._held_by(m, shape)
        key = (name, scope, tuple(held))                # many loops go over the same type
        if key not in self._elements:
            t = self.types.class_named(name, scope, m)
            if t >= 0:
                out = self._iteration(t)
            else:
                iterators = self.calls.foreign(self.types.library_name(name, scope), "iterator", 0)
                out = [x for i in iterators for x in [i] + self._iteration(self.project.method_type[i])]
            self._elements[key] = list(dict.fromkeys(out + [x for u in held for x in self.entries(u)]))
        return self._elements[key]

    def _held_by(self, m, shape):
        """Project classes that a library object keeps."""
        if shape[0] == "call":
            return self.held.get((m, shape[1]), ())
        is_name = shape[0] == "local" or shape[0] == "field" and shape[1] == THIS
        return self.held.get(self.types.place(m, shape), ()) if is_name else ()

    # ---------- what a library method runs ----------
    def _read_method(self, m):
        values, found = self.project.values[m], []
        for sources in [s.sources for s in values.statements] + values.conditions + [x for c in values.calls.values() for x in (*c.args, c.receiver_sources)]:
            for source in sources:
                if source[0] in ("text", "elements"):
                    found.append(self.implied(m, source))
        self.run_by_language[m] = self.groups.add_call((m, -1), found)
        for i, call in values.calls.items():
            self.run_by_call[m, i] = self.groups.add_call((m, i), self._run_during(m, i, call))

    def _run_during(self, m, i, call):
        """Groups that the library can run during the call."""
        out = [self._entry_group(t) for t in self.calls.inherited_bodies.get((m, i), ())]
        is_open = (m, i) in self.targets.open
        if self.targets.of(m, i) and not is_open:
            return out
        name = self.project.methods[m].calls[i].name
        out += self._reflection(m, name, call)
        for shape in dict.fromkeys(call.arg_shapes):    # x.put(null, x): the object counts as an argument
            out += self._touched(m, name, shape, is_receiver=shape == call.receiver and shape in (THIS, UNKNOWN))
        if name != CONSTRUCTOR and call.receiver not in call.arg_shapes:
            out += self._touched(m, name, call.receiver, is_receiver=True)
        if call.receiver == SUPER or call.receiver == THIS and is_open:      # the library parent calls what its child overrides
            out.append(self._entry_group(self.project.method_type[m]))
        return out + [self._entry_group(t) for t in self.held.get((m, i), ())]

    def _reflection(self, m, name, call):
        project = self.project
        if name == "newInstance":
            return [self.groups.id_of([x for x in self._constructors_by_name if call.args or not project.methods[x].params])]
        if name not in INVOKERS and name not in STREAM_METHODS:
            return []
        receiver = simple(self.types.type_of(m, call.receiver).name)
        if name in INVOKERS and receiver in ("Method", "MethodHandle"):
            made = self._constructors_by_name if receiver == "MethodHandle" else []
            return [self.groups.id_of(dict.fromkeys(self._methods_by_name + made))]
        if name in STREAM_METHODS and receiver in STREAM_TYPES:
            if STREAM_METHODS[name] == "read":
                self.reads_objects.add(m)
            return [self._streams[STREAM_METHODS[name]]]
        return []

    def _entry_group(self, t):
        if t not in self._entry_groups:
            self._entry_groups[t] = self.groups.id_of(self.entries(t))
        return self._entry_groups[t]

    def _object_groups(self, names, t=-1):
        out = []
        for key in ((name, t) for name in names):
            if key not in self._object_group:
                self._object_group[key] = self.groups.id_of(self.on_objects(*key))
            out.append(self._object_group[key])
        return out

    def _touched(self, m, name, shape, is_receiver):
        """Groups of the methods of one object that the library can run during the call `name`."""
        written, args, scope = self.types.type_of(m, shape)
        if not written and is_receiver and name in OBJECT_METHODS:
            return self._object_groups([name])          # the type is not known: an object of any class
        if not written or written in WIDER or written in FINAL:
            return []
        keys = ("toString",) if name in MAKES_TEXT else KEY_METHODS
        t = self.types.class_named(written, scope, m)
        if t >= 0:
            return self._touched_class(name, t, keys, is_receiver)
        if written == "Object" or self.types.bounds(written, scope, m):
            if is_receiver and name in OBJECT_METHODS:
                return self._object_groups([name])
            return self._object_groups(keys) if name in MAKES_TEXT or name in COMPARES_KEYS else []
        library = self.types.library_name(written, scope)
        return self._touched_library_object(library, is_receiver) + self._touched_elements(m, name, library, args, scope, keys, is_receiver)

    def _touched_class(self, name, t, keys, is_receiver):
        out = [self._entry_group(t)]
        for u in self.project.descendants(t) if self._annotated else ():
            for x in self._annotated.get(u, ()):
                out += [self.groups.id_of(self.project.own_methods[x].get(CONSTRUCTOR, [])), self._entry_group(x)]
        if is_receiver:
            return out + (self._object_groups([name], t) if name in OBJECT_METHODS else [])
        return out + self._object_groups(dict.fromkeys((*keys, "toString")), t)

    def _touched_library_object(self, library, is_receiver):
        """A project class can stand behind the library type."""
        if library in COMMON and is_receiver:
            return []
        if library not in self._library_objects:
            classes = self.calls.classes_of_library_type(library)
            self._library_objects[library] = [self._iterable_group(t) if library in COMMON else self._entry_group(t) for t in classes]
        return self._library_objects[library]

    def _iterable_group(self, t):
        return self.groups.id_of([m for name in ITERABLE_METHODS for m in self.calls.declared(t, name, -1)] + self._iteration(t))

    def _touched_elements(self, m, name, library, args, scope, keys, is_receiver):
        """Methods of the elements of a container."""
        kinds = {library, *SUPERTYPES.get(library, ())}
        if not args and kinds & {"Collection", "Map"}:
            args = (("Object", ()),)
        if name in CALLS_NOTHING or is_receiver and "List" in kinds and name in ("add", "addAll", "get", "set", "put"):
            return []                                   # a list compares its elements only when it looks for one of them
        compares = name in COMPARES_KEYS or name in MAKES_TEXT or name in ("addAll", "putAll", CONSTRUCTOR, "containsAll", "sort")
        out = []
        for arg in args:
            element = arg[0]
            if element == "Object" or element and self.types.bounds(element, scope, m):
                out += self._object_groups(keys) if compares else []
                continue
            t = self.types.class_named(element, scope, m) if element else -1
            if t >= 0:
                out += self._object_groups(keys, t) + [self._entry_group(t)]
            elif element and self.types.library_name(element, scope) not in COMMON:
                out += [self._entry_group(u) for u in self.calls.classes_of_library_type(self.types.library_name(element, scope))]
        return out

    def classes_handed(self, m, shape):
        """Project classes whose methods the library can call on an argument."""
        project, types = self.project, self.types
        name, args, scope = types.type_of(m, shape)
        if name in ("String", "Class") and args and args[0][0]:      # the name of a class: the library can create an object of it
            t = project.type_id.get(args[0][0], -1) if name == "String" else types.class_named(args[0][0], scope, m)
            return self._single.setdefault(t, [t]) if t >= 0 and project.extends_library[t] else ()
        if not name or name in WIDER or name in FINAL:
            return ()
        t = types.class_named(name, scope, m)
        if t >= 0:
            return [u for u in project.descendants(t) if project.extends_library[u]]
        library = types.library_name(name, scope)
        return self.calls.classes_of_library_type(library) if library not in COMMON else ()


class Callbacks:
    """Follows library objects from the call that gave them a project object to every place that holds them: the library can call the object from there.
    A place is a FieldPlace, a VariablePlace, a call (method, index) or the result ("result", method). Sets of classes are bits of a number."""

    def __init__(self, library):
        self.library, self.project, self.types, self.targets = library, library.project, library.types, library.targets
        self.bits, self.flows = defaultdict(int), defaultdict(set)
        self._bits_of = {}
        for m in range(len(self.project.methods)):
            for i, call in self.project.values[m].calls.items():
                self._read_call(m, i, call)
            self._read_assignments(m)
        self._spread()
        lists = {b: [t for t in range(b.bit_length()) if b >> t & 1] for b in set(self.bits.values())}
        self.classes = {place: lists[b] for place, b in self.bits.items() if b}

    def _place(self, m, holder):
        return (m, holder[1]) if holder[0] == "call" else self.types.place(m, holder)

    def _read_call(self, m, i, call):
        targets = self.targets.of(m, i)
        if targets and (m, i) not in self.targets.open:
            for t in targets:
                self.flows["result", t].add((m, i))
                params = self.project.values[t].params
                for k, holder in enumerate(call.arg_holders if params else ()):
                    place = self._place(m, holder) if holder else None
                    if place:
                        self.flows[place].add(VariablePlace(t, params[min(k, len(params) - 1)]))
            return
        for shape in call.arg_shapes:
            handed = self.library.classes_handed(m, shape)
            if handed:
                self.bits[m, i] |= self._as_bits(handed)
        for holder in (*call.arg_holders, call.receiver_holder):
            place = self._place(m, holder) if holder else None
            if place:
                self.flows[place].add((m, i))
        holder = call.receiver_holder
        if holder and (call.is_statement or call.name.startswith(CHANGES_RECEIVER)):
            place = self._place(m, holder)
            if place:
                self.flows[m, i].add(place)

    def _read_assignments(self, m):
        values = self.project.values[m]
        assigned = [(self.types.place(m, ("field", w.owner, w.name)), w.sources) for w in values.writes]
        assigned += [(VariablePlace(m, name), a.sources) for name, found in values.assignments.items() for a in found]
        assigned += [(("result", m), a.sources) for a in values.returns]
        for place, sources in assigned:
            for source in sources if place else ():
                if source[0] in ("call", "local", "field"):
                    origin = self._place(m, source)
                    if origin:
                        self.flows[origin].add(place)

    def _as_bits(self, classes):
        """The same list of classes is asked for many times."""
        key = id(classes)
        if key not in self._bits_of:
            self._bits_of[key] = classes, sum(1 << t for t in set(classes))
        return self._bits_of[key][1]

    def _spread(self):
        front, fit = list(self.bits), {}
        while front:
            place = front.pop()
            for to in self.flows.get(place, ()):
                if self.bits[place] & ~self.bits[to]:
                    if to not in fit:
                        fit[to] = self._can_hold(to)
                    if fit[to]:
                        self.bits[to] |= self.bits[place]
                        front.append(to)

    def _can_hold(self, place):
        """Is it a place for a library object?"""
        project, m = self.project, -1
        if isinstance(place, FieldPlace):
            name, scope = project.types[place.owner].fields[place.name].name, place.owner
        elif isinstance(place, VariablePlace):
            m = place.method
            name, _, scope = self.types.type_of(m, ("local", place.name))
        elif place[0] == "result":
            m = place[1]
            name, scope = project.methods[m].returns.name, project.method_type[m]
        else:
            return True
        return name not in WIDER and name not in FINAL and name != "void" and (not name or self.types.class_named(name, scope, m) < 0)


def package_of(name):
    """First three parts of the package of a library type, '' for the standard library."""
    return ".".join(name.split(".")[:-1][:3]) if name.count(".") > 1 else ""
