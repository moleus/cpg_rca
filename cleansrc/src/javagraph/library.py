"""Calls that nobody wrote: what a library method or the language itself runs on the objects it is given.

Many calls can run the same long list of methods (every equals of the project), so a list is kept once, as a group.
"""

from collections import defaultdict

from .expressions import THIS, UNKNOWN
from .flows import held_by_library_objects
from .java import (ACCESSOR, CALLS_NOTHING, COMMON, FINAL, ITERABLE_METHODS, MAKES_TEXT, SERIALIZERS, SETTER, STREAM_CALLBACKS, STREAM_HOOKS, STREAM_METHODS,
                   STREAM_TYPES, USES_CLASS_NAME, WIDER)
from .jdk import simple
from .syntax import CONSTRUCTOR

KEY_METHODS = ("equals", "hashCode", "compareTo")
OBJECT_METHODS = (*KEY_METHODS, "toString")
INVOKERS = ("invoke", "invokeExact", "invokeWithArguments")
LIST_ACCESS = ("add", "addAll", "get", "set", "put")        # a list compares its elements only when it looks for one of them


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
        g = self._ids.setdefault(key, len(self.methods))        # looked up once: the hash of a tuple reads all its methods
        if g == len(self.methods):
            self.methods.append(key)
            self.bundles_of.append([])
            for m in dict.fromkeys(key):
                self.of_method[m].append(g)
        return g

    def bundle(self, groups, more=()):
        """Number of the bundle for calls that can run these groups, -1 is an empty one, and more, which are distinct and not empty."""
        groups = (*(g for g in dict.fromkeys(groups) if g >= 0 and g not in more), *more)
        b = self._bundle_ids.setdefault(groups, len(self.bundles))
        if b == len(self.bundles):
            self.bundles.append([])
            self.of_bundle.append(groups)
            for g in groups:
                self.bundles_of[g].append(b)
        return b

    def add_call(self, call, bundle):
        self.bundles[bundle].append(call)
        return bundle

    def callers(self, g):
        return [call for b in self.bundles_of[g] for call in self.bundles[b]]


