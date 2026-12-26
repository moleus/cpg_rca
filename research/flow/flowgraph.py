"""Backward data and control dependence over a whole project: which methods could have influenced a line, and how far they are.

Nodes: ('L', method, variable, up)  value of a local variable or parameter      ('F', field)   content of a field, one per declaration
       ('R', method)  returned value     ('C', method, call, up)  result of a call     ('M', method, k)  what the method puts into parameter k
       ('X', method)  exceptions that leave the method                              ('E', method)  why the method runs at all
       ('G', group)   one of many methods that a library or the language can call    ('H', library)  the same, for objects the library was given earlier
       ('Y', method, call, up)  the call ended with an exception                     ('Q', method, k, up)  a condition that decides whether code runs
       ('K', group)   why a method of the group runs      ('P', group, k)  what the group gets as parameter k
`up` is False inside a method entered through its result: its parameters then lead back only to the call it was entered from.
"""

import heapq
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scale"))

import flowfacts
import javafacts
import jdk
from jdktyping import JdkTyping, Ups, written as jdk_written
from javafacts import F_ABSTRACT, F_ANNOTATED, F_CLINIT, F_PACKAGE, F_PRIVATE, F_PUBLIC, F_STATIC, F_VARARGS, M_CALLS, M_FLAGS, M_NAME, M_PARAMS, M_RET

MUTATORS = ("add", "put", "set", "remove", "append", "push", "offer", "poll", "pop", "clear", "insert", "write", "incr", "decr", "compareAnd",
            "getAnd", "accumulate", "update", "delete", "compute", "merge", "complete", "replace", "retain", "mark", "reset", "increment", "submit",
            "register", "accept", "enqueue")
COMMON = {"String", "StringBuilder", "StringBuffer", "Integer", "Long", "Double", "Float", "Short", "Byte", "Boolean", "Character", "Object", "Class", "List",
          "ArrayList", "LinkedList", "Map", "HashMap", "TreeMap", "LinkedHashMap", "ConcurrentHashMap", "ConcurrentMap", "Set", "HashSet", "TreeSet", "LinkedHashSet",
          "Collection", "Collections", "Arrays", "Math", "System", "Thread", "Pattern", "Matcher", "BigDecimal", "BigInteger", "Calendar", "Date", "File",
          "int", "long", "double", "float", "short", "byte", "boolean", "char", "Assert", "Exception", "Throwable", "IOException", "RuntimeException",
          "AtomicInteger", "AtomicLong", "AtomicBoolean", "AtomicReference", "Optional", "Objects", "Method", "Field", "Constructor", "Entry", "Map.Entry"}
JDK = Ups()      # simple name -> simple names of the supertypes, from the table of the JDK
KEEP = {"descendingSet", "tailSet", "headSet", "subSet", "subMap", "clone", "keys", "elements", "unordered", "sequential", "parallel", "iterator", "stream", "entrySet", "filter", "sorted", "entry", "subList", "listIterator", "descendingMap", "tailMap", "headMap", "parallelStream",
        "firstEntry", "lastEntry", "floorEntry", "distinct", "limit", "skip", "peek", "descendingIterator"}
ELEMENT = {"get", "next", "previous", "peek", "poll", "pop", "first", "last", "element", "getKey", "getValue", "take", "remove", "firstKey", "lastKey", "floorKey",
           "ceilingKey", "lowerKey", "higherKey", "pollFirst", "pollLast", "getFirst", "getLast", "peekFirst", "peekLast", "removeFirst", "removeLast", "floor",
           "ceiling", "higher", "lower", "getOrDefault", "computeIfAbsent", "computeIfPresent", "compute", "merge", "putIfAbsent", "put", "join", "call", "apply", "orElse",
           "orElseGet", "orElseThrow", "set", "getAndSet", "nextElement", "getNow", "elementAt", "firstElement", "lastElement", "getUnchecked", "load", "findFirst",
           "findAny", "min", "max", "newInstance", "cast", "getPlain", "getAcquire", "updateAndGet", "getAndUpdate", "invoke", "execute", "submit"}
RENAMED = {"iterator": "Iterator", "descendingIterator": "Iterator", "listIterator": "ListIterator", "stream": "Stream", "parallelStream": "Stream", "entrySet": "Set",
           "subList": "List", "keys": "Enumeration", "elements": "Enumeration", "firstEntry": "Entry", "lastEntry": "Entry", "floorEntry": "Entry", "entry": "Entry"}
KEYED = {"get", "containsKey", "contains", "remove", "put", "indexOf", "equals", "add", "computeIfAbsent", "computeIfPresent", "compute", "merge", "putIfAbsent",
         "getOrDefault", "hash", "assertEquals", "removeAll", "retainAll"}
PART = ("get", "compute", "peek", "first", "last", "values", "key", "next", "element", "put", "poll", "as")
FILL = {"arraycopy", "read", "readFully", "addAll", "sort", "fill", "shuffle", "reverse", "copy", "drainTo", "getChars", "readFields", "mergeFrom",
        "putAll", "copyInto", "decode", "populate"}
OBJECT = (("equals", 1), ("hashCode", 0), ("compareTo", 1))
OWN = frozenset([("t",)])
IMMUTABLE = {"BigDecimal", "BigInteger", "Class", "Locale", "Pattern"}      # of the JDK, besides String and the boxes
ENDLESS = 10 ** 9      # a line after every line
NOT_INVOKING = {"equals", "hashCode", "toString", "getClass", "andThen", "compose", "negate", "and", "or", "reversed", "thenComparing", "identity"}
NAMING = {"getLogger", "getLog", "getResource", "getResourceAsStream", "isInstance", "isAssignableFrom", "cast", "asSubclass", "equals"}
THIS = "this"      # no field can have this name: stands for the content that a project object keeps in its library parent
TEXT = {"append", "print", "println", "printf", "format", "valueOf", "join", "toString", "deepToString", "write", "concat", "insert"}
QUIET = {"size", "isEmpty", "length", "iterator", "entrySet", "keySet", "values", "getKey", "getValue", "clear", "charAt", "substring", "intValue", "getClass",
         "getName", "isInterface", "currentTimeMillis", "nanoTime", "arraycopy", "asList", "unmodifiableList", "emptyList", "requireNonNull"}
RECAST = {"map", "flatMap", "mapToObj", "reduce", "thenApply", "thenCompose", "thenCombine", "handle", "supplyAsync", "transform"}
WIDER = {"byte": "short int long float double", "short": "int long float double", "char": "int long float double", "int": "long float double",
         "long": "float double", "float": "double", "double": "", "boolean": ""}
BOXES = {"Byte": "byte", "Short": "short", "Character": "char", "Integer": "int", "Long": "long", "Float": "float", "Double": "double", "Boolean": "boolean"}
BOXED = {v: k for k, v in BOXES.items()}
CONSTANT = re.compile(r"[A-Z][A-Z0-9]*_[A-Z0-9_]*|[A-Z][A-Z0-9]{4,}")
ANY_RESULT = {"toString": "String", "getClass": "Class", "hashCode": "int", "equals": "boolean", "compareTo": "int", "hasNext": "boolean", "isEmpty": "boolean",
              "intValue": "int", "longValue": "long", "doubleValue": "double", "floatValue": "float", "booleanValue": "boolean", "charValue": "char"}
RESULT = {(t, m): r for t, ms in {
    "String": "substring trim toLowerCase toUpperCase format concat replace replaceAll intern valueOf join strip repeat:String length indexOf lastIndexOf:int "
              "charAt:char contains startsWith endsWith equalsIgnoreCase matches:boolean toCharArray:char[] getBytes:byte[] split:String[]",
    "Character": "toLowerCase toUpperCase toChars:char isDigit isLetter isWhitespace isUpperCase isLowerCase isLetterOrDigit:boolean getNumericValue digit:int",
    "Integer": "parseInt compare bitCount signum:int toHexString toBinaryString toOctalString:String valueOf:Integer", "Long": "parseLong:long toHexString:String valueOf:Long compare:int",
    "Double": "parseDouble longBitsToDouble:double valueOf:Double doubleToLongBits doubleToRawLongBits:long isNaN isInfinite:boolean compare:int",
    "Float": "parseFloat intBitsToFloat:float floatToIntBits floatToRawIntBits:int isNaN isInfinite:boolean", "Boolean": "parseBoolean:boolean valueOf:Boolean",
    "Class": "getName getSimpleName getCanonicalName:String isArray isInterface isPrimitive isAssignableFrom isInstance isEnum:boolean getSuperclass getComponentType:Class getMethod getDeclaredMethod:Method", "MethodHandles": "lookup publicLookup privateLookupIn:Lookup", "Lookup": "findStatic findVirtual findSpecial findConstructor bind unreflect:MethodHandle",
    "StringBuilder": "length indexOf:int charAt:char substring:String append insert reverse delete deleteCharAt:StringBuilder",
    "StringBuffer": "length indexOf:int charAt:char substring:String append insert reverse delete:StringBuffer",
    "System": "currentTimeMillis nanoTime:long getProperty getenv lineSeparator:String identityHashCode:int", "Thread": "currentThread:Thread getName:String getId:long",
    "List": "size indexOf:int contains add remove:boolean", "Map": "size:int containsKey containsValue:boolean", "Set": "size:int contains add remove:boolean",
    "Collection": "size:int contains add remove:boolean", "ArrayList": "size indexOf:int contains add:boolean", "File": "length lastModified:long getName getPath getAbsolutePath:String",
    "Math": "floor ceil sqrt pow log log10 exp sin cos tan atan atan2 asin acos rint random:double", "Field": "getName:String getType:Class", "Method": "getName:String getReturnType:Class",
}.items() for part in re.findall(r"([^:]+):(\S+)", ms) for m in part[0].split() for r in [part[1]]}
FINAL = {"String": {"Object", "CharSequence", "Comparable", "Serializable"},
         **{b: {"Object", "Comparable", "Serializable"} | ({"Number"} if b not in ("Character", "Boolean") else set()) for b in BOXES}}
STEP = {"call": 1.0, "caller": 1.0, "field": 1.0, "ctrl": 0.5, "raise": 1.5, "run": 1.0, "before": 2.0, "text": 1.0, "out": 1.0, "silent": 2.5, "library": 2.0}


SERIAL = {"read": (("readObject", 1), ("readExternal", 1), ("readResolve", 0), ("readObjectNoData", 0), ("validateObject", 0)), "write": (("writeObject", 1), ("writeExternal", 1), ("writeReplace", 0))}
HOOKS = frozenset(hook for hooks in SERIAL.values() for hook in hooks)      # (name, parameters) that only an object stream calls
JAVA_LANG = {"Object", "Thread", "Exception", "RuntimeException", "Error", "Throwable", "Number", "Enum", "Record", "ClassLoader", "IllegalArgumentException",
             "IllegalStateException", "UnsupportedOperationException", "ThreadLocal", "InheritableThreadLocal", "SecurityManager"}
SETTER = re.compile(r"set[A-Z].*")
BEAN = re.compile(r"(get|set|is)[A-Z].*")
OBJECT_STREAMS = {"ObjectInputStream", "ObjectInput", "ObjectOutputStream", "ObjectOutput"}
SERIALIZERS = {"MarshalledObject", "SealedObject", "SignedObject"}      # of the JDK: the constructor writes the object, get and getObject read it
STREAMS = {"readObject": "read", "readUnshared": "read", "defaultReadObject": "read", "writeObject": "write", "writeUnshared": "write", "defaultWriteObject": "write"}


NOTHING = 0, frozenset()


class Gathered:
    """key -> the entries of all its chunks in the order in which they came. Thousands of functions share the calls that run them, so the calls are
    stored once for a set of functions and put together for one function only when the walk asks."""

    def __init__(self):
        self.chunks, self.keys, self.made = defaultdict(list), defaultdict(list), {}

    def get(self, key, default=()):
        if key not in self.made:
            chunks = [self.chunks[h] for h in self.keys.get(key, ()) if h in self.chunks]
            self.made[key] = [x for _, x in heapq.merge(*chunks)]
        return self.made[key] or default