class Library:
    def __init__(self, types, targets, calls, flows):
        self.types, self.targets, self.calls = types, targets, calls
        self.names, self.project = types.names, types.project
        self.groups = Groups()
        self.run_by_call = {}                       # call -> bundle that the library can run during it
        self.run_by_language = {}                   # method -> bundle run by string concatenation and for-each loops in it
        self.language_calls = {}                    # method -> (conditions, last line) of the places where the language runs them
        self.reads_objects = set()                  # methods that read objects from a stream
        self.named = [self._named_classes(f) for f in range(len(self.project.files))]      # file -> classes that its code names by a literal
        self._annotated = self._annotation_classes()
        self._on_objects, self._entries, self._elements, self._implied, self._single = {}, {}, {}, {}, {}
        self._object_group, self._entry_groups, self._library_objects = {}, {}, {}
        self._entries_of_held, self._bundle_of_held, self._group_by_name = {}, {}, {}
        self._known_methods = None
        self._marks_overrides = [any(self.project.methods[m].is_override for m in self.project.methods_of(t)) for t in range(len(self.project.types))]
        self.serializable = [t for t, names in enumerate(self.names.library_supers) if names & {"Serializable", "Externalizable"}]
        self._is_serializable = set(self.serializable)
        # place or call -> project classes whose objects the library object there got and can call
        self.held = held_by_library_objects(flows, self.classes_handed)

    def read_calls(self):
        """The second half: it needs the calls that run functions."""
        project = self.project
        self._open_libraries()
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
        """Methods that Method.invoke can run: public ones of the named classes, and those whose name is in a text when any file looks methods up."""
        project = self.project
        looks_up = any(source.looks_up_methods for source in project.files)
        texts = set().union(*[source.named_methods for source in project.files]) if looks_up else set()
        out = [m for t in named for m in project.methods_of(t) if project.methods[m].name[0] != "<" and project.methods[m].is_public]
        return out + [m for own in project.own_methods for name in texts & own.keys() for m in own[name]]

    # ---------- libraries that keep the objects ----------
    def _open_libraries(self):
        """A library keeps the project objects it was given and calls them from any of its methods."""
        homes = defaultdict(dict)
        for t in self.calls.unclear:
            for parent in self.names.library_parents(t):
                home = package_of(self.names.library_name(parent.name, parent.scope))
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
                        out.update(dict.fromkeys(m for m in project.methods_of(u) if self._is_known(m) and self._is_visible(m)))
            self._entries[t] = list(out)
        return self._entries[t]

    def _is_known(self, m):
        """Does the library know a method like this one? The mark, the names of other marked methods and the table of the JDK tell."""
        decl, t = self.project.methods[m], self.project.method_type[m]
        if decl.name[0] == "<" or decl.is_static:
            return False
        return decl.is_override or not self._is_new(m) or not self.names.has_unknown_parent(t) and self.types.jdk.overrides_library(m)

    def _is_new(self, m):
        """The class marks its other overrides, this method has no mark, and nothing else says that a library knows it."""
        methods = self.project.methods
        if self._known_methods is None:
            self._known_methods = {x for asked in self.calls.asked.values() for x in asked} | {(d.name, len(d.params)) for d in methods if d.is_override}
        return self._marks_overrides[self.project.method_type[m]] and (methods[m].name, len(methods[m].params)) not in self._known_methods

    def _is_visible(self, m):
        """Can the method that a library calls on an object be this one? A library does not see every method."""
        decl, t = self.project.methods[m], self.project.method_type[m]
        if (decl.name, len(decl.params)) in STREAM_HOOKS and t in self._is_serializable:
            return False                                    # only an object stream runs it
        if decl.is_annotated:
            return True                                     # a framework can call it by reflection
        if decl.is_private:                                 # it overrides nothing (JLS 8.4.8), but Jackson calls private setters
            return len(decl.params) == 1 and SETTER.fullmatch(decl.name) is not None
        if decl.is_package and not self.project.is_interface(t):
            parent = self.names.library_superclass(t)       # only a class of the same package can call it, and that is no class of java.*
            return parent is not None and not self.names.is_standard(parent.name, parent.scope)
        return ACCESSOR.fullmatch(decl.name) is not None or self.types.jdk.overrides_library(m)

    def on_objects(self, name, t=-1):
        """equals, hashCode, compareTo, toString or iterator of an object of class t; of any object when the class is not known."""
        key = (name, t)
        if key not in self._on_objects:
            project, arity = self.project, int(name in ("equals", "compareTo"))
            if t < 0:
                found = [m for m in project.by_name.get(name, ()) if len(project.methods[m].params) == arity and not project.methods[m].is_static]
            else:
                declared = self.calls.declared(t, name, arity)
                found = self.calls.versions(t, declared[0]) if declared else self.calls.in_subclasses(t, name, arity)
                if not declared and project.types[t].kind == "record" and name != "compareTo":
                    found = found + self._on_components(name, t)
            self._on_objects[key] = found
        return self._on_objects[key]

    def _on_components(self, name, record):
        """A record without the method calls it on every component, and so does a record among the components."""
        project, records, seen, out = self.project, [record], {record}, []
        while records:
            r = records.pop()
            left = list(project.types[r].fields.values())
            while left:
                written, args = left.pop()[:2]
                t = self.names.class_named(written, r) if written else -1
                if t >= 0 and project.types[t].kind == "record" and not self.calls.declared(t, name, int(name == "equals")):
                    if t not in seen:
                        seen.add(t)
                        records.append(t)
                elif t >= 0:
                    out += self.on_objects(name, t)
                elif written == "Object" or written and self.names.bounds(written, r):
                    out += self.on_objects(name)
                left += args
        return list(dict.fromkeys(out))

    def _iteration(self, t):
        """Methods that a for-each loop over the class runs."""
        out = list(self.on_objects("iterator", t))
        for m in list(out):
            for u in self.types.classes_created(m) | {self.project.method_type[m]}:
                out += [x for name in ("hasNext", "next") for x in self.calls.declared(u, name, 0)]
        return out

    def _stream_callbacks(self, way):
        """Methods that the library runs when it reads or writes objects: by name, and the constructor of a parent that is not serializable."""
        project, out = self.project, []
        for t in self.serializable:
            for name, arity in STREAM_CALLBACKS[way]:
                out += [m for m in project.own_methods[t].get(name, ()) if len(project.methods[m].params) == arity]
            if way == "read":
                for u in project.ancestors[t]:
                    if u != t and u not in self._is_serializable or "Externalizable" in self.names.library_supers[u]:
                        out += self.calls.constructors(u, 0)
        return list(dict.fromkeys(out))

    # ---------- what the language runs ----------
    def implied(self, m, source):
        """Group of the methods that a ("text", object) or ("elements", object) source runs, -1 when there are none."""
        key = (m, source)
        if key not in self._implied:
            self._implied[key] = self.groups.id_of(self._texts(m, source[1])) if source[0] == "text" else self._elements_of(m, source[1])
        return self._implied[key]

    def _texts(self, m, shape):
        """toString methods that run when the object becomes text."""
        if shape[0] == "choice":
            return list(dict.fromkeys(x for each in shape[1] for x in self._texts(m, each)))
        name, args, scope = self.types.type_of(m, shape)
        if not name or name.rstrip("[]") in WIDER or name in FINAL or name.endswith("[]"):
            return []
        t = self.names.class_named(name, scope, m)
        if t >= 0:
            out = self.on_objects("toString", t)
            if not self.calls.declared(t, "toString", 0):   # an inherited text: of the library parent, or of Object with hashCode
                out = out + (self.entries(t) if self.names.library_superclass(t) else self.on_objects("hashCode", t))
            return out
        if name == "Object" or self.names.bounds(name, scope, m):
            return self.on_objects("toString")
        out, left = list(self.calls.foreign(self.names.library_name(name, scope), "toString", 0)), list(args)
        while left:                                         # a library object shows everything it holds, at any depth
            arg = left.pop()
            u = self.names.class_named(arg[0], scope, m) if arg[0] else -1
            out += self.on_objects("toString", u) if u >= 0 else []
            left += arg[1]
        return out

    def _elements_of(self, m, shape):
        """Group of the methods that a for-each loop over the object runs, -1 when there are none."""
        name, _, scope = self.types.type_of(m, shape)
        if not name or name.endswith("[]"):
            return -1
        held = self._held_by(m, shape)
        key = (name, scope, tuple(held))                    # many loops go over the same type
        if key not in self._elements:
            self._elements[key] = self.groups.id_of(dict.fromkeys(self._find_elements(self.names.class_named(name, scope, m), name, scope, held)))
        return self._elements[key]

    def _find_elements(self, t, name, scope, held):
        if t >= 0:
            out = self._iteration(t)
            if not self.calls.declared(t, "iterator", 0) and self.names.library_superclass(t):
                return out + self.entries(t)                # the iterator of the parent calls what is overridden
        else:
            library = self.names.library_name(name, scope)
            out = [x for i in self.calls.foreign(library, "iterator", 0) for x in [i] + self._iteration(self.project.method_type[i])]
            held = [*held, *(u for u in self.calls.classes_of_library_type(library) if self.names.library_superclass(u))]
        return out + [x for u in held for x in self.entries(u)]

    def _held_by(self, m, shape):
        """Project classes that a library object keeps."""
        if shape[0] == "call":
            return self.held.get((m, shape[1]), ())
        is_name = shape[0] == "local" or shape[0] == "field" and shape[1] == THIS
        return self.held.get(self.types.place(m, shape), ()) if is_name else ()

    # ---------- what a library method runs ----------
    def _read_method(self, m):
        values, found, conditions, last = self.project.values[m], [], {}, 0
        for sources, around, line in self._values_with_places(values):
            implied = [s for s in sources if s[0] in ("text", "elements")]
            if implied:
                found += [self.implied(m, s) for s in implied]
                conditions.update(dict.fromkeys(around))    # what decides the place decides whether the language makes the call
                last = max(last, line)
        self.language_calls[m] = tuple(conditions), last
        self.run_by_language[m] = self.groups.add_call((m, -1), self.groups.bundle(found))
        for i, call in values.calls.items():
            self.run_by_call[m, i] = self.groups.add_call((m, i), self._bundle_of(*self._run_during(m, i, call)))

    @staticmethod
    def _values_with_places(values):
        """(sources, conditions, line)"""
        for s in values.statements:
            yield s.sources, s.conditions, s.end
        for found in values.assignments.values():
            yield from found
        for call in values.calls.values():
            for sources in (*call.args, call.receiver_sources):
                yield sources, call.conditions, call.line
        for sources in values.conditions:
            yield sources, (), 0

    def _bundle_of(self, groups, held):
        """Bundle of the groups and of the entries of the classes that the library object holds. Many calls have the same list of such classes."""
        if id(held) not in self._entries_of_held:
            self._entries_of_held[id(held)] = dict.fromkeys(g for g in map(self._entry_group, held) if g >= 0)
        key = tuple(groups), id(held)
        if key not in self._bundle_of_held:
            self._bundle_of_held[key] = self.groups.bundle(groups, self._entries_of_held[id(held)])
        return self._bundle_of_held[key]

    def _run_during(self, m, i, call):
        """(groups that the library can run during the call, classes whose objects the library object holds)"""
        out = [self._entry_group(t) for t in self.calls.inherited_bodies.get((m, i), ())]
        if not self.targets.is_library(m, i):
            return out, ()
        name, has_no_target, is_super = self.project.methods[m].calls[i].name, not self.targets.of(m, i), call.receiver[0] == "super"
        out += self._reflection(m, name, call)
        if has_no_target:
            out += self._serialization(m, name, call)
        for shape in dict.fromkeys(call.arg_shapes):        # x.put(null, x): the object counts as an argument
            out += self._touched(m, name, shape, is_receiver=shape == call.receiver and shape in (THIS, UNKNOWN))
        if name != CONSTRUCTOR and not is_super and call.receiver not in call.arg_shapes:
            out += self._touched(m, name, call.receiver, is_receiver=True)
        if is_super or call.receiver == THIS and (m, i) in self.targets.open:       # the library parent calls what its child overrides
            out.append(self._entry_group(self.project.method_type[m]))
        if name not in USES_CLASS_NAME:
            named = (self._named_class(m, shape) for shape in call.arg_shapes)
            out += [self.groups.id_of(self.project.own_methods[t].get(CONSTRUCTOR, ())) for t in named if t >= 0]
        return out, self.held.get((m, i), ())

    def _run_by_name(self, name, with_all):
        """Group of what newInstance runs, with_all: also constructors with parameters; or invoke, with_all: also constructors."""
        if (name, with_all) not in self._group_by_name:
            made = self._constructors_by_name
            if name == "newInstance":
                found = made if with_all else [m for m in made if not self.project.methods[m].params]
            else:
                found = dict.fromkeys(self._methods_by_name + made if with_all else self._methods_by_name)
            self._group_by_name[name, with_all] = self.groups.id_of(found)
        return self._group_by_name[name, with_all]

    def _reflection(self, m, name, call):
        if name == "newInstance":
            return [self._run_by_name(name, bool(call.args))]
        receiver = self.types.type_of(m, call.receiver) if name in INVOKERS or name in STREAM_METHODS else None
        if name in INVOKERS and simple(receiver.name) in ("Method", "MethodHandle"):
            return [self._run_by_name("invoke", receiver.name.endswith("MethodHandle"))]
        if name in STREAM_METHODS:
            t = self.names.class_of(receiver, m)
            kinds = self.names.library_supers[t] if t >= 0 else {simple(receiver.name)}
            if not receiver.name or kinds & STREAM_TYPES:   # an object of unknown type can be a stream
                return self._use_stream(m, STREAM_METHODS[name])
        return []

    def _use_stream(self, m, way):
        if way == "read":
            self.reads_objects.add(m)
        return [self._streams[way]]

    def _serialization(self, m, name, call):
        """Objects written and read without a stream of the program: SerializationUtils.clone, MarshalledObject.get, a call of a library that gets an object."""
        owner = self.types.type_of(m, call.receiver) if call.receiver != THIS else None
        kind, out = simple(owner.name) if owner else "", []
        reads, writes = name in ("get", "getObject"), name == CONSTRUCTOR
        if kind not in SERIALIZERS:
            reads = writes = "serializ" in f"{name} {kind}".lower()
        if reads:
            is_reader = "deserializ" in name.lower() or name in ("clone", "get", "getObject")
            out += self._use_stream(m, "read") if is_reader else [self._streams["read"]]
        if writes or owner and self._may_write(m, owner, call):
            out.append(self._streams["write"])
        return out

    def _may_write(self, m, owner, call):
        """A library outside java.* and javax.* gets a serializable object of the project, or a value of unknown type."""
        if not owner.name or owner.scope < 0 or owner.name in WIDER or owner.name in FINAL or self.names.class_of(owner, m) >= 0 \
                or self.names.is_standard(owner.name, owner.scope):
            return False
        return any(self._is_writable(m, shape) for shape in call.arg_shapes)

    def _is_writable(self, m, shape):
        if shape == ("null",):
            return False
        found = self.types.type_of(m, shape)
        t = self.names.class_of(found, m)
        return found.name in ("", "Object") or t >= 0 and any(u in self._is_serializable for u in self.project.descendants(t))

    def _named_class(self, m, shape):
        """Project class that the argument names, by X.class or a literal: the library can create an object of it. -1 for other arguments."""
        name, args, scope = self.types.type_of(m, shape)
        if name not in ("String", "Class") or not args or not args[0][0]:
            return -1
        return self.project.type_id.get(args[0][0], -1) if name == "String" else self.names.class_named(args[0][0], scope, m)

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

    def _is_plain(self, name, scope):
        """A value without methods of the project: a primitive type, String or a box, unless the project has a class with this name (JLS 6.4.1)."""
        return name in WIDER or name in FINAL and self.project.resolve(name, scope) < 0

    def _touched(self, m, name, shape, is_receiver):
        """Groups of the methods of one object that the library can run during the call `name`."""
        if shape[0] == "choice":
            return [g for each in shape[1] for g in self._touched(m, name, each, is_receiver)]
        written, args, scope = self.types.type_of(m, shape)
        if not written and is_receiver and name in OBJECT_METHODS:
            return self._object_groups([name])              # the type is not known: an object of any class
        if not written or self._is_plain(written, scope):
            return []
        keys = ("toString",) if name in MAKES_TEXT else KEY_METHODS
        t = self.names.class_named(written, scope, m)
        if t >= 0:
            return self._touched_class(name, t, keys, is_receiver)
        if written == "Object" or self.names.bounds(written, scope, m):
            if is_receiver and name in OBJECT_METHODS:
                return self._object_groups([name])
            return self._object_groups(dict.fromkeys((*keys, "toString"))) if name not in CALLS_NOTHING else []
        library = self.names.library_name(written, scope)
        return self._touched_library_object(name, library, is_receiver) + self._touched_elements(m, name, library, args, scope, keys, is_receiver)

    def _touched_class(self, name, t, keys, is_receiver):
        out = [self._entry_group(t)]
        for u in self.project.descendants(t) if self._annotated else ():
            for x in self._annotated.get(u, ()):
                out += [self.groups.id_of(self.project.own_methods[x].get(CONSTRUCTOR, [])), self._entry_group(x)]
        if is_receiver:
            return out + (self._object_groups([name], t) if name in OBJECT_METHODS else [])
        return out + self._object_groups(dict.fromkeys((*keys, "toString")), t)

    def _touched_library_object(self, name, library, is_receiver):
        """A project class can stand behind the library type."""
        is_common = library in COMMON and not (is_receiver and library == "Thread")
        key = (library, is_receiver, name if is_common and is_receiver else "")
        if key not in self._library_objects:
            classes = self.calls.classes_of_library_type(library)
            if is_common and is_receiver:                   # the inherited method calls what the class overrides
                classes = [t for t in classes if self.names.library_superclass(t) and not self.calls.declared(t, name, -1)]
            self._library_objects[key] = [self._iterable_group(t) if is_common and not is_receiver else self._entry_group(t) for t in classes]
        return self._library_objects[key]

    def _iterable_group(self, t):
        return self.groups.id_of([m for name in ITERABLE_METHODS for m in self.calls.declared(t, name, -1)] + self._iteration(t))

    def _touched_elements(self, m, name, library, args, scope, keys, is_receiver):
        """Methods of the elements of a container."""
        kinds = {library, *(self.names.jdk.usual_supers(library) or ())}
        if not args and kinds & {"Collection", "Map"}:
            args = (("Object", ()),)
        if name in CALLS_NOTHING or is_receiver and "List" in kinds and name in LIST_ACCESS:
            return []
        out = []
        for arg in args:
            element = arg[0]
            if element == "Object" or element and self.names.bounds(element, scope, m):
                out += self._object_groups(dict.fromkeys((*keys, "toString")))
                continue
            t = self.names.class_named(element, scope, m) if element else -1
            if t >= 0:
                out += self._object_groups(keys, t) + [self._entry_group(t)]
            elif element and self.names.library_name(element, scope) not in COMMON:
                out += [self._entry_group(u) for u in self.calls.classes_of_library_type(self.names.library_name(element, scope))]
        return out

    def classes_handed(self, m, shape):
        """Project classes whose methods the library can call on an argument."""
        project = self.project
        name, args, scope = self.types.type_of(m, shape)
        if name in ("String", "Class") and args and args[0][0]:      # the name of a class: the library can create an object of it
            t = self._named_class(m, shape)
            return self._single.setdefault(t, [t]) if t >= 0 and project.extends_library[t] else ()
        if not name or self._is_plain(name, scope):
            return ()
        t = self.names.class_named(name, scope, m)
        if t >= 0:
            return [u for u in project.descendants(t) if project.extends_library[u]]
        library = self.names.library_name(name, scope)
        return self.calls.classes_of_library_type(library) if library not in COMMON or library == "Thread" else ()


def package_of(name):
    """First three parts of the package of a library type, '' for the standard library."""
    return ".".join(name.split(".")[:-1][:3]) if name.count(".") > 1 else ""