class FlowGraph(JdkTyping):
    def __init__(self, snap, parsed):
        """parsed: per file of the snapshot the result of flowfacts.parse."""
        self.s, self.parsed = snap, parsed
        self.encl = {}
        self.full_memo, self.jdk_libs = {}, set()         # names of the JDK among the library types: their supertypes are known
        self.unknown_calls, self.fields_named = {}, None    # (method, call) on a receiver of unknown type -> how many methods it took
        first = 0
        for fi, (facts, enclosing, *_) in enumerate(parsed):
            for ti, slot in enclosing.items():
                self.encl[snap.first_type[fi] + ti] = first + slot
            first += len(facts)
        self.callers = defaultdict(list)
        self.writers, self.changed, self.passed = defaultdict(list), defaultdict(list), defaultdict(list)
        self.field_numbers, self.field_list, self.fields_memo = {}, [], {}
        self.given_round = {}                  # the same as given_memo in one round of solving
        self.given_memo = {}                   # list of targets -> what all of them can return, once it is final
        self.getters, self.solving, self.filling, self.raising, self.failing = {}, None, None, None, None
        self.out_memo, self.version_memo = {}, {}
        self.statics = [{} for _ in snap.files]               # name -> the classes that import static gives it from
        for names, f in zip(self.statics, snap.files):
            for n, static, wild in f[1][1]:
                if static and not wild:
                    names.setdefault(n.rsplit(".", 1)[-1], []).append(n.rsplit(".", 1)[0])
        self.static_all = [[n for n, static, wild in f[1][1] if static and wild] for f in snap.files]
        self.invoked = defaultdict(list)       # field -> (method, call) where the object in the field is called
        self.reflected = set()                 # classes that the code names by a literal: reflection can create them
        self.reflected_in = [set() for _ in parsed]
        looked_up = set()                      # names of methods in strings, in files that look methods up by name
        lookup = any("?lookup" in p[6] for p in parsed)
        for fi, p in enumerate(parsed):
            for x in p[6]:
                if x == "?lookup":
                    continue
                if x[0] == "#":
                    looked_up.add(x[1:])
                    continue
                t = snap.type_id.get(x, -1) if "." in x else -1
                if t < 0 and len(snap.files[fi][1][2]):
                    t = snap.resolve_type(x, snap.first_type[fi])
                if t >= 0:
                    self.reflected.add(t)
                    self.reflected_in[fi].add(t)
        looked_up = looked_up if lookup else set()
        self.created = [m for t in self.reflected for m in snap.type_methods[t].get("<init>", ()) if not snap.m(m)[M_FLAGS] & F_CLINIT]
        self.invocable = [m for t in self.reflected for n, ms in snap.type_methods[t].items() if n[0] != "<" for m in ms if snap.m(m)[M_FLAGS] & F_PUBLIC]
        self.invocable += [m for ms in snap.type_methods for n in looked_up & ms.keys() for m in ms[n]]
        self.open = set()                      # calls whose receiver has a library type: the library method can run as well
        self.lib_memo, self.tree_memo, self.found_memo, self.foreign_memo, self.up_memo, self.object_memo, self.class_memo, self.like = {}, {}, {}, {}, {}, {}, {}, {}
        self.by_lib = defaultdict(list)        # simple name of a library type -> project classes that have it as a supertype
        for t in range(len(snap.types)):
            for lib in self.lib_ups(t):
                self.by_lib[lib].append(t)
        self.marks = {}                        # class -> classes that its annotations name: a library creates them
        for fi, p in enumerate(parsed):
            for ti, names in p[8].items():
                if ti >= 0:
                    found = [snap.resolve_type(x, snap.first_type[fi] + ti) for x in names]
                    self.marks[snap.first_type[fi] + ti] = [x for x in found if x >= 0]
        self.settled, self.field_memo, self.place_memo, self.type_memo = False, {}, {}, {}
        self.single, self.inherited, self.library_bodies = {}, {}, {}
        self.maybe, self.library_methods, self.made_memo, self.entry_memo, self.reach_memo = [], None, {}, {}, {}
        self.imported = {name for exact, _ in snap.imports for name in exact.values()}
        self.library_calls = []                # (method, call, library type)
        self.asked, self.pending = defaultdict(set), []   # library type -> (method, arity) that the project calls on it
        for mid in range(snap.n):
            self.resolve(mid)
        self.guess_supertypes()
        self.serial = [t for t in range(len(snap.types)) if self.lib_ups(t) & {"Serializable", "Externalizable"}]
        self.serial_set = set(self.serial)
        self.settled = True                    # every call has its targets: what is found out from now on can be kept
        self.keep_callbacks()
        self.link_functions()
        self.open_libraries()
        self.implicit = defaultdict(list)      # constructor -> field initializers of its class and the constructor of the superclass
        for tid, ms in enumerate(snap.type_methods):
            inits = ms.get("<init>", ())
            parts = [m for m in inits if snap.m(m)[M_FLAGS] & F_CLINIT]
            for c in inits:
                if c in parts:
                    continue
                first = [x for x in snap.m(c)[M_CALLS] if x[0] == "<init>" and x[3] in ("", "^")]
                if not first or first[0][3] == "^":
                    self.implicit[c] += parts
                if not first:
                    for up in snap._supers(tid)[:1]:
                        self.implicit[c] += self.construct(up, 0)
        # Many calls can run the same long list of methods (every equals of the project), so a list is stored once, as a group.
        self.groups, self.group_ids, self.steps, self.member_of, self.group_callers = [], {}, [], defaultdict(list), defaultdict(list)
        self.object_groups, self.entry_groups, self.implied_memo, self.element_memo = {}, {}, {}, {}
        self.hidden_at = {}                      # method -> conditions and last line of the calls that the language makes in it
        self.raising_memo = {}                 # tuple of groups -> those that can end with an exception
        self.same, self.held_groups = {}, {}   # many calls have the same groups: a tuple is stored once; list of held classes -> their groups
        self.lib, self.hidden = {}, {}         # call -> groups that the library can run; method -> groups that the language runs
        self.inside = defaultdict(set)         # method -> classes declared inside it
        for t, m in self.encl.items():
            self.inside[m].add(t)
        self.revives = set()                   # methods that read objects from a stream
        self.streams = {way: self.group(self.stream_methods(way)) for way in ("read", "write")}
        for mid in range(snap.n):
            self.through_library(mid)
        for c, ts in self.implicit.items():
            for t in ts:
                self.callers[t].append((c, -1))
        lists = {}                             # equal lists of targets are one object
        for mid, targets in snap.targets_of.items():
            for i, ts in enumerate(targets):
                if len(ts) > 4:
                    g = self.group(ts)
                    targets[i] = lists.setdefault(g, ts)
                    self.group_callers[g].append((mid, i))
                else:
                    for t in ts:
                        self.callers[t].append((mid, i))
        self.init_memo = {}
        self.loaders = defaultdict(list)       # static initializer -> (method, ctrl) of the places that load its class
        self.field_values = defaultdict(list)  # field -> (method, roots of the objects that it writes there)
        for mid in range(snap.n):
            for recv, field, roots in self.facts(mid).kept:
                p = self.place(mid, recv, field) if roots else None
                if p and p[0] == "F":
                    self.field_values[p[1]].append((mid, roots))
        for mid in range(snap.n):
            self.index(mid)
            self.note_loads(mid)

    def note_loads(self, mid):
        """The first use of a class runs its static initializers: a static field, a static method or a new object."""
        mine = self.line(self.s.m_type[mid])
        for tid, ctrl in self.loads_of(mid):
            site = mid, ctrl                                    # one object for all lists that it goes into
            for u in self.line(tid):
                if u not in mine:
                    for m in self.initializers(u):
                        self.loaders[m].append(site)

    def initializers(self, tid):
        """Methods that run when the class is initialized. An enum creates its constants then, some of them with a body of their own (JLS 8.9)."""
        if tid not in self.init_memo:
            self.init_memo[tid] = self.find_initializers(tid)
        return self.init_memo[tid]

    def find_initializers(self, tid):
        ms = list(self.s.type_methods[tid].get("<clinit>", ()))
        if self.s.type_facts(tid)[1] == "enum":
            bodies = [u for u in self.tree(tid) if self.s.outer(u) == tid and self.s.type_facts(u)[1] == "anonymous"]
            for u in [tid] + bodies:
                ms += self.s.type_methods[u].get("<init>", ())
        return ms

    def loads_of(self, mid):
        """(class, conditions) for every class that the method can initialize."""
        F = self.facts(mid)
        used = [(self.class_of_name(mid, shape), ctrl) for shape, ctrl in F.loads]
        for i, c in F.calls.items():
            if c.name == "<init>":
                used.append((self.type_of(mid, c.where) if c.where not in ("", "^") else -1, c.ctrl))
            else:
                used += [(self.s.m_type[t], c.ctrl) for t in self.targets(mid, i) if self.s.m(t)[M_FLAGS] & F_STATIC]
                if c.name in ("values", "valueOf") and c.where and not self.targets(mid, i):     # an enum has them without a text
                    t = self.type_of(mid, c.where)
                    used.append((t if t >= 0 and self.s.type_facts(t)[1] == "enum" else -1, c.ctrl))
        for atoms, ctrl in [(s.atoms, s.ctrl) for s in F.spots] + [(d.atoms, d.ctrl) for ds in F.defs.values() for d in ds] \
                + [(x, c.ctrl) for c in F.calls.values() for x in c.args + (c.recv,)]:
            for a in atoms:
                if a[0] == "f" and a[1] == "":                  # a field by its bare name: inherited, of an outer class or imported
                    p = self.place(mid, "", a[2])
                    if p and p[0] == "F":
                        used.append((p[1][0], ctrl))
        return [(t, ctrl) for t, ctrl in used if t >= 0]

    def class_of_name(self, mid, shape):
        """The project class that X in X.field names, -1 when X is a value."""
        if shape[:1] == "?" and self.place(mid, "", shape[1:]) is None or shape[:2] == "T:":
            return self.type_of(mid, shape)
        return -1

    def facts(self, mid):
        return self.parsed[self.s.m_file[mid]][0][self.s.m_local[mid]]

    real = None

    def on_all(self, find, *given):
        """What is kept for all walks is found out on the whole graph, not on the calls that happened."""
        real, self.real = self.real, None
        try:
            return find(*given)
        finally:
            self.real = real

    def targets(self, mid, i):
        ts = self.s.targets_of.get(mid)
        ts = ts[i] if ts and i < len(ts) else ()
        return ts if self.real is None else [t for t in ts if (mid, t) in self.real]

    def resolve(self, mid):
        """Targets of every call of the method by the rules of the language: the receiver type, the visible declarations, the argument types, the overrides."""
        first = self.s.targets_of.get(mid)
        if not first:
            return
        F = self.facts(mid)
        self.s.targets_of[mid] = out = []
        for i, (name, argc, _, recv) in enumerate(self.s.m(mid)[M_CALLS]):
            c = F.calls.get(i)
            out.append(first[i] if c is None else self.find(mid, i, c, name, argc))

    def find(self, mid, i, c, name, argc):
        s, tid = self.s, self.s.m_type[mid]
        if name == "<components>":
            t = self.type_of(mid, c.where)
            return [m for x in (s.type_facts(t)[5] if t >= 0 else ()) for m in self.declared(t, x, 0) if not s.m(m)[M_FLAGS] & F_STATIC]
        if c.where == "" and name != "<init>":
            scope = tid
            while scope >= 0:
                if self.declared(scope, name, -1):
                    ms = self.declared(scope, name, argc)
                    if self.outside(scope) and not self.suits(mid, c, ms):
                        break                                 # the library parent has one more method with this name
                    return self.choose(mid, i, c, scope, ms, True)
                scope = s.outer(scope)
            fi = s.m_file[mid]
            found = []
            for cls in self.statics[fi].get(name) or self.static_all[fi]:
                t = s.type_id.get(cls, -1)
                if t < 0:
                    t = s.type_id.get("$".join(cls.rsplit(".", 1)), -1)
                found += [m for m in self.declared(t, name, argc) if s.m(m)[M_FLAGS] & F_STATIC] if t >= 0 else []
            if found:
                return self.fitting(mid, c, found)
            scope = tid
            while scope >= 0:
                if self.outside(scope):
                    self.enter_library(mid, i, scope)
                    ms = self.below(scope, name, argc)
                    return self.fitting(mid, c, ms) if self.suits(mid, c, ms) else []
                scope = s.outer(scope)
            return []
        written, _, at = self.typed(mid, c.where)
        limit = self.bound(written, at, mid) if written and at >= 0 and not written.endswith("]") else None
        if limit and limit[0] != "Object" and self.named(written, at, mid) < 0:
            written = limit[0]                                # T extends Collection<?>: the calls are the calls of the bound
        t = self.named(written, at, mid) if written and at >= 0 else -1
        if name == "<init>":
            if t >= 0:
                return self.fitting(mid, c, self.construct(t, argc))
            if written:
                self.library_calls.append((mid, i, self.library(written, at)))
            return []
        if written.endswith("[]"):
            return []
        if t >= 0:
            ms = self.declared(t, name, argc)
            if ms and not (self.outside(t) and not self.suits(mid, c, ms)):
                return self.choose(mid, i, c, t, ms, c.where[:1] != "^")          # super.m() runs no override
            if self.outside(t):
                self.enter_library(mid, i, t)
            ms = self.below(t, name, argc) if c.where[:1] != "^" else []
            return self.fitting(mid, c, ms) if self.suits(mid, c, ms) else []
        if written and written not in ("Object", "λ") and not self.bound(written, at, mid):
            self.open.add((mid, i))
            lib = self.library(written, at)
            self.library_calls.append((mid, i, lib))
            if c.where[:1] == "^":
                return []                                     # super.m() runs no override; what the parent calls back is in its entry group
            full = self.jdk_full(written, at)
            if full:
                self.jdk_libs.add(lib)
            else:
                self.asked[lib].add((name, argc))
                self.pending.append((mid, i, lib, c, name, argc))
            return self.fitting_each(mid, c, self.overriding(self.foreign(lib, name, argc), full))
        if argc >= 0 and (name, argc) not in OBJECT and name not in ("toString", "getClass", "clone", "notify", "notifyAll", "wait"):
            self.unknown_calls[mid, i] = len(self.heirs(name, argc)), 60 if written else 6      # and the limit that once gave nothing
            return self.fitting_each(mid, c, self.heirs(name, argc))   # the type was not found out: every method with this name, dearer the more there are
        return []

    def overriding(self, ms, full):
        """Of the methods with one name those that can override the method of the type of the JDK."""
        return [m for m in ms if self.overrides_jdk(m, full)] if full else ms

    def guess_supertypes(self):
        """class Parser extends LibraryBase, and LibraryBase may well be a LibraryParser: the project has no source of it. The class counts as a
        LibraryParser when it has the methods that the project calls on a LibraryParser."""
        self.maybe = [t for t in range(len(self.s.types)) if self.unknown_up(t)]
        shape = {t: {(n, len(self.s.m(m)[M_PARAMS])) for u in self.line(t) for n, ms in self.s.type_methods[u].items() for m in ms if not self.s.m(m)[M_FLAGS] & F_STATIC}
                 for t in self.maybe}
        for lib, asked in self.asked.items():
            asked = {x for x in asked if x[0] not in ("equals", "hashCode", "toString", "close", "getClass")}
            last = lib.rsplit(".", 1)[-1]
            if lib in COMMON or lib in FINAL or lib in self.jdk_libs or not asked:
                continue
            fit = [t for t in self.maybe if last not in self.lib_ups(t) and len(asked & shape[t]) >= min(3, len(asked))]
            if len(asked) < 2 and len(fit) > 12:
                continue
            self.like[lib] = fit
        self.foreign_memo.clear()
        self.class_memo.clear()
        for mid, i, lib, c, name, argc in self.pending:
            if self.like.get(lib):
                self.s.targets_of[mid][i] = self.fitting_each(mid, c, self.foreign(lib, name, argc))

    def enter_library(self, mid, i, tid):
        """The call runs a method that the project class inherited from a library class."""
        self.open.add((mid, i))
        for t in self.line(tid):
            self.library_calls += [(mid, i, self.library(up, t)) for up in self.s.type_facts(t)[2] if self.s.resolve_type(up, t) < 0]

    def suits(self, mid, c, ms):
        """Can at least one of the methods take the arguments?"""
        if c.name == "<ref>":
            return True
        given = [self.argument(mid, x, 0) for x in c.shapes]
        return any(self.rank(mid, c, given, m) for m in ms)

    def construct(self, tid, argc):
        """What a constructor call runs. A class without a constructor runs its field initializers and the constructor of its superclass."""
        ms = self.s.type_methods[tid].get("<init>", ())
        own = [m for m in ms if not self.s.m(m)[M_FLAGS] & F_CLINIT]
        if own:
            return [m for m in own if self.takes(m, argc)]
        out = list(ms)
        for up in self.s._supers(tid):
            if self.s.type_facts(up)[1] != "interface":
                out += self.construct(up, 0 if self.s.type_facts(tid)[1] != "anonymous" else argc)
        return out

    def takes(self, m, argc):
        """Can the method be called with this number of arguments?"""
        ps = self.s.m(m)[M_PARAMS]
        return argc < 0 or len(ps) == argc or bool(self.s.m(m)[M_FLAGS] & F_VARARGS) and len(ps) - 1 <= argc

    def same_signature(self, upper, lower):
        """Does the lower method override the upper one?"""
        a, b = self.s.m(upper)[M_PARAMS], self.s.m(lower)[M_PARAMS]
        tu, tl = self.s.m_type[upper], self.s.m_type[lower]
        filled = None
        if tu != tl and len(a) == len(b):
            for x, y in zip(a, b):
                tx, ty = self.s.resolve_type(x, tu), self.s.resolve_type(y, tl)
                if tx >= 0 and ty >= 0 and tx != ty and not self.bound(x, tu, upper) and not self.bound(y, tl, lower):
                    return False                               # one.Event and two.Event
            filled = self.substitutes(upper, lower, a, b)
            if filled is False:
                return False
        if a == b or filled:
            return True
        if len(a) != len(b) or tu == tl:
            return False
        plain = lambda ps: [p.rsplit(".", 1)[-1] for p in ps]
        a, b, name = plain(a), plain(b), self.s.m(upper)[M_NAME]
        if a == b:
            return True
        if not all(x == y or x not in WIDER and y not in WIDER and (self.bound(x, tu, upper) or self.bound(y, tl, lower)) for x, y in zip(a, b)):
            return False
        # a type variable fits everything: an exact match with another overload is the better answer
        return not any(plain(self.s.m(m)[M_PARAMS]) == b for m in self.s.type_methods[tu].get(name, ()) if m != upper) and not any(
            plain(self.s.m(m)[M_PARAMS]) == a for m in self.s.type_methods[tl].get(name, ()) if m != lower)

    def substitutes(self, upper, lower, a, b):
        """JLS 8.4.2: where the upper method has a type variable of its class, the lower one has what its class puts there."""
        tu, tl = self.s.m_type[upper], self.s.m_type[lower]
        last = lambda x: x.rstrip("[]").rsplit(".", 1)[-1]
        filled = None                                          # True: every parameter is what the lower class puts there
        for x, y in zip(a, b):
            var = x.rstrip("[]")
            if (None, self.s.m_local[upper], var) in self.parsed[self.s.m_file[upper]][4] or not self.bound(var, tu, -1) or self.named(var, tu) == tu:
                if last(x) != last(y):
                    return None
                continue
            got = self.actual(var, tl, (), tl, tu)
            if not got or not got[0] or self.bound(got[0], got[2], lower):
                return None
            if last(got[0]) != last(y):
                return False
            filled = True
        return filled

    def declared(self, tid, name, argc):
        """Methods with this name that an object of the type has, the nearest declaration of every signature."""
        key = (tid, name, argc)
        if key not in self.found_memo:
            out = []
            for t in self.line(tid):
                for m in self.s.type_methods[t].get(name, ()):
                    if t != tid and self.s.m(m)[M_FLAGS] & F_STATIC and self.s.type_facts(t)[1] == "interface":
                        continue
                    if (t == tid or not self.s.m(m)[M_FLAGS] & F_PRIVATE) and self.takes(m, argc) and not any(self.same_signature(m, x) for x in out):
                        out.append(m)
            self.found_memo[key] = out
        return self.found_memo[key]

    def line(self, tid):
        """The type and its project supertypes: the classes first, as the language looks a method up, then the interfaces, nearest first."""
        if tid not in self.up_memo:
            out, t = {}, tid
            while t is not None and t not in out:
                out[t] = None
                t = next((u for u in self.s._supers(t) if self.s.type_facts(u)[1] != "interface"), None)
            queue = list(out)
            while queue:
                for u in self.s._supers(queue.pop(0)):
                    if u not in out:
                        out[u] = None
                        queue.append(u)
            self.up_memo[tid] = out
        return self.up_memo[tid]

    def tree(self, tid):
        """The type and its project subtypes."""
        if tid not in self.tree_memo:
            out, queue = {tid: None}, [tid]
            while queue:
                for u in self.s.subs.get(queue.pop(0), ()):
                    if u not in out:
                        out[u] = None
                        queue.append(u)
            self.tree_memo[tid] = out
        return self.tree_memo[tid]

    def versions(self, tid, m):
        """Bodies that can run when the declared method m is called on an object whose static type is tid."""
        key = (tid, m)
        if key not in self.version_memo:
            out, inherit = {m: None}, []
            f = self.s.m(m)
            if not f[M_FLAGS] & (F_STATIC | F_PRIVATE) and f[M_NAME] != "<init>":
                line, tree = self.line(tid), self.tree(tid)
                for t in tree:
                    own = [x for x in self.s.type_methods[t].get(f[M_NAME], ()) if not self.s.m(x)[M_FLAGS] & F_PRIVATE and self.same_signature(m, x)]
                    out.update(dict.fromkeys(own))
                    if not own and self.s.type_facts(t)[1] != "interface" and self.body_in_library(t, m):
                        inherit.append(t)
                    if not own:
                        for u in self.s._supers(t):
                            if u not in tree and u not in line:
                                out.update(dict.fromkeys([x for x in self.declared(u, f[M_NAME], len(f[M_PARAMS])) if self.same_signature(m, x)][:1]))
            self.version_memo[key] = list(out)
            if inherit:
                self.library_bodies[key] = inherit
        return self.version_memo[key]

    def body_in_library(self, t, m):
        """The class inherits the body of the method from a library class."""
        for u in self.line(t):
            if self.s.type_facts(u)[1] == "interface":
                return False
            if any(self.same_signature(m, x) and not self.s.m(x)[M_FLAGS] & F_ABSTRACT for x in self.s.type_methods[u].get(self.s.m(m)[M_NAME], ())):
                return False
            f = self.s.type_facts(u)
            if f[1] in ("class", "anonymous") and f[2] and self.s.resolve_type(f[2][0], u) < 0:
                return f[2][0].split(".")[-1] not in ("Object", "Serializable", "Comparable", "Runnable", "Cloneable")
        return False

    def choose(self, mid, i, c, tid, ms, virtual):
        """The overloads that accept the arguments, with their overrides."""
        ms = self.fitting(mid, c, ms)
        if not virtual:
            return list(ms)
        for m in ms:
            self.versions(tid, m)
            if (tid, m) in self.library_bodies:
                self.inherited[mid, i] = self.library_bodies[tid, m]
        if len(ms) == 1:
            return self.versions(tid, ms[0])
        return list(dict.fromkeys(x for m in ms for x in self.versions(tid, m)))

    def fitting(self, mid, c, ms):
        """Of the methods with one name keep those that accept the arguments; of these the most specific one when all argument types are known."""
        always = [m for m in ms if self.s.m(m)[M_FLAGS] & F_CLINIT]
        if always:
            return always + self.fitting(mid, c, [m for m in ms if m not in always])
        if len(ms) < 2 or c.name == "<ref>":
            return ms
        n = len(c.shapes)
        if len({self.s.m(m)[M_PARAMS] for m in ms}) < 2:
            return ms
        given = [self.argument(mid, x, 0) for x in c.shapes]
        ranks = {}
        for m in ms:
            r = self.rank(mid, c, given, m)
            if r:
                ranks[m] = r
        if not ranks:
            return ms
        if all(g[0] or x == "0" for g, x in zip(given, c.shapes)):
            best = max(ranks.values())
            fit = [m for m, r in ranks.items() if r == best]
            sharp = [m for m in fit if not any(self.sharper(x, m) for x in fit if x != m)]
            return sharp or fit
        return list(ranks)

    def fitting_each(self, mid, c, ms):
        """The object can be of any of the classes: the most specific overload is chosen inside one class, not between classes."""
        classes = {}
        for m in ms:
            classes.setdefault(self.s.m_type[m], []).append(m)
        return [m for own in classes.values() for m in self.fitting(mid, c, own)]

    def rank(self, mid, c, given, m):
        """0 when the method cannot take the arguments, 3 when it surely can."""
        ps, n = self.s.m(m)[M_PARAMS], len(c.shapes)
        if len(ps) == n:
            r = min((self.accepts(mid, x, g, p, m) for x, g, p in zip(c.shapes, given, ps)), default=3)
            if r or not self.s.m(m)[M_FLAGS] & F_VARARGS:
                return r
        if not self.s.m(m)[M_FLAGS] & F_VARARGS or n < len(ps) - 1:
            return 0
        k = len(ps) - 1
        return min([1] + [self.accepts(mid, x, g, p, m) for x, g, p in zip(c.shapes, given, ps[:k] + (ps[-1][:-2],) * (n - k))])

    def sharper(self, a, b):
        """Is every parameter of a a proper subtype of the parameter of b, or the same?"""
        s, pa, pb = self.s, self.s.m(a)[M_PARAMS], self.s.m(b)[M_PARAMS]
        if len(pa) != len(pb) or pa == pb or s.m_type[a] != s.m_type[b] and pa == pb:
            return False
        ta, tb = s.m_type[a], s.m_type[b]
        return all(x == y or self.accepts(a, "?", (x, (), ta), y, b) == 3 and not self.accepts(b, "?", (y, (), tb), x, a) == 3 for x, y in zip(pa, pb))

    def accepts(self, mid, shape, given, param, m):
        """0: the parameter cannot take the argument, 1: only by boxing, 2: may be, 3: yes."""
        name, _, at = given
        if shape == "0":
            return 0 if param in WIDER else 3
        limit = self.bound(name, at, mid) if name and at >= 0 and not name.endswith("]") else None
        if limit and limit[0] != "Object" and limit[0] != name and name != param:
            name = limit[0]                              # the argument is at least its bound
        if not name:
            return 0 if shape[:1] == "\\" and (param in WIDER or param in FINAL or param.endswith("[]")) else 2
        if name == "λ":
            return 0 if param in WIDER or param in FINAL or param.endswith("[]") else 2
        name, param = name.rsplit(".", 1)[-1] if name[:1].islower() else name, param.rsplit(".", 1)[-1] if param[:1].islower() and "." in param else param
        at_m = self.s.m_type[m]
        if param == name and (name in WIDER or name in FINAL):
            return 3
        if param == "Object" or self.bound(param, at_m, m) and not param.endswith("[]"):
            limit = self.bound(param, at_m, m)
            if param != "Object" and limit != ("Object",) and name not in WIDER:
                return max(self.accepts(mid, shape, given, x, m) if x != param else 2 for x in limit) and 3
            return 1 if name in WIDER else 3
        if name in WIDER:
            return 3 if param in WIDER[name].split() else 1 if BOXES.get(param) == name or param in ("Number", "Comparable", "Serializable") else 0
        if param in WIDER:
            return 1 if name in BOXES and (BOXES[name] == param or param in WIDER[BOXES[name]].split()) else 2 if self.bound(name, at, mid) else 0
        if name in FINAL:
            return 3 if param in FINAL[name] else 0
        if name.endswith("[]") or param.endswith("[]"):
            if name.endswith("[]") and param.endswith("[]"):
                x, y = name[:-2], param[:-2]
                return (3 if x == y else 0) if x in WIDER or y in WIDER else min(3, self.accepts(mid, shape, (x, (), at), y, m))
            return 2 if self.bound(name, at, mid) or name == "Object" else 3 if param in ("Cloneable", "Serializable") else 0
        t, p = self.named(name, at, mid), self.s.resolve_type(param, at_m)
        if t >= 0 and p >= 0:
            return 3 if p in self.line(t) else 0
        last = param.split(".")[-1]
        if t >= 0:
            ups = self.lib_ups(t)
            return 3 if last in ups else 0 if param in FINAL or all(u in JDK for u in ups) and last not in ("Serializable", "Cloneable", "RandomAccess") else 2
        if self.bound(name, at, mid):
            return 2
        mine = name.split(".")[-1]
        if p >= 0:
            return 0 if mine in JDK or mine == "Object" else 2
        a = self.jdk_full(name, at) if at >= 0 else None
        b = self.jdk_full(param, at_m) if a else None
        if b:                                                 # both are types of the JDK: the table knows all their supertypes
            return 3 if a == b or b in jdk.table().supers(a) else 0
        if mine == last or last in JDK.get(mine, "").split():
            return 3
        return 0 if param in FINAL or mine == "Object" or mine in JDK and last in JDK else 2

    def library(self, name, tid):
        """Full name of a library type when an import gives it, otherwise the simple name. Standard library types have simple names."""
        head = name.split(".")[0]
        full = ""
        if name.startswith(("java.", "javax.")):
            return name.split(".")[-1]
        if tid >= 0:
            exact, wild = self.s.imports[self.s.types[tid][0]]
            full = exact.get(head) or next((w + "." + head for w in wild if w + "." + head in self.imported), "")
            if not full and head not in JDK and head not in COMMON:
                full = next((w + "." + head for w in wild if not w.startswith(("java.", "javax."))), "")
        last = name.split(".")[-1]
        return last if not full or full.startswith(("java.", "javax.")) else full + name[len(head):]

    def near(self, x, home):
        """Is the library type from the same library?"""
        return x.count(".") > 1 and x.split(".")[:-1][:3][:len(home)] == home[:len(x.split(".")[:-1])]

    def open_libraries(self):
        """A library keeps the project objects it was given and calls them from any of its methods. inner: library -> such methods;
        enters: call -> library; entered: method -> library."""
        self.inner, self.enters, self.entered, self.outer_calls = {}, {}, {}, defaultdict(list)
        found = defaultdict(dict)
        for t in self.maybe:
            for u in self.line(t):
                for y in self.s.type_facts(u)[2]:
                    if self.s.resolve_type(y, u) < 0:
                        x = self.library(y, u)
                        if x.count(".") > 1:
                            found[".".join(x.split(".")[:-1][:3])][t] = None
        self.inner = {h: list(dict.fromkeys(m for t in ts for m in self.entries(t))) for h, ts in found.items()}
        for h, ms in self.inner.items():
            for m in ms:
                self.entered.setdefault(m, h)
        homes = {}
        for mid, i, lib in self.library_calls:
            if lib.count(".") > 1:
                h = ".".join(lib.split(".")[:-1][:3])
                if h in self.inner:
                    self.enters[mid, i] = h
                    self.outer_calls[h].append((mid, i))

    def classes(self, lib):
        """Project classes that are of a library type."""
        if lib not in self.class_memo:
            last = lib.rsplit(".", 1)[-1]
            out = self.by_lib.get(last, [])
            if "." in lib:
                out = [t for t in out if not any(x != lib and x.endswith("." + last) for u in self.line(t) for x in (self.library(y, u) for y in self.s.type_facts(u)[2]))]
            out = out + self.like.get(lib, [])
            if "." in lib and lib not in self.asked:   # only the library uses the type: the classes that extend something of the same library
                home = lib.split(".")[:-1][:3]
                near = lambda x: self.near(x, home)
                out = out + [t for t in self.maybe if t not in out and any(near(x) for u in self.line(t) for x in (self.library(y, u) for y in self.s.type_facts(u)[2]))]
            self.class_memo[lib] = out
        return self.class_memo[lib]

    def lib_ups(self, t):
        """Simple names of the library supertypes of a project type, through its project supertypes."""
        if t not in self.lib_memo:
            out = set()
            for u in self.line(t):
                f = self.s.type_facts(u)
                for up in f[2]:
                    if self.s.resolve_type(up, u) < 0:
                        x = up.split(".")[-1]
                        out.add(x)
                        full = self.jdk_full(up, u)
                        if full:
                            out.update(jdk.table().simple_supers(full))
                if f[1] == "enum":
                    out.update(("Comparable", "Serializable", "Enum"))
            self.lib_memo[t] = out
        return self.lib_memo[t]

    def foreign(self, lib, name, argc):
        """Project methods that a call on an object of a library type can enter."""
        key = (lib, name, argc)
        if key not in self.foreign_memo:
            self.foreign_memo[key] = list(dict.fromkeys(m for t in self.classes(lib) for m in self.declared(t, name, argc)
                                                        if not self.s.m(m)[M_FLAGS] & F_STATIC))
        return self.foreign_memo[key]

    def on_objects(self, name, tid=-1):
        """equals, hashCode, compareTo or toString of an object of the type; of any object when the type is not known."""
        key = (name, tid)
        if key not in self.object_memo:
            n = name in ("equals", "compareTo")
            if tid < 0:
                self.object_memo[key] = [m for m in self.s.by_name.get(name, ()) if len(self.s.m(m)[M_PARAMS]) == n and not self.s.m(m)[M_FLAGS] & F_STATIC]
            else:
                ms = self.declared(tid, name, int(n))
                self.object_memo[key] = self.versions(tid, ms[0]) if ms else self.below(tid, name, int(n))
                if not ms and self.s.type_facts(tid)[1] == "record" and name != "compareTo":
                    self.object_memo[key] = self.object_memo[key] + self.of_components(tid, name)
        return self.object_memo[key]

    def of_components(self, tid, name):
        """A record without the method calls it on every component, and so does a record among the components."""
        records, seen, out = [tid], {tid}, []
        while records:
            r = records.pop()
            fi, ti = self.s.types[r]
            left = [(written, self.parsed[fi][2].get((ti, x), ())) for x, written in self.s.type_facts(r)[5].items()]
            while left:
                written, args = left.pop()
                u = self.named(written, r) if written else -1
                if u >= 0 and self.s.type_facts(u)[1] == "record" and not self.declared(u, name, int(name == "equals")):
                    if u not in seen:
                        seen.add(u)
                        records.append(u)
                elif u >= 0:
                    out += self.on_objects(name, u)
                elif written == "Object" or written and self.bound(written, r, -1):
                    out += self.on_objects(name)
                left += args
        return list(dict.fromkeys(out))

    def texts(self, mid, shape):
        """toString methods that run when the object becomes text."""
        if shape[:1] == "|":                                   # ?: and switch: the text of the arm that was taken
            return list(dict.fromkeys(m for x in self.facts(mid).choices[int(shape[1:])] for m in self.texts(mid, x)))
        name, args, at = self.typed(mid, shape)
        if not name or name.rstrip("[]") in WIDER or name in FINAL or name.endswith("[]"):
            return []
        t = self.named(name, at, mid)
        if t >= 0:
            out = self.on_objects("toString", t)
            if not self.declared(t, "toString", 0):              # an inherited text: of the library parent, or of Object with hashCode
                out = out + (self.entries(t) if self.extends_library(t) else self.on_objects("hashCode", t))
            return out
        if name == "Object" or self.bound(name, at, mid):
            return self.on_objects("toString")
        out = list(self.foreign(self.library(name, at), "toString", 0))
        left = list(args)
        while left:                                            # a library object shows everything it holds, at any depth
            a = left.pop()
            u = self.named(a[0], at, mid) if a[0] else -1
            out += self.on_objects("toString", u) if u >= 0 else []
            left += a[1]
        return out

    def elements(self, mid, shape):
        """Methods that a for-each loop over the object runs."""
        name, _, at = self.typed(mid, shape)
        if not name or name.endswith("[]"):
            return []
        t = self.named(name, at, mid)
        if t >= 0 and not self.declared(t, "iterator", 0) and self.extends_library(t):   # the iterator of the parent calls what is overridden
            return list(dict.fromkeys(self.iteration(t) + self.entries(t)))
        out = self.iteration(t) if t >= 0 else [x for m in self.foreign(self.library(name, at), "iterator", 0) for x in [m] + self.iteration(self.s.m_type[m])]
        inside = self.held(mid, shape)                       # behind a library type: any class that was put there
        if t < 0:
            inside = list(inside) + [u for u in self.classes(self.library(name, at)) if self.extends_library(u)]
        found = dict.fromkeys(out)
        for u in inside:
            found.update(dict.fromkeys(self.entries(u)))
        return list(found)

    # ---------- what the library does with project objects ----------
    def handed(self, mid, shape):
        """Project classes whose methods the library can call on an argument."""
        name, args, at = self.typed(mid, shape)
        if name in ("String", "Class") and args and args[0][0]:      # the name of a class: the library can create an object of it
            t = self.s.type_id.get(args[0][0], -1) if name == "String" else self.named(args[0][0], at, mid)
            return self.once(t) if t >= 0 and self.outside(t) else ()
        if not name or name in WIDER or self.final_name(name, at):
            return ()
        t = self.named(name, at, mid)
        if t >= 0:
            return [u for u in self.tree(t) if self.outside(u)]
        lib = self.library(name, at)
        return self.classes(lib) if lib not in COMMON or lib == "Thread" else ()

    def final_name(self, name, at):
        """String or Integer, unless the project has a class of this name (JLS 6.4.1)."""
        return name in FINAL and self.s.resolve_type(name, at) < 0

    def once(self, t):
        return self.single.setdefault(t, [t])

    def keep_callbacks(self):
        """held_by: place or result of a library call -> project classes whose objects the library object got and can call later."""
        bits, flows, wide = defaultdict(int), defaultdict(set), {}       # sets of classes as bits of a number
        for mid in range(self.s.n):
            F = self.facts(mid)
            for i, c in F.calls.items():
                result, ts = ("C", mid, i), self.targets(mid, i)
                if ts and (mid, i) not in self.open:
                    for t in ts:
                        flows["R", t].add(result)
                    for k, r in enumerate(c.roots):
                        for p in self.keepers(mid, r) if r else ():
                            for t in ts:
                                ps = self.facts(t).params
                                if ps:
                                    flows[p].add(("L", t, ps[min(k, len(ps) - 1)]))
                    continue
                for x in c.shapes:
                    got = self.handed(mid, x)
                    if got:
                        if id(got) not in wide:
                            wide[id(got)] = got, sum(1 << t for t in set(got))
                        bits[result] |= wide[id(got)][1]
                for r in c.roots + (c.root,):
                    for p in self.keepers(mid, r) if r else ():
                        flows[p].add(result)
                if c.root and (c.bare or c.name.startswith(MUTATORS)):
                    for p in self.keepers(mid, c.root):
                        flows[result].add(p)
            for place, atoms in [(self.place(mid, w.recv, w.name), w.atoms) for w in F.writes] + [(("L", mid, v), d.atoms) for v, ds in F.defs.items() for d in ds] + [
                    (("R", mid), d.atoms) for d in F.returns]:
                for a in atoms:
                    if a[0] in "cvf" and place:
                        for p in self.keepers(mid, a):
                            flows[p].add(place)
        self.flows = flows
        self.spread(bits, self.can_hold)
        sets = {}
        for b in set(bits.values()):
            sets[b] = [t for t in range(b.bit_length()) if b >> t & 1]
        self.held_by = {p: sets[b] for p, b in bits.items() if b}

    def spread(self, bits, fits):
        """Carry sets (bits of a number) from place to place along the flows of objects. Places that reach one another have one set, and every
        flow is followed once: repeating until nothing changes took most of the building time of a large project."""
        fit, order, low, open_, stack, groups = {}, {}, {}, set(), [], []

        def following(p):
            for q in self.flows.get(p, ()):
                if q not in fit:
                    fit[q] = fits(q)
                if fit[q]:
                    yield q

        for start in list(bits):
            if start in order:
                continue
            order[start] = low[start] = len(order)
            stack.append(start)
            open_.add(start)
            path = [(start, following(start))]
            while path:
                p, rest = path[-1]
                q = next(rest, None)
                if q is None:
                    path.pop()
                    if path:
                        up = path[-1][0]
                        low[up] = min(low[up], low[p])
                    if low[p] == order[p]:                      # p is the first place of its group
                        group = []
                        while not group or group[-1] != p:
                            group.append(stack.pop())
                            open_.discard(group[-1])
                        groups.append(group)
                elif q not in order:
                    order[q] = low[q] = len(order)
                    stack.append(q)
                    open_.add(q)
                    path.append((q, following(q)))
                elif q in open_:
                    low[p] = min(low[p], order[q])
        for group in reversed(groups):                          # a group comes before the groups that it flows into
            total = 0
            for p in group:
                total |= bits.get(p, 0)
            if total:
                for p in group:
                    bits[p] = total
                    for q in following(p):
                        if total & ~bits[q]:
                            bits[q] |= total

    # ---------- functions kept in variables and fields ----------
    def functions_in(self, mid):
        """(place, function) for every place that the method puts a function into: a variable, a field, its result, a parameter, a collection."""
        F = self.facts(mid)
        refs = {i: ("method", tuple(self.targets(mid, i))) for i, c in F.calls.items() if c.name == "<ref>" and self.targets(mid, i)}
        for i, f in refs.items():
            yield ("C", mid, i), f

        def held(atoms):
            return [("lambda", mid, a[1]) for a in atoms if a[0] == "n"]
        kept = [(self.place(mid, w.recv, w.name), w.atoms) for w in F.writes] + [(("L", mid, v), d.atoms) for v, ds in F.defs.items() for d in ds]
        for place, atoms in kept + [(("R", mid), d.atoms) for d in F.returns]:
            for f in held(atoms) if place else ():
                yield place, f
        for i, c in F.calls.items():
            for k, (atoms, shape) in enumerate(zip(c.args, c.shapes)):
                given = held(atoms) + [refs[j] for j in [int(shape[1:]) if shape[:1] == "#" else -1] if j in refs]
                for f in given:
                    if not self.targets(mid, i) or (mid, i) in self.open:
                        yield ("C", mid, i), f
                        if c.root and c.name.startswith(MUTATORS):
                            for place in self.keepers(mid, c.root):
                                yield place, f
                    for t in self.targets(mid, i):
                        ps = self.facts(t).params
                        if ps:
                            yield ("L", t, ps[min(k, len(ps) - 1)]), f

    def link_functions(self):
        """A call on an object that holds a function runs that function with the arguments of the call."""
        self.invocations = Gathered()               # lambda (method, number) -> calls that run it
        self.walked = Gathered()                    # lambda -> (method, what a library walks over to feed it)
        self.lambda_params = {(mid, name): (f, k) for mid in range(self.s.n) for f, names in enumerate(self.facts(mid).functions)
                              for k, name in enumerate(names)}
        number, bits = {}, defaultdict(int)
        for mid in range(self.s.n):
            for place, f in self.functions_in(mid):
                bits[place] |= 1 << number.setdefault(f, len(number))
        functions = list(number)
        if not functions:
            return
        self.spread(bits, lambda place: True)        # a function can also be kept as an interface of the project
        methods = {}                                 # set of functions as bits -> its methods; many calls share one set
        def held_by(held):
            if held not in methods:
                fs = [functions[k] for k, bit in enumerate(reversed(bin(held)[2:])) if bit == "1"]
                for f in fs:
                    if f[0] == "lambda":
                        self.invocations.keys[f[1:]].append(held)
                methods[held] = list(dict.fromkeys(t for f in fs if f[0] != "lambda" for t in f[1]))
            return methods[held]
        seen = 0                                     # calls in the order in which they were found
        for mid in range(self.s.n):
            for i, c in self.facts(mid).calls.items():
                if c.name in NOT_INVOKING or c.name[:1] in ("", "<"):        # no name: the file is not Java, for example a template
                    continue
                library = not self.targets(mid, i) or (mid, i) in self.open
                if c.root and (library or any(self.s.m(t)[M_FLAGS] & F_ABSTRACT for t in self.targets(mid, i))) and not self.container(
                        self.typed(mid, c.where)[0]):
                    held = self.held_bits(mid, [c.root], bits)
                    if held:
                        run = held_by(held)
                        seen += 1
                        self.invocations.chunks[held].append((seen, (mid, i)))
                        if run:
                            out = self.s.targets_of[mid]
                            out[i] = list(dict.fromkeys([*out[i], *run])) if out[i] else run
                if library:                                   # list.forEach(show): the library runs the lambda with what it walks over
                    held = self.held_bits(mid, [r for r in c.roots if r], bits)
                    if held:
                        held_by(held)
                        seen += 1
                        self.invocations.chunks[held].append((seen, (mid, i)))
                        self.walked.chunks[held].append((seen, (mid, c.recv)))
        self.walked.keys = self.invocations.keys

    def held_bits(self, mid, roots, bits):
        held = 0
        for root in roots:
            for p in self.keepers(mid, root):
                held |= bits.get(p, 0)
        return held

    def container(self, name):
        """A library type that keeps objects: a call on it is not a call of a function that it keeps."""
        name = name.rsplit(".", 1)[-1]
        return name.endswith("[]") or bool({name, *JDK.get(name, "").split()} & {"Collection", "Map", "Iterable", "Iterator", "Optional", "Stream"})

    def can_hold(self, p):
        """Is it a place for a library object?"""
        if p[0] == "C":
            return True
        if p[0] == "F":
            t, x = p[1]
            name, at, mid = self.s.type_facts(t)[5].get(x, ""), t, -1
        elif p[0] == "L":
            name, _, at = self.typed(p[1], "=" + p[2])
            mid = p[1]
        else:
            name, at, mid = self.s.m(p[1])[M_RET], self.s.m_type[p[1]], p[1]
        return name not in WIDER and name not in FINAL and name != "void" and (not name or self.named(name, at, mid) < 0)

    def keepers(self, mid, root):
        if root[0] == "c":
            return [("C", mid, root[1])]
        if root[0] == "t":                                  # `this` is no variable or field that a library flow goes through
            return []
        p = self.place(mid, root[1], root[2]) if root[0] == "f" else ("L", mid, root[1])
        return [p] if p else []

    def held(self, mid, shape):
        if shape[:1] == "#":
            return self.held_by.get(("C", mid, int(shape[1:])), ())
        p = ("L", mid, shape[1:]) if shape[:1] == "=" else self.place(mid, "", shape[1:]) if shape[:1] == "?" else None
        return self.held_by.get(p, ())

    def through_library(self, mid):
        """Project methods that a library method or the language itself can run on the objects it is given."""
        F = self.facts(mid)
        hidden, seen, under, last = {}, set(), {}, 0
        at = [(s.atoms, s.ctrl, s.end) for s in F.spots] + [(d.atoms, d.ctrl, d.line) for ds in F.defs.values() for d in ds] \
            + [(x, c.ctrl, c.line) for c in F.calls.values() for x in c.args + (c.recv,)]
        for atoms, ctrl, line in at + [(x, (), 0) for x in F.conds]:
            for a in atoms:
                if a[0] == "s" or a[0] == "i":
                    under.update(dict.fromkeys(ctrl))            # what decides the place decides whether the language makes the call
                    last = max(last, line)
                    if a not in seen:
                        seen.add(a)
                        hidden[self.implied(mid, a)] = None
        hidden.pop(-1, None)
        self.hidden_at[mid] = tuple(under), last
        for g in hidden:
            self.group_callers[g].append((mid, -1))
        self.hidden[mid] = tuple(hidden)
        for i, c in F.calls.items():
            site = mid, i                                       # one object for all lists that it goes into
            found = {self.entry_group(t): None for t in self.inherited.get(site, ())}
            if self.targets(mid, i) and site not in self.open:
                found.pop(-1, None)
                if found:
                    self.lib[site] = self.same.setdefault(tuple(found), tuple(found))
                    for g in found:
                        self.group_callers[g].append(site)
                continue
            name = self.s.m(mid)[M_CALLS][i][0]
            if name == "newInstance":
                found[self.group([m for m in self.created if c.args or not self.s.m(m)[M_PARAMS]])] = None
            elif name in ("invoke", "invokeExact", "invokeWithArguments") and self.typed(mid, c.where)[0].split(".")[-1] in ("Method", "MethodHandle"):
                made = self.created if self.typed(mid, c.where)[0].endswith("MethodHandle") else []
                found[self.group(list(dict.fromkeys(self.invocable + made)))] = None
            elif name in STREAMS and self.is_stream(mid, c.where):
                found[self.streams[STREAMS[name]]] = None
                if STREAMS[name] == "read":
                    self.revives.add(mid)
            ways = () if self.targets(mid, i) else self.serializes(mid, c, name)
            for way in ways:
                found[self.streams[way]] = None
            if "read" in ways and ("deserializ" in name.lower() or name in ("clone", "get", "getObject")):
                self.revives.add(mid)
            if not self.targets(mid, i) and self.may_write(mid, c):
                found[self.streams["write"]] = None
            for x in dict.fromkeys(c.shapes + (c.where,) if name != "<init>" and c.where[:1] != "^" else c.shapes):     # super.m() runs the parent
                found.update(dict.fromkeys(self.touched(mid, name, x, x is c.where)))
            if c.where[:1] == "^" or c.where == "" and (mid, i) in self.open:       # the library parent calls what its child overrides
                found[self.entry_group(self.s.m_type[mid])] = None
            held = self.held_by.get(("C", mid, i), ())
            if held and id(held) not in self.held_groups:
                self.held_groups[id(held)] = dict.fromkeys(map(self.entry_group, held))
            found.update(self.held_groups[id(held)] if held else ())
            if name not in NAMING:
                found.update(dict.fromkeys(self.group(self.s.type_methods[t].get("<init>", ())) for t in self.named_classes(mid, c.shapes)))
            found.pop(-1, None)
            if found:
                self.lib[site] = self.same.setdefault(tuple(found), tuple(found))
                for g in found:
                    self.group_callers[g].append(site)

    def is_stream(self, mid, shape):
        """Can the receiver be an object stream? By its library parents, and an unknown type can be one."""
        written, _, at = self.typed(mid, shape)
        t = self.named(written, at, mid) if written and at >= 0 else -1
        names = self.lib_ups(t) if t >= 0 else {written.split(".")[-1]}
        return not written or bool(names & OBJECT_STREAMS)

    def may_write(self, mid, c):
        """A call of a library outside java.* and javax.* that gets a serializable object of the project, or a value of unknown type."""
        owner, _, at = self.typed(mid, c.where) if c.where else ("", (), -1)
        if not owner or at < 0 or owner in WIDER or owner in FINAL or self.named(owner, at, mid) >= 0 or self.standard(owner, at):
            return False
        return any(self.writable(mid, x) for x in c.shapes)

    def writable(self, mid, shape):
        name, _, at = self.typed(mid, shape)
        if shape == "0":
            return False
        if not name or name == "Object":
            return True
        t = self.named(name, at, mid) if at >= 0 else -1
        return t >= 0 and any(u in self.serial_set for u in self.tree(t))

    def serializes(self, mid, c, name):
        """Ways in which a library call writes and reads objects without a stream of the program: SerializationUtils.clone, MarshalledObject.get."""
        owner = self.typed(mid, c.where)[0].split(".")[-1] if c.where else ""
        if owner in SERIALIZERS:
            return ("write",) if name == "<init>" else ("read",) if name in ("get", "getObject") else ()
        if "serializ" not in f"{name} {owner}".lower():
            return ()
        return "read", "write"

    def named_classes(self, mid, shapes):
        """Project classes that the arguments name, by X.class or a literal: the library can create an object of one."""
        for shape in shapes:
            name, args, at = self.typed(mid, shape)
            if name in ("String", "Class") and args and args[0][0]:
                t = self.s.type_id.get(args[0][0], -1) if name == "String" else self.named(args[0][0], at, mid)
                if t >= 0:
                    yield t

    def stream_methods(self, way):
        """Methods that the library runs when it reads or writes objects: by name, and the constructor without arguments of a parent that is not serializable."""
        s, out = self.s, []
        for t in self.serial:
            for name, argc in SERIAL[way]:
                out += [m for m in s.type_methods[t].get(name, ()) if len(s.m(m)[M_PARAMS]) == argc]
            if way == "read":
                for u in self.line(t):
                    if u != t and u not in self.serial_set or "Externalizable" in self.lib_ups(u):
                        out += self.construct(u, 0)
        return list(dict.fromkeys(out))

    def group(self, ms):
        """Number of a shared list of methods, -1 for the empty one."""
        key = tuple(ms)
        g = self.group_ids.get(key, -1)
        if g < 0 and key:
            g = self.group_ids[key] = len(self.groups)
            self.groups.append(key)
            keyed = all(self.s.m(m)[M_NAME] in ("equals", "hashCode", "compareTo", "compare") for m in key)
            self.steps.append((STEP["call"] if keyed else STEP["library"]) + 0.25 * math.log2(len(key)))
            for m in dict.fromkeys(key):
                self.member_of[m].append(g)
        return g

    def implied(self, mid, atom):
        """Group of the methods that turn an object into text or give its elements, -1 when there are none."""
        key = (mid, atom)
        if key not in self.implied_memo:
            if atom[0] == "s":
                ms = self.texts(mid, atom[1])
            else:
                kind = self.typed(mid, atom[1])[0:3:2] + (tuple(self.held(mid, atom[1])),)     # many loops go over the same type
                ms = self.element_memo.get(kind)
                if ms is None:
                    ms = self.element_memo[kind] = self.elements(mid, atom[1])
            self.implied_memo[key] = self.group(ms)
        return self.implied_memo[key]

    def object_group(self, name, tid=-1):
        if (name, tid) not in self.object_groups:
            self.object_groups[name, tid] = self.group(self.on_objects(name, tid))
        return self.object_groups[name, tid]

    def entry_group(self, tid):
        if tid not in self.entry_groups:
            self.entry_groups[tid] = self.group(self.entries(tid))
        return self.entry_groups[tid]

    def can_call(self, u, v):
        """Does the graph have the call?"""
        if u not in self.reach_memo:
            direct, groups, homes = set(), set(), set()
            for m in [u] + self.implicit.get(u, []):
                direct.update(self.implicit.get(m, ()))
                groups.update(self.hidden.get(m, ()))
                for i, ts in enumerate(self.s.targets_of.get(m, ())):
                    direct.update(ts)
                    groups.update(self.lib.get((m, i), ()))
                    if (m, i) in self.enters:
                        homes.add(self.enters[m, i])
            self.reach_memo[u] = direct, groups, homes
        direct, groups, homes = self.reach_memo[u]
        return v in direct or any(g in groups for g in self.member_of.get(v, ())) or any(v in self.inner[h] for h in homes)

    def touched(self, mid, call, shape, receiver):
        """Groups of the methods of one object that the library can run during the call."""
        if shape[:1] == "|":
            return list(dict.fromkeys(g for x in self.facts(mid).choices[int(shape[1:])] for g in self.touched(mid, call, x, receiver)))
        name, args, at = self.typed(mid, shape)
        if not name and receiver and call in ("equals", "hashCode", "compareTo", "toString"):
            return [self.object_group(call)]          # the type was not found out: an object of any class
        if not name or name in WIDER or self.final_name(name, at):
            return []
        out = []
        keys = ("equals", "hashCode", "compareTo") if call not in TEXT else ("toString",)
        t = self.named(name, at, mid)
        if t >= 0:
            out.append(self.entry_group(t))
            for u in self.tree(t) if self.marks else ():
                for x in self.marks.get(u, ()):
                    out += [self.group(self.s.type_methods[x].get("<init>", [])), self.entry_group(x)]
            if receiver:
                return out + ([self.object_group(call, t)] if call in ("equals", "hashCode", "compareTo", "toString") else [])
            return out + [self.object_group(x, t) for x in dict.fromkeys(keys + ("toString",))]
        if name == "Object" or self.bound(name, at, mid):
            if call in ("equals", "hashCode", "compareTo", "toString") and receiver:
                return [self.object_group(call)]
            return [] if call in QUIET else [self.object_group(x) for x in dict.fromkeys(keys + ("toString",))]
        lib = self.library(name, at)
        for u in self.classes(lib):
            if lib not in COMMON or receiver and lib == "Thread":
                out.append(self.entry_group(u))
            elif receiver and self.extends_library(u) and not self.declared(u, call, -1):    # the inherited method calls what the class overrides
                out.append(self.entry_group(u))
            elif not receiver:
                out.append(self.group([m for x in ("iterator", "size", "toArray", "entrySet", "get", "contains", "isEmpty", "keySet") for m in self.declared(u, x, -1)] + self.iteration(u)))
        listed = {lib} | set(JDK.get(lib, "").split())
        if not args and listed & {"Collection", "Map"}:
            args = (("Object", ()),)
        if call in ("add", "addAll", "get", "set", "put") and receiver and "List" in listed:
            return out                                # a list compares its elements only when it looks for one of them
        if call not in QUIET:
            for a in args:
                if a[0] == "Object" or a[0] and self.bound(a[0], at, mid):
                    out += [self.object_group(x) for x in dict.fromkeys(keys + ("toString",))]     # any library code can run them
                    continue
                u = self.named(a[0], at, mid) if a[0] else -1
                if u >= 0:
                    out += [self.object_group(x, u) for x in keys] + [self.entry_group(u)]
                elif a[0] and self.library(a[0], at) not in COMMON:
                    out += [self.entry_group(u) for u in self.classes(self.library(a[0], at))]
        return out

    def iteration(self, t):
        """Methods that a for-each loop over the type runs."""
        out = list(self.on_objects("iterator", t))
        for m in list(out):
            for x in self.made_in(m) | {self.s.m_type[m]}:
                out += [u for name in ("hasNext", "next") for u in self.declared(x, name, 0)]
        return out

    def entries(self, tid):
        """Methods of a class that can override something declared outside the project: the marked ones, and the others when the class marks none."""
        if tid not in self.entry_memo:
            out = {}
            if self.outside(tid):
                for t in list(self.line(tid)) + list(self.tree(tid)):
                    if self.outside(t):
                        for name, ids in self.s.type_methods[t].items():
                            if name[0] != "<":
                                out.update(dict.fromkeys(m for m in ids if not self.s.m(m)[M_FLAGS] & F_STATIC and (
                                    self.s.m_local[m] in self.parsed[self.s.m_file[m]][5] or not self.is_new(m) or not self.unknown_up(self.s.m_type[m]) and self.overrides_library(m)) and self.can_override(m)))
            self.entry_memo[tid] = list(out)
        return self.entry_memo[tid]

    def can_override(self, m):
        """Can the method that a library calls on an object be this one? A library does not see every method."""
        f, tid = self.s.m(m), self.s.m_type[m]
        if (f[M_NAME], len(f[M_PARAMS])) in HOOKS and tid in self.serial_set:
            return False                                       # only reading or writing a stream runs it: self.streams
        if f[M_FLAGS] & F_ANNOTATED:
            return True                                        # a framework can call it by reflection
        if f[M_FLAGS] & F_PRIVATE:                             # JLS 8.4.8: not inherited, so it overrides nothing
            return bool(SETTER.fullmatch(f[M_NAME])) and len(f[M_PARAMS]) == 1     # but Jackson calls private setters
        if f[M_FLAGS] & F_PACKAGE and self.s.type_facts(tid)[1] != "interface":
            return self.under_library_class(tid)
        return bool(BEAN.fullmatch(f[M_NAME])) or self.overrides_library(m)      # reflection finds accessors by their names

    def under_library_class(self, tid):
        """Is there a superclass without a source that can be in the package of the class? Then a method without an access modifier can override its method.
        Only a class of java.* and javax.* surely is in another package."""
        for t in self.line(tid):
            fi, ti = self.s.types[t]
            if ti in self.parsed[fi][9]:
                up = self.s.type_facts(t)[2][0]
                if self.s.resolve_type(up, t) < 0 and not self.standard(up, t):
                    return True
        return False

    def extends_library(self, tid):
        """Is one of its superclasses without a source?"""
        for t in self.line(tid):
            fi, ti = self.s.types[t]
            if ti in self.parsed[fi][9] and self.s.resolve_type(self.s.type_facts(t)[2][0], t) < 0:
                return True
        return False

    def standard(self, name, tid):
        """Is it surely a type of java.* or javax.*?"""
        head = name.split(".")[0]
        exact, wild = self.s.imports[self.s.types[tid][0]]
        full = name if head[:1].islower() else exact.get(head, "")
        if full:
            return full.startswith(("java.", "javax."))
        return head in JAVA_LANG or head in JDK and any(w.startswith(("java.", "javax.")) for w in wild)

    def is_new(self, m):
        """The method has no @Override although the class marks its other overrides, and nothing else says that the library knows it."""
        if self.library_methods is None:
            self.library_methods = {x for asked in self.asked.values() for x in asked}
            for fi, p in enumerate(self.parsed):
                self.library_methods |= {(f[M_NAME], len(f[M_PARAMS])) for f in (self.s.files[fi][1][3][k] for k in p[5])}
        f, fi = self.s.m(m), self.s.m_file[m]
        if (f[M_NAME], len(f[M_PARAMS])) in self.library_methods:
            return False
        marked = self.parsed[fi][5]
        return any(self.s.m_local[x] in marked for ids in self.s.type_methods[self.s.m_type[m]].values() for x in ids)

    def below(self, tid, name, argc):
        """The method is inherited from a library class; the implementations are in the project subclasses."""
        return list(dict.fromkeys(m for t in self.tree(tid) for m in self.declared(t, name, argc) if not self.s.m(m)[M_FLAGS] & F_STATIC))

    def heirs(self, name, n):
        """Receiver of unknown type: every project method with this name and arity."""
        return [m for m in self.s.by_name.get(name, ()) if len(self.s.m(m)[M_PARAMS]) == n]

    def places(self, mid, recv, name):
        """The places that a name can mean: one, or every field with the name when the type of the object is not known."""
        p = self.place(mid, recv, name)
        if p:
            return [p]
        if recv == "" or self.typed(mid, recv)[0]:
            return []
        if self.fields_named is None:
            self.fields_named = defaultdict(list)
            for t in range(len(self.s.types)):
                for x in self.s.type_facts(t)[5]:
                    self.fields_named[x].append(t)
        return [("F", (t, name)) for t in self.fields_named.get(name, ())]

    def outside(self, tid):
        """Does the class have a supertype that is not in the project?"""
        if tid not in self.out_memo:
            self.out_memo[tid] = False
            ups = self.s._supers(tid)
            self.out_memo[tid] = len(ups) < len(self.s.type_facts(tid)[2]) or any(self.outside(u) for u in ups)
        return self.out_memo[tid]

    # ---------- names ----------
    def own_field(self, tid, name):
        key = (tid, name)
        if key not in self.field_memo:
            self.field_memo[key] = next((t for t in self.line(tid) if name in self.s.type_facts(t)[5] and (t == tid or not self.private_field(t, name))), -1)
        return self.field_memo[key]

    def private_field(self, tid, name):
        fi, ti = self.s.types[tid]
        return (ti, name) in self.parsed[fi][10]

    def place(self, mid, recv, name):
        """('F', (type, name)) or ('L', method, name) for a name that is not a local of the method."""
        if not self.settled:
            return self.find_place(mid, recv, name)
        key = (mid, recv, name)
        if key not in self.place_memo:
            self.place_memo[key] = self.find_place(mid, recv, name)
        return self.place_memo[key]

    def find_place(self, mid, recv, name):
        tid = self.s.m_type[mid]
        if recv != "":
            if recv == "^":                                       # super.x: the lookup starts at the parent
                owner = next((u for u in self.s._supers(tid) if self.s.type_facts(u)[1] != "interface"), -1)
                t = self.own_field(owner, name) if owner >= 0 else self.library_field(tid, name)
            else:
                owner = self.type_of(mid, recv)
                t = self.own_field(owner, name) if owner >= 0 else -1
            if t < 0 and owner >= 0:
                t = self.library_field(owner, name)
            return ("F", (t, name)) if t >= 0 else None
        while tid >= 0:
            t = self.own_field(tid, name)
            if t < 0:
                t = self.library_field(tid, name)                 # inherited members come before those of the outer class
            if t >= 0:
                return ("F", (t, name))
            m = self.encl.get(tid)
            if m is not None:
                F = self.facts(m)
                x = F.scopes.get(self.s.types[tid][1], {}).get(name, name)
                if x in F.types:
                    return ("L", m, x)
            tid = self.s.outer(tid)
        owner = self.imported_field(self.s.m_file[mid], name)
        return ("F", (owner, name)) if owner >= 0 else None

    def library_field(self, tid, name):
        """A field that a parent in the JDK declares: the objects of the project class under that parent keep it. -1 when there is none."""
        for u in self.line(tid):
            for up in self.s.type_facts(u)[2]:
                if self.s.resolve_type(up, u) < 0:
                    full = self.jdk_full(up, u)
                    f = jdk.table().field(full, name) if full else None
                    if f and not f[2]:
                        return u
        return -1

    def imported_field(self, fi, name):
        """Class of a field that import static brings into the file, -1 when there is none."""
        for cls in self.statics[fi].get(name) or self.static_all[fi]:
            t = self.s.type_id.get(cls, self.s.type_id.get("$".join(cls.rsplit(".", 1)), -1))
            owner = self.own_field(t, name) if t >= 0 else -1
            if owner >= 0:
                return owner
        return -1

    def type_of(self, mid, recv):
        """Project type of the object described by recv, -1 when it is not a project type."""
        name, _, tid = self.typed(mid, recv)
        return self.named(name, tid, mid) if name and tid >= 0 else -1

    def named(self, name, tid, mid=-1):
        """Project type of a written name; a type variable stands for its bound."""
        if name[:1] == "&":
            return int(name[1:].rstrip("[]"))
        if name[:1] == "@":
            return self.s.first_type[self.s.types[tid][0]] + int(name[1:].rstrip("[]"))     # an array of the own type
        m = mid if "." not in name else None
        while m is not None and m >= 0 and self.s.local:
            local = self.local_types().get((m, name), -1)
            if local >= 0:
                return local
            m = self.encl.get(self.s.m_type[m])
        b = self.bound(name, tid, mid) if "." not in name else None
        for up in b or ():
            t = self.s.resolve_type(up, tid)
            if t < 0 and up != name:
                t = next((x for x in (self.s.resolve_type(u, tid) for u in self.bound(up, tid, mid) or ()) if x >= 0), -1)
            if t >= 0:
                return t
        if b:
            return -1
        t = self.s.resolve_type(name, tid)
        return self.s.constant(name, tid) if t < 0 and "." in name else t

    def local_types(self):
        if "locals_memo" not in self.__dict__:
            self.locals_memo = {(self.encl[t], javafacts.simple_name(self.s.type_facts(t)[0])): t for t in self.s.locals if t in self.encl}
        return self.locals_memo

    def bound(self, name, tid, mid):
        """Bounds of a type variable, None for other names."""
        name = name.rstrip("[]")
        if mid >= 0:
            b = self.parsed[self.s.m_file[mid]][4].get((None, self.s.m_local[mid], name))
            if b:
                return b
        while tid >= 0:
            fi, ti = self.s.types[tid]
            b = self.parsed[fi][4].get((ti, name))
            if b:
                return b
            tid = self.s.outer(tid)
        return None

    def bound_arguments(self, name, tid, mid):
        """(bound, its type arguments) of a type variable that is bounded by a generic type."""
        name = name.rstrip("[]")
        if mid >= 0:
            got = self.parsed[self.s.m_file[mid]][4].get(("args", None, self.s.m_local[mid], name))
            if got:
                return got
        while tid >= 0:
            fi, ti = self.s.types[tid]
            got = self.parsed[fi][4].get(("args", ti, None, name))
            if got:
                return got
            tid = self.s.outer(tid)
        return None

    def actual(self, name, tid, args, at, owner):
        """What a type variable of the class owner stands for in an object of type tid<args>."""
        env, queue, seen = {}, [(tid, args, at)], {tid}
        while queue:
            t, args, at = queue.pop(0)
            fi, ti = self.s.types[t]
            limits = self.parsed[fi][4]
            names = [k[1] for k in limits if len(k) == 2 and k[0] == ti]
            env = dict(zip(names, [(a[0], a[1], at) for a in args]))
            if t == owner:
                return env.get(name)
            for up, given in zip(self.s.type_facts(t)[2], self.parsed[fi][7].get(ti, ())):
                u = self.s.resolve_type(up, t)
                if u >= 0 and u not in seen:
                    seen.add(u)
                    queue.append((u, tuple((env[a[0]][0], env[a[0]][1]) if a[0] in env else a for a in given), t if not any(a[0] in env for a in given) else at))
        return None

    def library_args(self, tid, method=""):
        """Type arguments that a project type gives to its library supertype: to the one that has the method, else to the first one."""
        first = "", (), -1
        for t in self.line(tid):
            fi, ti = self.s.types[t]
            for up, given in zip(self.s.type_facts(t)[2], self.parsed[fi][7].get(ti, ())):
                if given and self.s.resolve_type(up, t) < 0:
                    full = self.jdk_full(up, t) if method else None
                    if not method or full and jdk.table().methods(full, method):
                        return up, given, t
                    if first[2] < 0:
                        first = up, given, t
        return first

    def typed(self, mid, recv, depth=0):
        """(type name as written, its type arguments, class where the name is written)."""
        if not self.settled or depth:
            return self.find_type(mid, recv, depth)
        key = (mid, recv)
        if key not in self.type_memo:
            self.type_memo[key] = self.find_type(mid, recv, 0)
        return self.type_memo[key]

    def find_type(self, mid, recv, depth):
        s, tid = self.s, self.s.m_type[mid]
        none = ("", (), -1)
        if depth > 8 or recv == "!":
            return none
        if recv == "":
            return "@%d" % s.types[tid][1], (), tid
        c, rest = recv[0], recv[1:]
        if c == "T":
            name = rest[1:]
            if "." in name and not name.endswith("[]") and s.resolve_type(name, tid) < 0:
                owner, _, last = name.rpartition(".")
                got = self.typed(mid, "T:" + owner, depth + 1) if owner[:1].isupper() or "." in owner else none
                t = self.named(got[0], got[2], mid) if got[0] else -1
                f = self.own_field(t, last) if t >= 0 else -1
                if f >= 0:
                    return s.type_facts(f)[5][last], self.parsed[s.types[f][0]][2].get((s.types[f][1], last), ()), f
                full = self.jdk_full(owner, tid) if t < 0 else None
                field = self.jdk_field(full, last, tid) if full else None
                if field:
                    return field
                if t < 0 and last.isupper() and owner.rsplit(".", 1)[-1][:1].isupper() and owner not in BOXES:
                    return none                                           # a constant of another library, not a nested type
                if owner in BOXES or CONSTANT.fullmatch(last):          # a constant of a library class
                    return (BOXES[owner], (), tid) if owner in BOXES else none
            return name, (), tid
        if c == "@":
            return recv, (), tid
        if c == "|":
            return self.common(mid, [self.typed(mid, x, depth + 1) for x in self.facts(mid).choices[int(rest)]])
        if c == "p":                                                 # component of a record
            place, record = rest.split("|", 1)
            t = self.type_of(mid, record)
            fields = list(s.type_facts(t)[5]) if t >= 0 else []
            if int(place) >= len(fields):
                return none
            fi, ti = s.types[t]
            return s.type_facts(t)[5][fields[int(place)]], self.parsed[fi][2].get((ti, fields[int(place)]), ()), t
        if c == "$":
            return self.facts(mid).written[int(rest)] + (tid,)
        if c == "[":
            name, args, at = self.typed(mid, rest, depth + 1)
            return (name[:-2], args, at) if name.endswith("[]") else none
        if c == "\\":
            return "λ", (self.typed(mid, rest, depth + 1),), tid
        if c == "N":
            name, outer = rest[1:].split("|", 1)
            t = self.type_of(mid, outer)
            return name, (), t if t >= 0 else tid
        if c == "%":
            n, rest = rest.split(":", 1)
            a, b = self.typed(mid, rest[:int(n)], depth + 1)[0], self.typed(mid, rest[int(n):], depth + 1)[0]
            if "String" in (a, b):
                return "String", (), tid
            a, b = BOXES.get(a, a), BOXES.get(b, b)
            if a not in WIDER or b not in WIDER:
                return none
            return next((x for x in ("double", "float", "long") if x in (a, b)), "int"), (), tid
        if c == "^":
            ti = s.types[tid][1]
            if not rest and ti not in self.parsed[s.types[tid][0]][9] and s.type_facts(tid)[1] == "class":
                return "Object", (), tid                                  # no extends: the interfaces are not the superclass
            if rest:                                                  # X.super
                t = self.named(rest, tid, mid)
                if t >= 0 and s.type_facts(t)[1] == "interface":
                    return "&%d" % t, (), tid
                tid = t if t >= 0 else tid
            up = s._supers(tid)
            if up:
                return "@%d" % s.types[up[0]][1], (), up[0]
            ups = s.type_facts(tid)[2]
            return (ups[0], (), tid) if ups else none
        if c == "?" or c == ".":
            inner = ""
            if c == ".":
                rest, inner = rest.split("|", 1)
                if rest == "length" and self.typed(mid, inner, depth + 1)[0].endswith("[]"):
                    return "int", (), tid
            p = self.place(mid, inner, rest)
            if p and p[0] == "F" and p[1][1] not in s.type_facts(p[1][0])[5]:
                p = None                                        # a field of a library parent: the table of the JDK has its type
            if p and p[0] == "F":
                t, x = p[1]
                fi, ti = s.types[t]
                name, args = s.type_facts(t)[5][x], self.parsed[fi][2].get((ti, x), ())
                if inner and self.bound(name, t, -1):
                    r = self.typed(mid, inner, depth + 1)
                    return self.actual(name, self.named(r[0], r[2], mid), r[1], r[2], t) or (name, args, t)
                return name, args, t
            if p:
                return self.typed(p[1], "=" + p[2], depth + 1)
            if inner:
                owner = self.typed(mid, inner, depth + 1)
                full = self.jdk_full(owner[0], owner[2]) if owner[0] else None
                got = self.jdk_field(full, rest, owner[2]) if full else None
            else:
                got = self.inherited_field(tid, rest)
            if got:
                return got
            named = rest[:1].isupper() or rest[:1] == "$" or rest in s.small
            return (rest, (), tid) if c == "?" and named and (not CONSTANT.fullmatch(rest) or s.resolve_type(rest, tid) >= 0) else none
        if c == "L":
            return self.lambda_param(mid, *map(int, rest.split(":")), depth)
        if c == "=":
            F = self.facts(mid)
            if F.types.get(rest):
                return F.types[rest], F.args.get(rest, ()), tid
            if rest in F.hints:
                got = self.typed(mid, F.hints[rest], depth + 1)
                if got[0] or got[2] == -2:
                    return got
            for d in F.defs.get(rest, ()):
                code = [a for a in d.atoms if a[0] == "i"]
                got = self.typed(mid, code[0][1], depth + 1) if code else none
                if not code and len(d.atoms) == 1:
                    (a,) = d.atoms
                    got = self.typed(mid, "#%d" % a[1] if a[0] == "c" else "=" + a[1] if a[0] == "v" and a[1] != rest else
                                     ("?" + a[2] if a[1] == "" else "." + a[2] + "|" + a[1]) if a[0] == "f" else "!", depth + 1)
                t = self.named(got[0], got[2], mid) if got[0] and got[2] >= 0 else -1
                if code and got[0].endswith("[]"):
                    return got[0][:-2], (), got[2]
                if code and t >= 0:
                    element = self.iterated(t)
                    if element:
                        return element
                    got, t = self.library_args(t), -1
                if got[1] and t < 0:
                    return got[1][-1][0], got[1][-1][1], got[2]
                if not code and any(rest in names for names in F.functions):
                    continue
                if got[0]:
                    return got
            return none
        if c == "#":
            return self.result(mid, int(rest), depth)
        return none

    def is_variable(self, t, name):
        """Is the name a type variable of the method itself?"""
        return (None, self.s.m_local[t], name) in self.parsed[self.s.m_file[t]][4]

    def fixed(self, got):
        """A type that does not depend on the place where it is written."""
        t = self.named(got[0], got[2]) if got[0] and got[2] >= 0 else -1
        return ("&%d" % t if t >= 0 else got[0], tuple(self.fixed((a[0], a[1], got[2])) or a for a in got[1])) if got[0] else None

    def inferred(self, mid, call, t, var, depth):
        """What a type variable of the called method stands for, by the arguments of the call."""
        if call.witness:                              # <Item>first(...): the call says what the variables are
            declared = [key[2] for key in self.parsed[self.s.m_file[t]][4] if len(key) == 3 and key[1] == self.s.m_local[t]]
            if var in declared and declared.index(var) < len(call.witness):
                name, args = call.witness[declared.index(var)]
                return name, args, self.s.m_type[mid]
        F, found = self.facts(t), []
        for x, shape in zip(F.params, call.shapes):
            k = -1
            if F.types.get(x) != var:
                k = next((k for k, a in enumerate(F.args.get(x, ())) if a[0] == var), -1)
                if k < 0:
                    continue
            got = self.typed(mid, shape, depth + 1)
            if k >= 0:
                got = (got[1][k][0], got[1][k][1], got[2]) if k < len(got[1]) and got[0] != "λ" else ("", (), -1)
            if got[0] and got[0] != "λ" and not self.bound(got[0], got[2], mid):
                found.append((BOXED.get(got[0], got[0]),) + tuple(got[1:]))
        return self.common(mid, found)

    def common(self, mid, found):
        """Type of a value that can come from several places: the nearest supertype of the project that all of them have, else the first known one."""
        found = [x for x in found if x[0]]
        plain = [BOXES.get(x[0], x[0]) for x in found]
        if len(plain) > 1 and any(x[0] in WIDER for x in found) and all(x in WIDER for x in plain):
            return next((x for x in ("double", "float", "long", "int") if x in plain), plain[0]), (), found[0][2]
        classes = [self.named(x[0], x[2], mid) for x in found]
        if len(set(classes)) > 1 and min(classes) >= 0:
            shared = next((t for t in self.line(classes[0]) if all(t in self.line(u) for u in classes)), -1)
            return ("&%d" % shared, (), found[0][2]) if shared >= 0 else ("", (), -1)
        return found[0] if found else ("", (), -1)

    def result(self, mid, i, depth):
        """Type of the value that a call returns."""
        s, tid, none = self.s, self.s.m_type[mid], ("", (), -1)
        call = self.facts(mid).calls.get(i)
        if call is None:
            return none
        ts = self.targets(mid, i)
        if ts and (mid, i) not in self.open and (mid, i) not in self.unknown_calls:      # the object may be of a library type
            t = ts[0]
            d = s.m(t)
            if d[M_NAME] == "<init>":
                return "@%d" % s.types[s.m_type[t]][1], (), s.m_type[t]
            name, args, at = d[M_RET], self.parsed[s.m_file[t]][3].get(s.m_local[t], ()), s.m_type[t]
            var = name.rstrip("[]")
            if args and any(self.is_variable(t, a[0]) for a in args):
                args = tuple(self.fixed(self.inferred(mid, call, t, a[0], depth)) or a if self.is_variable(t, a[0]) else a for a in args)
            if self.is_variable(t, var):
                got = self.inferred(mid, call, t, var, depth)
                if got[0]:
                    return got[0] + name[len(var):], got[1], got[2]
                limit = self.parsed[s.m_file[t]][4][None, s.m_local[t], var][0]
                return (limit + name[len(var):], (), at) if limit != "Object" else none
            elif self.bound(var, at, -1) and (call.where not in ("", "^") or s.m_type[t] != tid):
                r = self.typed(mid, "" if call.where == "^" else call.where, depth + 1)
                limit = self.bound_arguments(r[0], r[2], mid) if r[0] else None
                if limit:                                             # T extends Element<T>: the arguments of the bound
                    r = limit[0], limit[1], r[2]
                rt = self.named(r[0], r[2], mid) if r[0] and r[2] >= 0 else -1
                got = self.actual(var, rt, r[1], r[2], at) if rt >= 0 else None
                if got and got[0]:
                    return got[0] + name[len(var):], got[1], got[2]
            return name, args, at
        if call.name == "<init>":
            return call.where if call.where[:1] == "@" else call.where[2:].split("|")[0], (), tid
        if call.name in ANY_RESULT:
            return ANY_RESULT[call.name], (), tid
        name, args, at = self.typed(mid, call.where, depth + 1)
        t = self.named(name, at, mid) if name and at >= 0 else -1
        full = self.jdk_full(name, at) if name and t < 0 else None
        if t >= 0:
            given = self.library_args(t, call.name)
            full = self.jdk_full(given[0], given[2]) if given[0] else None
        if full:
            receiver = (name, args, at) if t < 0 else given
            got = self.jdk_result(mid, call, full, receiver[1], receiver[2], depth)
            if got:
                return got
        if (name, call.name) in RESULT:
            return RESULT[name, call.name], (), tid
        if t >= 0:
            name, args, at = given
        if call.name in RECAST:
            got = next((self.typed(mid, x, depth + 1) for x in call.shapes if x[:1] in "#\\"), none)
            got = got[1][0] if got[0] == "λ" else got
            return (name, ((got[0], got[1]),), got[2]) if got[0] and name else none
        if args:
            if call.name in KEEP and (call.name != "peek" or name.endswith("Stream")):
                return RENAMED.get(call.name, name), args, at
            pick = args[0] if call.name in ("keySet", "getKey", "firstKey", "lastKey", "floorKey", "ceilingKey", "lowerKey", "higherKey") else args[-1]
            if call.name in ("values", "keySet", "navigableKeySet") or call.name == "get" and name.endswith("Multimap"):
                return "Collection" if call.name in ("values", "get") else "Set", (pick,), at
            if call.name in ELEMENT:
                return pick[0], pick[1], at
        return none

    # ---------- who changes what ----------
    def index(self, mid):
        F, found = self.facts(mid), {}

        def held(root):
            """Fields and variables that hold the object, found once for all uses in the method."""
            if root not in found:
                names = set()
                found[root] = self.fields_of(self.follow(mid, root, set(), names)), names
            return found[root]

        def note(root, change):
            fields, names = held(root)
            for p in fields:
                self.writers[p[1]].append(change)
            for p in names:
                self.changed[p[1:]].append(change)

        for w in F.writes:
            for p in self.places(mid, w.recv, w.name):
                (self.writers[p[1]] if p[0] == "F" else self.changed[p[1:]]).append((mid, w.atoms, w.ctrl, False, w.line))
        for root, atoms, ctrl, line in F.stores:
            change = mid, atoms, ctrl, True, line
            fields, names = held(root)
            for p in fields:
                self.writers[p[1]].append(change)
            for p in names:
                if p != ("L", mid, root[1]) or root[1] in F.params:
                    self.changed[p[1:]].append(change)
        for i, c in F.calls.items():
            if c.root:
                site = mid, i                                    # one object for all lists that it goes into
                for p in held(c.root)[0]:
                    self.invoked[p[1]].append(site)
            ts = self.targets(mid, i)
            if ts:
                for k, r in enumerate(c.roots):
                    if r:
                        site = mid, i, k
                        for places in held(r):
                            for p in places:
                                self.passed[p].append(site)
                if (mid, i) not in self.open:
                    continue                           # otherwise the object may be a library one: writer.write() on a StringWriter
            content = frozenset().union(*c.args)
            change = mid, content, c.ctrl, True, c.line
            if self.on_this(mid, i, c) and (c.name == "<init>" or c.name.startswith(MUTATORS)):
                self.writers[self.s.m_type[mid], THIS].append(change)
            if c.root and (c.bare or c.name.startswith(MUTATORS)):
                note(c.root, change)
            if c.name in FILL:
                for r in c.roots:
                    if r:
                        note(r, (mid, content | c.recv, c.ctrl, True, c.line))
            if c.name not in QUIET:
                # Code without a source can change what it is given, whatever its name is. The names above only make the step cheaper.
                weak = mid, frozenset([("c", i)]), c.ctrl, True, c.line, True
                given = [(c.root, c.where)] if c.root and not (c.bare or c.name.startswith(MUTATORS)) else []
                given += [] if c.name in FILL else list(zip(c.roots, c.shapes))
                for root, shape in given:
                    if root and self.can_be_changed(mid, shape):
                        note(root, weak)

    def can_be_changed(self, mid, shape):
        name = self.typed(mid, shape)[0].split(".")[-1]
        return not (name in WIDER or name in FINAL or name in IMMUTABLE)

    def on_this(self, mid, i, c):
        """A call of an inherited library method on the object itself."""
        if c.name == "<init>":                              # super(x) of a library class
            return c.where == "^" and not self.targets(mid, i)
        return not c.root and c.where in ("", "^") and (mid, i) in self.open

    def holders(self, mid, root):
        """Variables and fields that hold the object named by root."""
        names = set()
        return names.union(self.fields_of(self.follow(mid, root, set(), names)))

    def bit(self, field):
        """A set of fields is a number with one bit for each of them: sets of thousands of fields are joined millions of times."""
        k = self.field_numbers.setdefault(field, len(self.field_list))
        if k == len(self.field_list):
            self.field_list.append(field)
        return 1 << k

    def fields_of(self, bits):
        if bits not in self.fields_memo:
            text, out = bin(bits)[:1:-1], []
            k = text.find("1")
            while k >= 0:
                out.append(self.field_list[k])
                k = text.find("1", k + 1)
            self.fields_memo[bits] = out
        return self.fields_memo[bits]

    def follow(self, mid, root, seen, names):
        """Fields (as bits) that hold the object named by root, followed through local aliases, fields, getters and containers; the variables go into names."""
        if (mid, root) in seen:
            return 0
        seen.add((mid, root))
        out = 0
        if root[0] == "f":
            p = self.place(mid, root[1], root[2])
            if p and p[0] == "F":
                out = self.bit(p)
                for m, roots in self.field_values.get(p[1], ()):                  # two fields can hold one object
                    for r in roots:
                        out |= self.follow(m, r, seen, names)
            elif p:
                names.add(p)
            return out
        F = self.facts(mid)
        if root[0] == "t":                                  # the object itself: what its library parent keeps
            return self.bit(("F", (self.s.m_type[mid], THIS)))
        if root[0] == "v":
            names.add(("L", mid, root[1]))
            for a in F.aliases.get(root[1], ()):
                if a != root:
                    out |= self.follow(mid, a, seen, names)
            return out
        c, ts = F.calls.get(root[1]), self.targets(mid, root[1])
        if c and c.name == "<init>":
            for r in () if ts else c.roots:
                if r:
                    out |= self.follow(mid, r, seen, names)
            return out
        out, params = self.given_back(ts)
        for k in params if c is not None and c.roots else ():                     # the method returns this parameter: a second name of the argument
            r = c.roots[min(k, len(c.roots) - 1)]
            if r:
                out |= self.follow(mid, r, seen, names)
        if (not ts or (mid, root[1]) in self.open) and c is not None:       # a library call can return a part of its receiver or an argument
            for r in (c.root,) + c.roots:
                if r:
                    out |= self.follow(mid, r, seen, names)
        return out

    def given_back(self, ts):
        """What the getters of all these methods give. A call can have thousands of targets, and thousands of calls the same ones."""
        memo = {} if self.real is not None else self.given_memo if self.solving is None else self.given_round     # inside the solving the answer is not finished
        if self.real is None and id(ts) in self.given_memo:
            return self.given_memo[id(ts)]
        if id(ts) not in memo:
            fields, params = 0, set()
            for t in ts:
                more, numbers = self.getters.get(t) or self.getter(t)
                fields |= more
                params |= numbers
            memo[id(ts)] = fields, params
        return memo[id(ts)]

    def getter(self, t):
        """(fields as bits, numbers of parameters) whose object the method can return. Methods that call one another are solved together: an unfinished
        answer is never kept."""
        if t in self.getters:
            return self.getters[t]
        if self.solving is not None:                              # inside the solving of another one
            self.solving.add(t)
            return self.partial.get(t, NOTHING)
        self.solving, self.partial = {t}, {}
        grew = True
        while grew:                                               # the last round starts from the final answers and changes nothing
            grew, self.given_round = False, {}
            for u in list(self.solving):
                known = len(self.solving)
                got = self.returned_fields(u)
                if got != self.partial.get(u, NOTHING) or len(self.solving) != known:
                    self.partial[u], grew = got, True
        self.getters.update({u: self.partial.get(u, NOTHING) for u in self.solving})
        self.solving = None
        return self.getters[t]

    def returned_fields(self, t):
        F, out, seen, names = self.facts(t), 0, set(), set()
        for r in F.returned:                                      # the arm of ?: that is returned, whatever decides it
            out |= self.follow(t, r, seen, names)
        params = {F.params.index(p[2]) for p in names if p[1] == t and p[2] in F.params}
        for d in F.returns:
            for a in d.atoms:
                if a[0] == "f":
                    p = self.place(t, a[1], a[2])
                    if p and p[0] == "F":
                        out |= self.bit(p)
                elif len(d.atoms) == 1 and a[0] in "vc":
                    out |= self.follow(t, a, set(), set())
        return out, params

    def fills(self, t, k):
        """Does the method put something into the object passed as parameter k?"""
        ps = self.facts(t).params
        if not ps:
            return False
        if self.filling is None:
            self.filling = self.on_all(self.find_filling)
        return (t, ps[min(k, len(ps) - 1)]) in self.filling

    def find_filling(self):
        """(method, parameter) that put something into the object, themselves or through a method that they pass it to."""
        out, givers, passed = [], {}, defaultdict(list)         # givers: (list of targets, number) -> parameters passed into these; passed: parameter -> such pairs
        for mid in range(self.s.n):
            for name in self.facts(mid).params:
                p = (mid, name)
                if p in self.changed or self.kept(*p):
                    out.append(p)
                for m, i, j in self.passed.get(("L",) + p, ()):
                    ts = self.targets(m, i)
                    if (id(ts), j) not in givers:
                        givers[id(ts), j] = []
                        for u in ts:
                            ps = self.facts(u).params
                            if ps:
                                passed[u, ps[min(j, len(ps) - 1)]].append((id(ts), j))
                    givers[id(ts), j].append(p)
        found = set(out)
        while out:
            for pair in passed.pop(out.pop(), ()):
                for p in givers.pop(pair, ()):
                    if p not in found:
                        found.add(p)
                        out.append(p)
        return found

    def kept(self, t, name):
        """Fields that keep the object of a parameter and whose content is changed through the field."""
        out = []
        F = self.facts(t)
        for recv, field, roots in F.kept:
            if any(r == ("v", name) or r[0] == "c" and ("v", name) in F.calls[r[1]].roots and not self.targets(t, r[1]) for r in roots if r[0] != "c" or r[1] in F.calls):
                p = self.place(t, recv, field)
                if p and p[0] == "F" and any(c[3] for c in self.writers.get(p[1], ())):
                    out.append(p[1])
        return out

    def raises(self, t):
        """Can the method end with an exception of the project, its own or of a method it calls?"""
        if self.raising is None:
            self.raising = self.on_all(self.find_raising)
        return t in self.raising

    def can_fail(self, t):
        """Can anything inside end with an exception: a throw, an operator, a method without a source?"""
        if self.failing is None:
            self.failing = self.on_all(self.find_raising, True)
        return t in self.failing

    def find_raising(self, hidden=False):
        out, entered = [], defaultdict(list)       # entered: method -> methods that pass its exceptions on
        lists_of, callers_of, passed = defaultdict(list), {}, set()       # the same for calls, once for a list of targets
        tuples_of = defaultdict(list)              # group -> what runs it: a method, or a tuple of groups that many calls have
        if not hidden:
            for mid, groups in self.hidden.items():
                for g in groups:
                    tuples_of[g].append(mid)
            for mid, targets in self.s.targets_of.items():
                for i, ts in enumerate(targets):
                    if len(ts) > 4 and i not in self.facts(mid).calls:       # a call that the parser of the facts did not take
                        tuples_of[self.group(ts)].append(mid)
            for groups in self.same.values():
                callers_of[id(groups)] = []
                for g in groups:
                    tuples_of[g].append((id(groups),))
            for (mid, i), groups in self.lib.items():
                if i not in self.facts(mid).swallowed[0]:
                    callers_of[id(groups)].append(mid)
        for mid in range(self.s.n):
            F = self.facts(mid)
            calls, throws = F.swallowed
            if any(k not in throws for k in range(len(F.throws))) or hidden and (F.risky or any(i not in calls and not self.targets(mid, i) for i in F.calls)):
                out.append(mid)
            for t in self.implicit.get(mid, ()):
                entered[t].append(mid)
            for i in F.calls:
                ts = self.targets(mid, i) if i not in calls else ()
                if ts:
                    if id(ts) not in callers_of:
                        callers_of[id(ts)] = []
                        for t in ts:
                            lists_of[t].append(id(ts))
                    callers_of[id(ts)].append(mid)
        found, groups = set(out), set()
        while out:
            m = out.pop()
            through = list(entered[m])
            for x in lists_of[m]:
                if x not in passed:
                    passed.add(x)
                    through += callers_of[x]
            for g in () if hidden else self.member_of.get(m, ()):     # a library that runs the method passes its exception on:
                if g not in groups:                                   # Method.invoke, forEach
                    groups.add(g)
                    for x in tuples_of[g]:
                        if isinstance(x, int):
                            through.append(x)
                        elif x[0] not in passed:
                            passed.add(x[0])
                            through += callers_of[x[0]]
            for c in through:
                if c not in found:
                    found.add(c)
                    out.append(c)
        if not hidden:
            self.raising_groups = groups
        return found

    # ---------- the walk ----------
    def slice(self, starts, known=None, limit=40.0, budget=400000, barred=(), only=None, real=None):
        """starts: [(method, line, whole line or only its conditions, cost)]. known: {method: (caller, line, callee name)} from a stack.
        The walk never climbs to callers in barred; with only it stays inside these methods, with real it follows only these (caller, callee) pairs.
        Returns {method: cost}, cost 0 is the observed place itself."""
        self.cost, self.best, self.heap, self.known = {}, {}, [], known or {}
        self.before = {}                               # method -> line up to which preceding() has looked
        self.link, self.fields, self.barred, self.only, self.real = {}, {}, barred, only, real
        self.at, self.starts = None, starts
        self.cut = 0                                   # places left unwalked because they are farther than the limit
        self.site_memo = {}                            # method -> sites(); it does not depend on the cost, only on what this walk was given
        self.split = {}                                # group -> its calls: all, those of the project, the others
        self.some_raise = {}                           # list of targets -> can one of them end with an exception
        self.read = {}                                 # part of the graph -> the lowest cost at which it was read to the end
        for mid, line, whole, cost in starts:
            self.start(mid, line, whole, cost)
            if not line:                               # the line is unknown: it may be another method with this name
                m = self.s.m(mid)
                for other in self.s.type_methods[self.s.m_type[mid]].get(m[M_NAME], ()):
                    if other != mid and not self.s.m(other)[M_FLAGS] & F_CLINIT:
                        self.start(other, 0, whole, cost + 1)
        while self.heap and budget:
            cost, _, node = heapq.heappop(self.heap)
            if cost > self.best.get(node, 1e9):
                continue
            if cost > limit:                            # say so: what lies farther is not in the answer
                self.cut = 1 + len(self.heap)
                break
            budget -= 1
            self.at = node
            getattr(self, "go_" + node[0])(cost, *node[1:])
        self.exhausted = not budget
        return self.cost

    def silent(self):
        """The only trace of forgotten code: methods that could have changed a field on the path but do not, and methods that ran before the observed
        line and did not fail. After a log line also the calls that follow it: "deleting old files" comes before the deletion. {method: cost}"""
        out, front, near = {}, [], {}                      # near: the lowest cost with which a method waits
        for place in self.starts:
            mid, line, _, cost = place
            for i, c in self.facts(mid).calls.items():
                if not line or c.line <= line or getattr(place, "log", False):
                    front += [(cost + STEP["silent"], t) for t in self.targets(mid, i)]
        heapq.heapify(front)
        while front:
            c, m = heapq.heappop(front)
            if c < out.get(m, 1e9) and c < 25:
                out[m] = c
                for i in self.facts(m).calls:
                    ts = self.targets(m, i)
                    step = c + 1 + 0.5 * math.log2(len(ts)) if ts else 0
                    for t in ts:
                        if step < near.get(t, 25):
                            near[t] = step
                            heapq.heappush(front, (step, t))
        for (tid, _), c in self.fields.items():
            ms = [m for ids in self.s.type_methods[tid].values() for m in ids]
            step = c + STEP["silent"] + 0.25 * math.log2(1 + len(ms))
            for m in ms:
                if step < out.get(m, 1e9):
                    out[m] = step
        return {m: c for m, c in out.items() if c < self.cost.get(m, 1e9)}

    def was_read(self, part, cost):
        """The same part was already read to the end at this cost or cheaper. All its nodes have a cost that is not higher, a second time changes nothing."""
        return self.read.get(part, 1e9) <= cost

    def shared(self, mid, i, ts):
        """Name of a list of targets: many calls have the same list."""
        return id(ts) if self.real is None else (mid, i)

    def push(self, node, cost):
        if self.only is not None and node[0] not in "FHGKP" and node[1] not in self.only:
            return
        if cost < self.best.get(node, 1e9):
            self.best[node] = cost
            self.link[node] = self.at
            heapq.heappush(self.heap, (cost, len(self.best), node))

    def touch(self, mid, cost):
        if self.only is not None and mid not in self.only:
            return
        if cost < self.cost.get(mid, 1e9):
            self.cost[mid] = cost

    def start(self, mid, line, whole, cost):
        F = self.facts(mid)
        self.touch(mid, cost)
        spots = [s for s in F.spots if s.start <= line <= s.end]
        if spots:
            size = min(s.end - s.start for s in spots)
            spots = [s for s in spots if s.end - s.start == size]
        elif not line:
            spots, cost = F.spots, cost + 1
        for s in spots:
            if whole:
                self.atoms(mid, s.atoms, cost, True)
            self.conditions(mid, s.ctrl, cost, True)
        self.preceding(mid, line or ENDLESS, cost, True)
        self.push(("E", mid), cost)

    def atoms(self, mid, atoms, cost, up):
        if self.only is not None and mid not in self.only:
            return                                              # a removed method did not run: nothing is read from it
        for a in atoms:
            k = a[0]
            if k == "v":
                self.push(("L", mid, a[1], up), cost)
            elif k == "f":
                places = self.places(mid, a[1], a[2])
                for p in places:
                    self.push(("F", p[1]) if p[0] == "F" else ("L", p[1], p[2], True),
                              cost + (STEP["field"] + 0.5 * math.log2(len(places)) if p[0] == "F" else 0))
            elif k == "c":
                self.push(("C", mid, a[1], up), cost)
            elif k == "x":
                for i in a[1]:
                    part = "try", mid, i, up
                    if self.was_read(part, cost):
                        continue
                    self.failure(mid, i, cost, up)
                    call = self.facts(mid).calls.get(i)
                    if call:                                 # an exception can start anywhere below: in an operator, in a library
                        self.atoms(mid, call.recv.union(*call.args), cost + STEP["raise"], up)
                        self.conditions(mid, call.ctrl, cost + STEP["raise"], up)
                        ts, groups = self.targets(mid, i), self.lib.get((mid, i), ())
                        for name, ms in [(("inside", self.shared(mid, i, ts)), ts)] + ([] if self.was_read(("groups", id(groups)), cost) else [
                                (("in group", g), self.groups[g]) for g in groups]):
                            if not self.was_read(name, cost):
                                for t in ms:
                                    if self.can_fail(t):
                                        self.push(("Z", t), cost + STEP["raise"])
                                self.read[name] = cost
                        self.read["groups", id(groups)] = min(cost, self.read.get(("groups", id(groups)), 1e9))
                    self.read[part] = cost
            elif k == "s":
                self.record_fields(mid, a[1], cost)
                g = self.implied(mid, a)
                if g >= 0:
                    self.push(("G", g), cost + STEP["text"] + 0.5 * math.log2(len(self.groups[g])))
            elif k == "i":
                g = self.implied(mid, a)
                if g >= 0:
                    self.push(("G", g), cost + STEP["call"] + 0.5 * math.log2(len(self.groups[g])))
            elif k == "d":
                self.entered_from(self.invocations.get((mid, a[1]), ()), cost)
            elif k == "l":
                for t in self.targets(mid, a[1]):
                    self.push(("U", t, a[2]), cost + STEP["call"])

    def preceding(self, mid, line, cost, up):
        """A call that can throw decides whether what stands after it happens: the calls above the line, and all calls of a loop around it."""
        if self.only is not None and mid not in self.only:
            return                                              # a removed method did not run: nothing is read from it
        F = self.facts(mid)
        line = max([line] + [last + 1 for first, last in F.loops if first <= line <= last])
        seen = self.before.setdefault(mid, [])                  # (line, cost) looked at before
        done = max((l for l, c in seen if c <= cost), default=0)      # a cheaper visit has to look again: the order of the walk must not matter
        if line <= done:
            return
        seen[:] = [(l, c) for l, c in seen if l > line or c < cost] + [(line, cost)]
        for i, c in F.calls.items():
            if done <= c.line < line:
                self.failure(mid, i, cost + STEP["before"] - STEP["raise"], up)
                if c.name != "<init>":                       # a call on null does not happen
                    self.atoms(mid, c.recv, cost + STEP["before"], up)
        for d in F.risky:
            if done <= d.line < line:
                self.atoms(mid, d.atoms, cost + STEP["before"], up)
                self.conditions(mid, d.ctrl, cost + STEP["before"], up)

    def record_fields(self, mid, shape, cost):
        """toString, equals and hashCode that the compiler writes for a record read all its components."""
        part = "record", mid, shape
        if self.was_read(part, cost):
            return
        self.read[part] = cost
        name, args, at = self.typed(mid, shape)
        records = [t for n in [name] + [a[0] for a in args] if n and at >= 0 for t in [self.named(n, at, mid)] if t >= 0]
        records = [u for t in records for u in self.tree(t)]
        seen = set()
        while records:
            u = records.pop()
            if u in seen or self.s.type_facts(u)[1] != "record":
                continue
            seen.add(u)
            for x, written in self.s.type_facts(u)[5].items():
                self.push(("F", (u, x)), cost + STEP["text"] + STEP["field"])
                t = self.named(written, u) if written else -1
                records += self.tree(t) if t >= 0 else []

    def failure(self, mid, i, cost, up):
        """The call may have ended with an exception."""
        if self.only is not None and mid not in self.only:
            return                                              # a removed method did not run: nothing is read from it
        part = "raise", mid, i, up
        if self.was_read(part, cost):
            return
        ts = self.targets(mid, i)
        name = self.shared(mid, i, ts)
        inits = "initializers", name, self.s.m_type[mid]
        if not self.was_read(inits, cost):
            for t in ts:                                   # the first use of a class: its initialization may have thrown
                if self.s.m_type[t] != self.s.m_type[mid]:
                    self.raising_initializers(self.s.m_type[t], cost + STEP["before"])
            self.read[inits] = cost
        if name not in self.some_raise:
            self.some_raise[name] = any(self.raises(t) for t in ts)
        if self.some_raise[name] or self.run_raising(mid, i):
            self.push(("Y", mid, i, up), cost + STEP["raise"])
        call = self.facts(mid).calls.get(i)
        if call and (not ts or (mid, i) in self.open):     # code without a source can always throw: what it is given decides
            self.push(("C", mid, i, up), cost + STEP["raise"])
            self.conditions(mid, call.ctrl, cost + STEP["raise"], up)
        self.read[part] = cost

    def run_raising(self, mid, i):
        """Groups of methods that a library can run during the call and that can end with an exception."""
        if self.raising is None:
            self.raising = self.on_all(self.find_raising)
        groups = self.lib.get((mid, i), ())
        if id(groups) not in self.raising_memo:
            self.raising_memo[id(groups)] = [g for g in groups if g in self.raising_groups]
        return self.raising_memo[id(groups)]

    def go_Y(self, cost, mid, i, up):
        ts = self.targets(mid, i)
        part = "X", self.shared(mid, i, ts)
        if not self.was_read(part, cost):
            for t in ts:
                if self.raises(t):
                    self.push(("X", t), cost)
            self.read[part] = cost
        for g in self.run_raising(mid, i):
            part = "group", g
            if self.was_read(part, cost):
                continue
            for m in self.groups[g]:
                if self.raises(m):
                    self.push(("X", m), cost + self.steps[g])
            self.read[part] = cost
        c = self.facts(mid).calls[i]
        self.atoms(mid, c.recv.union(*c.args), cost, up)
        self.conditions(mid, c.ctrl, cost, up)

    def made_in(self, mid):
        """Project classes whose objects the method creates, anonymous ones included."""
        if mid in self.made_memo:
            return self.made_memo[mid]
        out = set(self.inside.get(mid, ()))
        for c in self.facts(mid).calls.values():
            if c.name == "<init>" and c.where[:1] in ("T", "N", "@"):
                out.add(self.type_of(mid, c.where))
        for i, c in self.facts(mid).calls.items():
            if c.name == "<ref>" and self.s.m(mid)[M_CALLS][i][0] == "<init>":          # Worker::new
                out.add(self.type_of(mid, c.where))
        self.made_memo[mid] = out = out - {-1}
        return out

    def go_U(self, cost, mid, k):
        """The object passed as parameter k is code: find who runs it."""
        F = self.facts(mid)
        self.touch(mid, cost)
        self.push(("E", mid), cost)
        if not F.params:
            return
        p = ("v", F.params[min(k, len(F.params) - 1)])
        for i, c in F.calls.items():
            if c.root == p:
                self.conditions(mid, c.ctrl, cost, True)
            for j, r in enumerate(c.roots):
                if r == p:
                    ts = self.targets(mid, i)
                    part = "U", self.shared(mid, i, ts), j
                    if not self.was_read(part, cost):
                        for t in ts:
                            self.push(("U", t, j), cost + STEP["call"])
                        self.read[part] = cost
        kept = {self.place(mid, w.recv, w.name) for w in F.writes if p in w.atoms}
        for i, c in F.calls.items():
            if p in c.roots and c.root and (not self.targets(mid, i) or (mid, i) in self.open):
                kept |= self.holders(mid, c.root)
        for f in kept:
            if f and f[0] == "F":
                self.push(("F", f[1]), cost + STEP["field"])
                part = "invoked", f[1]
                if self.was_read(part, cost):
                    continue
                for m, i in self.invoked.get(f[1], ()):
                    step = cost + STEP["field"] + 0.5 * math.log2(len(self.invoked[f[1]]))
                    self.touch(m, step)
                    self.conditions(m, self.facts(m).calls[i].ctrl, step, True)
                    self.push(("E", m), step)
                self.read[part] = cost

    def conditions(self, mid, ctrl, cost, up):
        if self.only is not None and mid not in self.only:
            return                                              # a removed method did not run: nothing is read from it
        for k in ctrl:
            self.push(("Q", mid, k, up), cost + STEP["ctrl"])

    def go_Q(self, cost, mid, k, up):
        self.atoms(mid, self.facts(mid).conds[k], cost, up)

    def go_C(self, cost, mid, i, up):
        c = self.facts(mid).calls.get(i)
        if c is None:
            return
        self.atoms(mid, c.recv.union(*c.args), cost, up)
        self.inherited_content(mid, i, c, cost)
        if c.name not in QUIET and (not self.targets(mid, i) or (mid, i) in self.open):
            for x in c.shapes + (c.where,):
                self.record_fields(mid, x, cost)
        ts = self.targets(mid, i)
        part = "R", self.shared(mid, i, ts)
        if not self.was_read(part, cost):
            for t in ts:
                self.push(("R", t), cost + STEP["call"] + 0.5 * math.log2(len(ts)))
            self.read[part] = cost
        if (mid, i) in self.enters:
            self.push(("H", self.enters[mid, i]), cost + STEP["library"] + 1)
        groups = self.lib.get((mid, i), ())
        part = "G", id(groups)
        if self.real is None:
            if not self.was_read(part, cost):
                for g in groups:
                    self.push(("G", g), cost + self.steps[g])
                self.read[part] = cost
        else:
            for g in groups:
                for m in self.groups[g]:
                    if (mid, m) in self.real:
                        self.push(("R", m), cost + self.steps[g])
                        self.push(("X", m), cost + self.steps[g] + STEP["raise"])

    def inherited_content(self, mid, i, c, cost):
        """A new object, and a library method called on this, give what was put into the object by inherited library methods."""
        if c.name == "<init>":
            tid = self.type_of(mid, c.where) if c.where not in ("", "^") else -1
        else:
            tid = self.s.m_type[mid] if self.on_this(mid, i, c) else -1
        for u in self.line(tid) if tid >= 0 else ():
            if (u, THIS) in self.writers or ("F", (u, THIS)) in self.passed:
                self.push(("F", (u, THIS)), cost + STEP["field"])

    def go_G(self, cost, g):
        for m in self.groups[g]:
            self.push(("R", m), cost)
            self.push(("X", m), cost + STEP["raise"])

    def go_H(self, cost, home):
        """The library runs one of the project objects it knows."""
        step = cost + 0.5 * math.log2(1 + len(self.inner[home]))
        for m in self.inner[home]:
            self.push(("R", m), step)

    def go_R(self, cost, mid):
        F = self.facts(mid)
        if self.outside(self.s.m_type[mid]):
            for d in F.returns:
                for a in d.atoms:
                    t = self.type_of(mid, "#%d" % a[1] if a[0] == "c" else "?" + a[2] if a[0] == "f" and a[1] == "" else "=" + a[1] if a[0] == "v" else "!")
                    if t < 0 or self.was_read(("entries", t), cost):
                        continue
                    for m in self.entries(t):
                        self.push(("R", m), cost + STEP["library"])
                        self.push(("X", m), cost + STEP["library"] + STEP["raise"])
                    self.read["entries", t] = cost
        for d in F.returns:
            self.preceding(mid, d.line, cost, False)
            if d.atoms != OWN or d.ctrl:
                self.touch(mid, cost)
            self.atoms(mid, d.atoms, cost, False)
            self.conditions(mid, d.ctrl, cost, False)

    def go_X(self, cost, mid):
        F = self.facts(mid)
        self.touch(mid, cost)
        for d in F.throws:
            self.atoms(mid, d.atoms, cost, False)
            self.conditions(mid, d.ctrl, cost, False)
        for i in F.calls:
            self.failure(mid, i, cost, False)
        for t in self.implicit.get(mid, ()):       # field initializers and the constructor of the superclass run inside
            if self.raises(t):
                self.push(("X", t), cost)

    def go_Z(self, cost, mid):
        """Inside a try: a library or an operator anywhere below can throw what the catch takes (JLS 11.1.1)."""
        self.go_X(cost, mid)
        F = self.facts(mid)
        for d in F.risky:                                   # the operands of what can throw: the index of a store, the object of a field
            self.atoms(mid, d.atoms, cost, False)
            self.conditions(mid, d.ctrl, cost, False)
        for i in F.calls:
            if i not in F.swallowed[0]:
                ts = self.targets(mid, i)
                part = "Z", self.shared(mid, i, ts)
                if self.was_read(part, cost):
                    continue
                for t in ts:
                    if self.can_fail(t):
                        self.push(("Z", t), cost + STEP["call"])
                self.read[part] = cost

    def go_L(self, cost, mid, name, up):
        F = self.facts(mid)
        for d in F.defs.get(name, ()):
            self.preceding(mid, d.line, cost, up)
            self.touch(mid, cost)
            self.atoms(mid, d.atoms, cost, up)
            self.conditions(mid, d.ctrl, cost, up)
        self.changes(("L", mid, name), self.changed.get((mid, name), ()), cost, up)
        if (mid, name) in self.lambda_params:
            f, k = self.lambda_params[mid, name]
            self.given(self.invocations.get((mid, f), ()), k, cost)
            for m, atoms in self.walked.get((mid, f), ()):
                self.touch(m, cost + STEP["library"])
                self.atoms(m, atoms, cost + STEP["library"], True)
        if up and name in F.params:
            k = F.params.index(name)
            sites, groups = self.sites(mid)
            self.given(sites, k, cost, k == len(F.params) - 1 and self.s.m(mid)[M_PARAMS][k].endswith("[]"))
            for g in groups:
                self.push(("P", g, k), cost)

    def given(self, sites, k, cost, rest=False):
        """Arguments number k of these calls; with rest also all that follow it."""
        for c, i in sites:
            step = cost + STEP["caller"] + 0.5 * math.log2(len(sites))
            part = "given", c, i, k, rest
            if self.was_read(part, step):
                continue
            args = self.facts(c).calls[i].args if i in self.facts(c).calls else ()
            if args:
                self.touch(c, step)
                self.atoms(c, frozenset().union(*args[k:]) if rest and k < len(args) else args[min(k, len(args) - 1)], step, True)
            self.read[part] = step

    def go_P(self, cost, g, k):
        if g not in self.split:
            sites = [x for x in self.group_callers[g] if x[0] not in self.barred]
            own = [(c, i) for c, i in sites if self.targets(c, i) and (c, i) not in self.open]     # calls of the project: by position
            self.split[g] = sites, own, set(sites) - set(own)
        sites, own, others = self.split[g]
        self.given(own, k, cost)
        for c, i in others:
            step = cost + STEP["caller"] + 0.5 * math.log2(len(sites))
            part = "through", c, i
            if self.was_read(part, step):
                continue
            call = self.facts(c).calls.get(i)
            if call:
                self.touch(c, step)
                self.atoms(c, call.recv.union(*call.args), step, True)
            self.read[part] = step

    def go_K(self, cost, g):
        self.entered_from([x for x in self.group_callers[g] if x[0] not in self.barred], cost)

    def go_F(self, cost, field):
        self.fields[field] = cost
        self.changes(("F", field), self.writers.get(field, ()), cost, True)

    def changes(self, place, direct, cost, up):
        extra = 0.25 * math.log2(1 + len(direct))
        up = up if place[0] == "L" else True
        for change in direct:
            m, atoms, ctrl, _, line, *weak = change
            step = cost + extra + (STEP["library"] if weak else 0)         # a change that only may happen is farther
            part = "change", id(change), up                                # one change can belong to thousands of fields
            if not self.was_read(part, step):
                self.touch(m, step)
                self.atoms(m, atoms, step, up)
                self.conditions(m, ctrl, step, up)
                self.preceding(m, line, step, up)
                self.read[part] = step
            if place[0] == "F" and not self.constant_of_own_class(m, place[1][0], atoms, ctrl):
                self.push(("E", m), step + STEP["run"])
        for m, i, k in self.passed.get(place, ()):
            part = "fills", m, i, k, up
            if self.was_read(part, cost) and self.was_read(("touch", m, i, k), cost + extra):
                continue
            for t in self.targets(m, i):
                if self.fills(t, k):
                    self.push(("M", t, k), cost + STEP["out"])
                    c = self.facts(m).calls[i]
                    self.touch(m, cost + extra)
                    given = c.recv.union(*c.args) if len(self.targets(m, i)) > 1 else frozenset().union(*c.args)
                    self.atoms(m, given, cost + STEP["out"], up)
                    self.conditions(m, c.ctrl, cost + STEP["out"], up)
            self.read[part] = min(cost, self.read.get(part, 1e9))
            self.read["touch", m, i, k] = min(cost + extra, self.read.get(("touch", m, i, k), 1e9))

    def constant_of_own_class(self, mid, owner, atoms, ctrl):
        """A static initializer writes a literal into a field of its own class: whenever the class is loaded, the value is the same."""
        static = self.s.m(mid)[M_FLAGS] & (F_CLINIT | F_STATIC) == F_CLINIT | F_STATIC
        return static and self.s.m_type[mid] == owner and not atoms and not ctrl

    def go_M(self, cost, mid, k):
        ps = self.facts(mid).params
        self.touch(mid, cost)
        if ps:
            p = ps[min(k, len(ps) - 1)]
            self.changes(("L", mid, p), self.changed.get((mid, p), ()), cost, False)
            for f in self.kept(mid, p):
                part = "inside", f
                if not self.was_read(part, cost):
                    self.changes(("F", f), [w for w in self.writers[f] if w[3]], cost + STEP["field"], True)
                    self.read[part] = cost

    def raising_initializers(self, tid, cost):
        """A class whose initialization throws is never usable: what decides the throw decides every use."""
        part = "class", tid
        if self.was_read(part, cost):
            return
        for u in self.line(tid):
            for m in self.initializers(u):
                if self.raises(m):
                    self.push(("X", m), cost)
        self.read[part] = cost

    def go_E(self, cost, mid):
        if not self.s.m(mid)[M_FLAGS] & F_CLINIT:
            self.raising_initializers(self.s.m_type[mid], cost + STEP["before"])
        sites, groups = self.sites(mid)
        if not sites and not groups and mid in self.entered:
            sites = [x for x in self.outer_calls[self.entered[mid]] if x[0] not in self.barred]
        self.entered_from(sites, cost)
        for g in groups:
            self.push(("K", g), cost)
        if self.real is None:
            self.loaded_by(mid, cost)

    def loaded_by(self, mid, cost):
        places = [x for x in self.loaders.get(mid, ()) if x[0] not in self.barred]
        for c, ctrl in places:
            step = cost + STEP["run"] + 0.5 * math.log2(len(places))
            self.touch(c, step)
            self.conditions(c, ctrl, step, True)
            self.push(("E", c), step)

    def entered_from(self, sites, cost):
        for c, i in sites:
            step = cost + STEP["run"] + 0.5 * math.log2(len(sites))
            part = "site", c, i
            if self.was_read(part, step):
                continue
            self.touch(c, step)
            call = self.facts(c).calls.get(i)
            if call:
                self.conditions(c, call.ctrl, step, True)
                self.preceding(c, call.line, step, True)
                if len(self.targets(c, i)) > 1:                        # the class of the receiver chooses the body
                    self.atoms(c, call.recv, step, True)
            elif i < 0 and c in self.hidden_at:
                ctrl, line = self.hidden_at[c]
                self.conditions(c, ctrl, step, True)
                self.preceding(c, line, step, True)
            self.push(("E", c), step)
            self.read[part] = step

    def sites(self, mid):
        if mid not in self.site_memo:
            self.site_memo[mid] = self.find_sites(mid)
        return self.site_memo[mid]

    def find_sites(self, mid):
        """Calls that can enter the method, and groups of methods it is called as a part of; only the call in the stack when the stack names it."""
        if mid in self.known:
            all_sites = self.callers.get(mid, []) + [x for g in self.member_of.get(mid, ()) for x in self.group_callers[g]]
            caller, line, name = self.known[mid]
            mine = [(c, i) for c, i in all_sites if c == caller]
            if not mine:
                mine = [(caller, i) for i, c in self.facts(caller).calls.items() if c.name == name]
            if mine:
                near = min(abs(self.facts(c).calls[i].line - line) if i in self.facts(c).calls else 999 for c, i in mine)
                return [(c, i) for c, i in mine if i in self.facts(c).calls and abs(self.facts(c).calls[i].line - line) == near] or mine, ()
        direct = [x for x in self.callers.get(mid, ()) if x[0] not in self.barred]
        if self.real is None:
            return direct, self.member_of.get(mid, ())
        return [x for x in direct + [x for g in self.member_of.get(mid, ()) for x in self.group_callers[g]] if (x[0], mid) in self.real], ()

    def why(self, node):
        """The chain of nodes from the start to this node."""
        out = []
        while node is not None and len(out) < 60:
            out.append(node)
            node = self.link.get(node)
        return out[::-1]


class LogLine(tuple):
    log = True


def starts_of(frames, emitters):
    """Observed places as starts of the walk, and the known callers from the stacks. frames, emitters: as in features.Case."""
    starts, known, last = [], {}, {}
    for b, i, k, mid, at, callee in frames:
        starts.append((mid, at, k == 0, min(0.2 * k, 3)))
        if b in last and last[b][0] == k - 1:
            known.setdefault(last[b][1], (mid, at, callee))
        last[b] = (k, mid)
    for mid, (score, level, j, line) in sorted(emitters.items(), key=lambda x: (-x[1][1], -x[1][0]))[:20]:
        starts.append(LogLine((mid, line, True, 0.5 if frames else 0.0)))
    return starts, known
