"""Backward data and control dependence over a whole project: which methods could have influenced a line, and how far they are.

Nodes: ('L', method, variable, up)  value of a local variable or parameter      ('F', field)   content of a field, one per declaration
       ('R', method)  returned value     ('C', method, call, up)  result of a call     ('M', method, k)  what the method puts into parameter k
       ('X', method)  exceptions that leave the method                              ('E', method)  why the method runs at all
`up` is False inside a method entered through its result: its parameters then lead back only to the call it was entered from.
"""

import heapq
import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scale"))

import flowfacts
from javafacts import F_CLINIT, M_CALLS, M_FLAGS, M_NAME, M_PARAMS, M_RET
from snapshot import MAX_VIRTUAL

MUTATORS = ("add", "put", "set", "remove", "append", "push", "offer", "poll", "pop", "clear", "insert", "write", "incr", "decr", "compareAnd",
            "getAnd", "accumulate", "update", "delete", "compute", "merge", "complete", "replace", "retain", "mark", "reset", "increment", "submit",
            "register", "accept", "enqueue")
COMMON = {"String", "StringBuilder", "StringBuffer", "Integer", "Long", "Double", "Float", "Short", "Byte", "Boolean", "Character", "Object", "Class", "List",
          "ArrayList", "LinkedList", "Map", "HashMap", "TreeMap", "LinkedHashMap", "ConcurrentHashMap", "ConcurrentMap", "Set", "HashSet", "TreeSet", "LinkedHashSet",
          "Collection", "Collections", "Arrays", "Math", "System", "Thread", "Pattern", "Matcher", "BigDecimal", "BigInteger", "Calendar", "Date", "File",
          "int", "long", "double", "float", "short", "byte", "boolean", "char", "Assert", "Exception", "Throwable", "IOException", "RuntimeException",
          "AtomicInteger", "AtomicLong", "AtomicBoolean", "AtomicReference", "Optional", "Objects", "Method", "Field", "Constructor", "Entry", "Map.Entry"}
JDK = {"List": "Collection Iterable", "Set": "Collection Iterable", "SortedSet": "Set Collection Iterable", "NavigableSet": "SortedSet Set Collection Iterable",
       "Queue": "Collection Iterable", "Deque": "Queue Collection Iterable", "BlockingQueue": "Queue Collection Iterable", "Collection": "Iterable",
       "AbstractCollection": "Collection Iterable", "AbstractList": "List Collection Iterable", "ArrayList": "AbstractList List Collection Iterable",
       "LinkedList": "List Deque Queue Collection Iterable", "Vector": "List Collection Iterable", "Stack": "Vector List Collection Iterable",
       "AbstractSet": "Set Collection Iterable", "HashSet": "Set Collection Iterable", "LinkedHashSet": "HashSet Set Collection Iterable",
       "TreeSet": "NavigableSet SortedSet Set Collection Iterable", "AbstractQueue": "Queue Collection Iterable", "PriorityQueue": "Queue Collection Iterable",
       "LinkedBlockingQueue": "BlockingQueue Queue Collection Iterable", "ArrayBlockingQueue": "BlockingQueue Queue Collection Iterable",
       "AbstractMap": "Map", "HashMap": "Map", "LinkedHashMap": "HashMap Map", "TreeMap": "NavigableMap SortedMap Map", "SortedMap": "Map",
       "NavigableMap": "SortedMap Map", "ConcurrentMap": "Map", "ConcurrentHashMap": "ConcurrentMap Map", "ConcurrentSkipListMap": "NavigableMap SortedMap Map",
       "Properties": "Hashtable Map", "Hashtable": "Map", "WeakHashMap": "Map", "IdentityHashMap": "Map", "ListIterator": "Iterator",
       "InputStream": "Closeable AutoCloseable", "FilterInputStream": "InputStream Closeable AutoCloseable", "BufferedInputStream": "FilterInputStream InputStream Closeable",
       "DataInputStream": "FilterInputStream InputStream DataInput Closeable", "ByteArrayInputStream": "InputStream Closeable", "FileInputStream": "InputStream Closeable",
       "ObjectInputStream": "InputStream ObjectInput DataInput Closeable", "OutputStream": "Closeable AutoCloseable Flushable",
       "FilterOutputStream": "OutputStream Closeable Flushable", "BufferedOutputStream": "FilterOutputStream OutputStream Closeable Flushable",
       "DataOutputStream": "FilterOutputStream OutputStream DataOutput Closeable Flushable", "ByteArrayOutputStream": "OutputStream Closeable Flushable",
       "PrintStream": "FilterOutputStream OutputStream Appendable Closeable", "ObjectOutputStream": "OutputStream ObjectOutput DataOutput Closeable",
       "Reader": "Closeable AutoCloseable Readable", "BufferedReader": "Reader Closeable", "FilterReader": "Reader Closeable", "InputStreamReader": "Reader Closeable",
       "Writer": "Closeable AutoCloseable Appendable Flushable", "FilterWriter": "Writer Closeable", "PrintWriter": "Writer Closeable Appendable",
       "StringWriter": "Writer Closeable Appendable", "BufferedWriter": "Writer Closeable", "Closeable": "AutoCloseable", "Thread": "Runnable", "TimerTask": "Runnable",
       "FutureTask": "Runnable Future", "ThreadPoolExecutor": "ExecutorService Executor", "ExecutorService": "Executor",
       "ScheduledExecutorService": "ExecutorService Executor", "AbstractExecutorService": "ExecutorService Executor", "Number": "", "ClassLoader": "",
       "URLClassLoader": "ClassLoader", "Exception": "Throwable", "RuntimeException": "Exception Throwable", "IOException": "Exception Throwable", "Error": "Throwable"}
KEEP = {"iterator", "stream", "entrySet", "filter", "sorted", "entry", "subList", "listIterator", "descendingMap", "tailMap", "headMap", "parallelStream",
        "firstEntry", "lastEntry", "floorEntry", "distinct", "limit", "skip", "peek", "descendingIterator"}
KEYED = {"get", "containsKey", "contains", "remove", "put", "indexOf", "equals", "add", "computeIfAbsent", "computeIfPresent", "compute", "merge", "putIfAbsent",
         "getOrDefault", "hash", "assertEquals", "removeAll", "retainAll"}
PART = ("get", "compute", "peek", "first", "last", "values", "key", "next", "element", "put", "poll", "as")
FILL = {"arraycopy", "read", "readFully", "addAll", "sort", "fill", "shuffle", "reverse", "copy", "drainTo", "getChars", "readFields", "mergeFrom",
        "putAll", "copyInto", "decode", "populate"}
OBJECT = (("equals", 1), ("hashCode", 0), ("compareTo", 1))
OWN = frozenset([("t",)])
STEP = {"call": 1.0, "caller": 1.0, "field": 1.0, "ctrl": 0.5, "raise": 1.5, "run": 1.0, "before": 2.0, "text": 1.0, "out": 1.0, "silent": 2.5, "library": 2.0}


class FlowGraph:
    def __init__(self, snap, parsed):
        """parsed: per file of the snapshot the result of flowfacts.parse."""
        self.s, self.parsed = snap, parsed
        self.encl = {}
        first = 0
        for fi, (facts, enclosing, *_) in enumerate(parsed):
            for ti, slot in enclosing.items():
                self.encl[snap.first_type[fi] + ti] = first + slot
            first += len(facts)
        self.callers = defaultdict(list)
        self.writers, self.changed, self.passed = defaultdict(list), defaultdict(list), defaultdict(list)
        self.getters, self.change_memo, self.raise_memo = {}, {}, {}
        self.out_memo, self.version_memo = {}, {}
        self.statics = [{n.rsplit(".", 1)[-1]: n.rsplit(".", 1)[0] for n, static, wild in f[1][1] if static and not wild} for f in snap.files]
        self.static_all = [[n for n, static, wild in f[1][1] if static and wild] for f in snap.files]
        self.foreign = defaultdict(list)       # (simple name of a library type, method name, arity) -> project methods that implement it
        self.invoked = defaultdict(list)       # field -> (method, call) where the object in the field is called
        for tid, ms in enumerate(snap.type_methods):
            for up in snap.type_facts(tid)[2]:
                if snap.resolve_type(up, tid) < 0:
                    for name, ids in ms.items():
                        for m in ids if name[0] != "<" else ():
                            for lib in [up.split(".")[-1]] + JDK.get(up.split(".")[-1], "").split():
                                self.foreign[lib, name, len(snap.m(m)[M_PARAMS])].append(m)
        self.reflected = set()                 # classes that the code names by a literal: reflection can create them
        for fi, p in enumerate(parsed):
            for x in p[6]:
                t = snap.type_id.get(x, -1) if "." in x else -1
                if t < 0 and len(snap.files[fi][1][2]):
                    t = snap.resolve_type(x, snap.first_type[fi])
                if t >= 0:
                    self.reflected.add(t)
        self.created = [m for t in self.reflected for m in snap._own(t, "<init>", 0) if not snap.m(m)[M_FLAGS] & F_CLINIT]
        self.open = set()                      # calls whose receiver has a library type: the library method can run as well
        self.common = [m for name in ("equals", "hashCode", "compareTo") for m in snap.by_name.get(name, ()) if len(snap.m(m)[M_PARAMS]) == (name != "hashCode")]
        for mid in range(snap.n):
            self.resolve(mid)
        self.made_with = defaultdict(set)      # variable or field -> project types handed to the library constructor of its object
        for mid in range(snap.n):
            F = self.facts(mid)
            for place, atoms in [(self.place(mid, w.recv, w.name), w.atoms) for w in F.writes] + [(("L", mid, v), d.atoms) for v, ds in F.defs.items() for d in ds]:
                if place and len(atoms) == 1:
                    (a,) = atoms
                    c = F.calls.get(a[1]) if a[0] == "c" else None
                    if c and c.name == "<init>" and not self.targets(mid, a[1]):
                        self.made_with[place] |= {t for t in (self.type_of(mid, x) for x in c.shapes if x[:1] in "T?.#=") if t >= 0 and self.outside(t)}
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
                        self.implicit[c] += snap._own(up, "<init>", 0)
        self.lib, self.entry_memo, self.hidden = {}, {}, {}
        self.inside = defaultdict(set)         # method -> classes declared inside it
        for t, m in self.encl.items():
            self.inside[m].add(t)
        for mid in range(snap.n):
            self.through_library(mid)
        for c, ts in self.implicit.items():
            for t in ts:
                self.callers[t].append((c, -1))
        for mid, targets in snap.targets_of.items():
            for i, ts in enumerate(targets):
                for t in ts:
                    self.callers[t].append((mid, i))
        for mid in range(snap.n):
            self.index(mid)

    def facts(self, mid):
        return self.parsed[self.s.m_file[mid]][0][self.s.m_local[mid]]

    real = None

    def targets(self, mid, i):
        ts = self.s.targets_of.get(mid)
        ts = ts[i] if ts and i < len(ts) else ()
        return ts if self.real is None else [t for t in ts if (mid, t) in self.real]

    def resolve(self, mid):
        """Targets of the calls that the first pass left open: static imports, elements of containers, fields of other objects."""
        ts = self.s.targets_of.get(mid)
        if not ts:
            return
        tid = self.s.m_type[mid]
        F = self.facts(mid)
        for i, c in F.calls.items():
            if i < len(ts) and len(ts[i]) >= MAX_VIRTUAL:
                ts[i] = self.all_versions(ts[i])
            if i < len(ts) and len(ts[i]) > 1:
                ts[i] = self.overload(mid, c, ts[i])
            if i >= len(ts) or ts[i] or c.name[0] == "<":
                continue
            if c.where == "":
                fi = self.s.m_file[mid]
                for cls in [self.statics[fi][c.name]] if c.name in self.statics[fi] else self.static_all[fi]:
                    t = self.s.type_id.get(cls, -1)
                    if t >= 0:
                        ts[i] = self.s.targets(t, c.name, len(c.args))
            else:
                name, _, at = self.typed(mid, c.where)
                t = self.named(name, at, mid) if name and at >= 0 else -1
                if t >= 0:
                    ts[i] = self.s.targets(t, c.name, len(c.args)) or self.below(t, c.name, len(c.args))
                elif name:
                    self.open.add((mid, i))
                    ts[i] = self.foreign.get((name.split(".")[-1], c.name, len(c.args)), [])[:MAX_VIRTUAL] or self.heirs(name, c.name, len(c.args))
                elif c.where[:1] != "T":
                    ts[i] = self.heirs("", c.name, len(c.args))

    def through_library(self, mid):
        """Project methods that a library method or the language itself can run on the objects it is given."""
        F = self.facts(mid)
        hidden = set()
        for atoms in [s.atoms for s in F.spots] + F.conds:
            for a in atoms:
                if a[0] == "s" or a[0] == "i":
                    t = self.type_of(mid, a[1])
                    if t >= 0:
                        hidden.update(self.s.targets(t, "toString", 0) if a[0] == "s" else self.iteration(t))
                    elif a[0] == "i":
                        for m in self.foreign.get((self.typed(mid, a[1])[0].split(".")[-1], "iterator", 0), ()):
                            hidden.update(self.iteration(self.s.m_type[m]))
        for m in hidden:
            self.callers[m].append((mid, -1))
        self.hidden[mid] = hidden
        for i, c in self.facts(mid).calls.items():
            if self.targets(mid, i) and (mid, i) not in self.open:
                continue
            found = list(self.created) if c.name == "newInstance" else []
            if c.root:
                p = self.place(mid, c.root[1], c.root[2]) if c.root[0] == "f" else ("L", mid, c.root[1]) if c.root[0] == "v" else None
                for t in self.made_with.get(p, ()):
                    found += self.entries(t)
            for x in c.shapes + ((c.where,) if c.where else ()):
                t = self.type_of(mid, x) if x not in ("!", "0", "", "T:String", "T:int", "T:boolean") else -1
                if t < 0:
                    if c.name in KEYED or c.name in ("<init>", "addAll", "containsAll", "putAll", "sort", "hashCode", "toString"):
                        name, args, at = self.typed(mid, x)
                        if c.name in KEYED and x is not c.where and at >= 0 and (name == "Object" or self.bound(name, at, mid)):
                            found += self.common
                        for a in args[:1]:
                            u = self.named(a[0], at, mid) if a[0] and at >= 0 else -1
                            if u >= 0:
                                found += [m for name, n in (OBJECT if c.name != "toString" else (("toString", 0),)) for m in self.s.targets(u, name, n)]
                    continue
                if c.name in KEYED or c.name == "sort":
                    found += [m for name, n in OBJECT for m in self.s.targets(t, name, n)]
                found += self.entries(t)
            if found:
                self.lib[mid, i] = tuple(dict.fromkeys(found))
                for m in self.lib[mid, i]:
                    self.callers[m].append((mid, i))

    def iteration(self, t):
        """Methods that a for-each loop over the type runs."""
        out = list(self.s.targets(t, "iterator", 0))
        for m in list(out):
            for x in self.made_in(m):
                out += [u for name in ("hasNext", "next") for u in self.s.targets(x, name, 0)]
        return out

    def entries(self, tid):
        """Methods of a class that override something declared outside the project."""
        if tid not in self.entry_memo:
            out, seen, queue = [], {tid}, [tid]
            while queue and self.outside(tid):
                t = queue.pop(0)
                if len(self.s._supers(t)) < len(self.s.type_facts(t)[2]):
                    ms = [m for name, ids in self.s.type_methods[t].items() if name[0] != "<" for m in ids]
                    marked = [m for m in ms if self.s.m_local[m] in self.parsed[self.s.m_file[m]][5]]
                    out += marked or ms
                for u in self.s._supers(t) + self.s.subs.get(t, []):
                    if u not in seen and len(seen) < 60:
                        seen.add(u)
                        queue.append(u)
            self.entry_memo[tid] = out[:120]
        return self.entry_memo[tid]

    def overload(self, mid, call, ts):
        """Of several methods with one name and arity keep those whose parameter types are exactly the argument types, if there are such."""
        if len({tuple(self.s.m(t)[M_PARAMS]) for t in ts}) < 2 or not call.shapes:
            return ts
        given = []
        for x in call.shapes:
            name = self.typed(mid, x)[0] if x not in ("!", "0", "") else self.s.type_facts(self.s.m_type[mid])[0].split("$")[-1] if x == "" else ""
            given.append(name.split(".")[-1])
        if not all(given):
            return ts
        same = [t for t in ts if [p.split(".")[-1] for p in self.s.m(t)[M_PARAMS]] == given]
        return same or ts

    def all_versions(self, ts):
        """The snapshot keeps the first 25 implementations of a method; here all of them are needed."""
        top = ts[0]
        if top not in self.version_memo:
            m = self.s.m(top)
            self.version_memo[top] = [top] + self.below(self.s.m_type[top], m[M_NAME], len(m[M_PARAMS]), 1000)
        return list(dict.fromkeys(ts + self.version_memo[top]))

    def below(self, tid, name, n, most=MAX_VIRTUAL):
        """The method is inherited from a library class; the implementations are in the project subclasses."""
        out, seen, queue = [], {tid}, [tid]
        while queue and len(out) < most and len(seen) < 4000:
            for s in self.s.subs.get(queue.pop(0), ()):
                if s not in seen:
                    seen.add(s)
                    queue.append(s)
                    out += self.s._own(s, name, n)
        return out[:most]

    def heirs(self, owner, name, n):
        """Receiver of a library or unknown type: the few project methods with this name and arity whose class extends a library class."""
        if owner.rstrip("[]") in COMMON:
            return []
        same = [m for m in self.s.by_name.get(name, ()) if len(self.s.m(m)[M_PARAMS]) == n]
        if len(same) > 60:
            return []
        same = [m for m in same if self.outside(self.s.m_type[m]) or not owner]
        return same if len(same) <= (12 if owner else 6) else []

    def outside(self, tid):
        """Does the class have a supertype that is not in the project?"""
        if tid not in self.out_memo:
            self.out_memo[tid] = False
            ups = self.s._supers(tid)
            self.out_memo[tid] = len(ups) < len(self.s.type_facts(tid)[2]) or any(self.outside(u) for u in ups)
        return self.out_memo[tid]

    # ---------- names ----------
    def own_field(self, tid, name):
        seen, queue = {tid}, [tid]
        while queue:
            t = queue.pop(0)
            if name in self.s.type_facts(t)[5]:
                return t
            for s in self.s._supers(t):
                if s not in seen:
                    seen.add(s)
                    queue.append(s)
        return -1

    def place(self, mid, recv, name):
        """('F', (type, name)) or ('L', method, name) for a name that is not a local of the method."""
        tid = self.s.m_type[mid]
        if recv != "":
            t = self.type_of(mid, recv)
            t = self.own_field(t, name) if t >= 0 else -1
            return ("F", (t, name)) if t >= 0 else None
        while tid >= 0:
            t = self.own_field(tid, name)
            if t >= 0:
                return ("F", (t, name))
            m = self.encl.get(tid)
            if m is not None and name in self.facts(m).types:
                return ("L", m, name)
            tid = self.s.outer(tid)
        return None

    def type_of(self, mid, recv):
        """Project type of the object described by recv, -1 when it is not a project type."""
        name, _, tid = self.typed(mid, recv)
        return self.named(name, tid, mid) if name and tid >= 0 else -1

    def named(self, name, tid, mid=-1):
        """Project type of a written name; a type variable stands for its bound."""
        t = self.s.resolve_type(name, tid)
        if t < 0 and "." in name:
            t = self.s.constant(name, tid)
        if t < 0 and "." not in name:
            for up in self.bound(name, tid, mid) or ():
                t = self.s.resolve_type(up, tid)
                if t < 0 and up != name:
                    t = next((x for x in (self.s.resolve_type(u, tid) for u in self.bound(up, tid, mid) or ()) if x >= 0), -1)
                if t >= 0:
                    break
        return t

    def bound(self, name, tid, mid):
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

    def typed(self, mid, recv, depth=0):
        """(type name as written, its type arguments, class where the name is written)."""
        s, tid = self.s, self.s.m_type[mid]
        none = ("", (), -1)
        if depth > 6 or recv == "!":
            return none
        if recv == "":
            return s.type_facts(tid)[0].split("$")[-1], (), tid
        c, rest = recv[0], recv[1:]
        if c == "T":
            for x, a in self.facts(mid).args.items():
                if self.facts(mid).types.get(x) == rest[1:]:
                    return rest[1:], a, tid
            return rest[1:], (), tid
        if c == "^":
            up = s._supers(tid)
            return (s.type_facts(up[0])[0].split("$")[-1], (), up[0]) if up else none
        if c == "?" or c == ".":
            if c == ".":
                rest, inner = rest.split("|", 1)
                p = self.place(mid, inner, rest)
            else:
                p = self.place(mid, "", rest)
            if p and p[0] == "F":
                t, x = p[1]
                fi, ti = s.types[t]
                return s.type_facts(t)[5][x], self.parsed[fi][2].get((ti, x), ()), t
            if p:
                F = self.facts(p[1])
                return F.types.get(p[2], ""), F.args.get(p[2], ()), s.m_type[p[1]]
            if c == "?" and rest[:1].isupper():
                return rest, (), tid
            return none
        if c == "=":
            for d in self.facts(mid).defs.get(rest, ()):
                if len(d.atoms) == 1:
                    (a,) = d.atoms
                    if a[0] == "c":
                        got = self.typed(mid, "#%d" % a[1], depth + 1)
                    elif a[0] == "v" and a[1] != rest:
                        F = self.facts(mid)
                        got = (F.types.get(a[1], ""), F.args.get(a[1], ()), tid) if F.types.get(a[1]) else self.typed(mid, "=" + a[1], depth + 1)
                    elif a[0] == "f":
                        got = self.typed(mid, "?" + a[2] if a[1] == "" else "." + a[2] + "|" + a[1], depth + 1)
                    else:
                        continue
                    if got[1] and s.resolve_type(got[0], got[2]) < 0:
                        return got[1][-1][0], got[1][-1][1], got[2]
                    if got[0]:
                        return got
            return none
        if c == "#":
            i = int(rest)
            call = self.facts(mid).calls.get(i)
            if call is None:
                return none
            ts = self.targets(mid, i)
            if ts:
                d = s.m(ts[0])
                if d[M_NAME] == "<init>":
                    return s.type_facts(s.m_type[ts[0]])[0].split("$")[-1], (), s.m_type[ts[0]]
                return d[M_RET], self.parsed[s.m_file[ts[0]]][3].get(s.m_local[ts[0]], ()), s.m_type[ts[0]]
            if call.name == "<init>":
                return call.where[2:], (), tid
            name, args, at = self.typed(mid, call.where, depth + 1)
            if args:
                pick = args[0] if call.name in ("keySet", "getKey", "firstKey", "lastKey") else args[-1]
                keep = call.name in KEEP
                return (name, args, at) if keep else (pick[0], pick[1], at)
        return none

    # ---------- who changes what ----------
    def index(self, mid):
        F = self.facts(mid)
        for w in F.writes:
            p = self.place(mid, w.recv, w.name)
            if p:
                self.note(p, (mid, w.atoms, w.ctrl))
        for root, atoms, ctrl in F.stores:
            for p in self.holders(mid, root):
                if p != ("L", mid, root[1]) or root[1] in F.params:
                    self.note(p, (mid, atoms, ctrl, True))
        for i, c in F.calls.items():
            if c.root:
                for p in self.holders(mid, c.root):
                    if p[0] == "F":
                        self.invoked[p[1]].append((mid, i))
            ts = self.targets(mid, i)
            if ts:
                for k, r in enumerate(c.roots):
                    if r:
                        for p in self.holders(mid, r):
                            self.passed[p].append((mid, i, k))
                continue
            content = frozenset().union(*c.args)
            if c.root and (c.bare or c.name.startswith(MUTATORS)):
                for p in self.holders(mid, c.root):
                    self.note(p, (mid, content, c.ctrl, True))
            if c.name in FILL:
                for k, r in enumerate(c.roots):
                    if r:
                        for p in self.holders(mid, r):
                            self.note(p, (mid, content | c.recv, c.ctrl, True))

    def note(self, place, change):
        if place[0] == "F":
            self.writers[place[1]].append(change)
        else:
            self.changed[place[1:]].append(change)

    def holders(self, mid, root, depth=0):
        """Variables and fields that hold the object named by root, followed through local aliases, getters and containers."""
        if depth > 4:
            return set()
        out = set()
        if root[0] == "f":
            p = self.place(mid, root[1], root[2])
            return {p} if p else out
        F = self.facts(mid)
        if root[0] == "c" and F.calls.get(root[1]) and F.calls[root[1]].name == "<init>":
            if not self.targets(mid, root[1]):
                for r in F.calls[root[1]].roots:
                    if r:
                        out |= self.holders(mid, r, depth + 1)
            return out
        if root[0] == "v":
            out.add(("L", mid, root[1]))
            for d in F.defs.get(root[1], ()):
                if len(d.atoms) == 1:
                    (a,) = d.atoms
                    if a[0] in "vfc" and a != root:
                        out |= self.holders(mid, a, depth + 1)
            return out
        c = F.calls.get(root[1])
        ts = self.targets(mid, root[1])
        for t in ts[:8]:
            out |= self.getter(t)
        if not ts and c is not None and c.root and (c.name in KEEP or c.name.startswith(PART)):
            out |= self.holders(mid, c.root, depth + 1)
        return out

    def getter(self, t):
        if t not in self.getters:
            self.getters[t] = set()
            out = set()
            for d in self.facts(t).returns:
                for a in d.atoms:
                    if len(d.atoms) <= 2 and a[0] == "f":
                        p = self.place(t, a[1], a[2])
                        if p and p[0] == "F":
                            out.add(p)
                    elif len(d.atoms) == 1 and a[0] in "vc":
                        out |= {p for p in self.holders(t, a, 2) if p[0] == "F"}
            self.getters[t] = out
        return self.getters[t]

    def fills(self, t, k):
        """Does the method put something into the object passed as parameter k?"""
        key = (t, k)
        if key not in self.change_memo:
            self.change_memo[key] = False
            ps = self.facts(t).params
            if ps:
                p = (t, ps[min(k, len(ps) - 1)])
                self.change_memo[key] = p in self.changed or bool(self.kept(*p)) or any(
                    self.fills(u, j) for m, i, j in self.passed.get(("L",) + p, ()) for u in self.targets(m, i))
        return self.change_memo[key]

    def kept(self, t, name):
        """Fields that keep the object of a parameter and whose content is changed through the field."""
        out = []
        for w in self.facts(t).writes:
            if w.atoms == {("v", name)}:
                p = self.place(t, w.recv, w.name)
                if p and p[0] == "F" and any(len(c) > 3 for c in self.writers.get(p[1], ())):
                    out.append(p[1])
        return out

    def raises(self, t):
        """Can the method throw an exception of its own, directly or through its calls?"""
        if t not in self.raise_memo:
            self.raise_memo[t] = False
            F = self.facts(t)
            self.raise_memo[t] = bool(F.throws) or any(self.raises(u) for i in F.calls for u in self.targets(t, i)[:8])
        return self.raise_memo[t]

    # ---------- the walk ----------
    def slice(self, starts, known=None, limit=40.0, budget=400000, barred=(), only=None, real=None):
        """starts: [(method, line, whole line or only its conditions, cost)]. known: {method: (caller, line, callee name)} from a stack.
        The walk never climbs to callers in barred; with only it stays inside these methods, with real it follows only these (caller, callee) pairs.
        Returns {method: cost}, cost 0 is the observed place itself."""
        self.cost, self.best, self.heap, self.known = {}, {}, [], known or {}
        self.link, self.fields, self.barred, self.only, self.real = {}, {}, barred, only, real
        self.at, self.starts = None, starts
        for mid, line, whole, cost in starts:
            self.start(mid, line, whole, cost)
        while self.heap and budget:
            cost, _, node = heapq.heappop(self.heap)
            if cost > self.best.get(node, 1e9):
                continue
            if cost > limit:
                break
            budget -= 1
            self.at = node
            getattr(self, "go_" + node[0])(cost, *node[1:])
        self.exhausted = not budget
        return self.cost

    def silent(self):
        """The only trace of forgotten code: methods that could have changed a field on the path but do not, and methods that ran before the observed
        line and did not fail. {method: cost}"""
        out, front = {}, []
        for mid, line, _, cost in self.starts:
            for i, c in self.facts(mid).calls.items():
                if not line or c.line <= line:
                    front += [(cost + STEP["silent"], t) for t in self.targets(mid, i)]
        heapq.heapify(front)
        while front:
            c, m = heapq.heappop(front)
            if c < out.get(m, 1e9) and c < 25:
                out[m] = c
                for i in self.facts(m).calls:
                    ts = self.targets(m, i)
                    for t in ts:
                        heapq.heappush(front, (c + 1 + 0.5 * math.log2(len(ts)), t))
        for (tid, _), c in self.fields.items():
            ms = [m for ids in self.s.type_methods[tid].values() for m in ids]
            step = c + STEP["silent"] + 0.25 * math.log2(1 + len(ms))
            for m in ms:
                if step < out.get(m, 1e9):
                    out[m] = step
        return {m: c for m, c in out.items() if c < self.cost.get(m, 1e9)}

    def push(self, node, cost):
        if self.only is not None and node[0] != "F" and node[1] not in self.only:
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
        for i, c in F.calls.items():
            if not line or c.line < line:
                self.failure(mid, i, cost + STEP["before"] - STEP["raise"], True)
        self.push(("E", mid), cost)

    def atoms(self, mid, atoms, cost, up):
        for a in atoms:
            k = a[0]
            if k == "v":
                self.push(("L", mid, a[1], up), cost)
            elif k == "f":
                p = self.place(mid, a[1], a[2])
                if p:
                    self.push(("F", p[1]) if p[0] == "F" else ("L", p[1], p[2], True), cost + (STEP["field"] if p[0] == "F" else 0))
            elif k == "c":
                self.push(("C", mid, a[1], up), cost)
            elif k == "x":
                for i in a[1]:
                    self.failure(mid, i, cost, up)
                    if not self.targets(mid, i) and i in self.facts(mid).calls:
                        self.push(("C", mid, i, up), cost + STEP["raise"])
            elif k == "s":
                t = self.type_of(mid, a[1])
                if t >= 0:
                    for m in self.s.targets(t, "toString", 0):
                        self.push(("R", m), cost + STEP["text"])

            elif k == "i":
                t = self.type_of(mid, a[1])
                for m in self.iteration(t) if t >= 0 else ():
                    self.push(("R", m), cost + STEP["call"])
            elif k == "l":
                for t in self.targets(mid, a[1]):
                    self.push(("U", t, a[2]), cost + STEP["call"])

    def failure(self, mid, i, cost, up):
        """The call may have ended with an exception."""
        ts = [t for t in self.targets(mid, i) if self.raises(t)]
        for t in ts:
            self.push(("X", t), cost + STEP["raise"])
        if ts:
            c = self.facts(mid).calls[i]
            self.atoms(mid, c.recv.union(*c.args), cost + STEP["raise"], up)
            self.conditions(mid, c.ctrl, cost + STEP["raise"], up)

    def made_in(self, mid):
        """Project classes whose objects the method creates, anonymous ones included."""
        out = set(self.inside.get(mid, ()))
        for c in self.facts(mid).calls.values():
            if c.name == "<init>" and c.where[:2] == "T:":
                out.add(self.type_of(mid, c.where))
        return out - {-1}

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
                    for t in self.targets(mid, i):
                        self.push(("U", t, j), cost + STEP["call"])
        kept = {self.place(mid, w.recv, w.name) for w in F.writes if p in w.atoms}
        for i, c in F.calls.items():
            if p in c.roots and c.root and not self.targets(mid, i):
                kept |= self.holders(mid, c.root)
        for f in kept:
            if f and f[0] == "F":
                self.push(("F", f[1]), cost + STEP["field"])
                for m, i in self.invoked.get(f[1], ()):
                    step = cost + STEP["field"] + 0.5 * math.log2(len(self.invoked[f[1]]))
                    self.touch(m, step)
                    self.conditions(m, self.facts(m).calls[i].ctrl, step, True)
                    self.push(("E", m), step)

    def conditions(self, mid, ctrl, cost, up):
        F = self.facts(mid)
        for k in ctrl:
            self.atoms(mid, F.conds[k], cost + STEP["ctrl"], up)

    def go_C(self, cost, mid, i, up):
        c = self.facts(mid).calls.get(i)
        if c is None:
            return
        self.atoms(mid, c.recv.union(*c.args), cost, up)
        ts = self.targets(mid, i)
        for t in ts:
            self.push(("R", t), cost + STEP["call"] + 0.5 * math.log2(len(ts)))
        for m in self.lib.get((mid, i), ()):
            if self.real is not None and (mid, m) not in self.real:
                continue
            keyed = self.s.m(m)[M_NAME] in ("equals", "hashCode", "compareTo", "compare")
            self.push(("R", m), cost + (STEP["call"] if keyed else STEP["library"] + 0.25 * math.log2(len(self.lib[mid, i]))))
            self.push(("X", m), cost + STEP["library"] + STEP["raise"])

    def go_R(self, cost, mid):
        F = self.facts(mid)
        if self.outside(self.s.m_type[mid]):
            for d in F.returns:
                for a in d.atoms:
                    t = self.type_of(mid, "#%d" % a[1] if a[0] == "c" else "?" + a[2] if a[0] == "f" and a[1] == "" else "T:" + F.types.get(a[1], "") if a[0] == "v" else "!")
                    for m in self.entries(t) if t >= 0 else ():
                        self.push(("R", m), cost + STEP["library"])
                        self.push(("X", m), cost + STEP["library"] + STEP["raise"])
        for d in F.returns:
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

    def go_L(self, cost, mid, name, up):
        F = self.facts(mid)
        for d in F.defs.get(name, ()):
            self.touch(mid, cost)
            self.atoms(mid, d.atoms, cost, up)
            self.conditions(mid, d.ctrl, cost, up)
        self.changes(("L", mid, name), self.changed.get((mid, name), ()), cost, up)
        if up and name in F.params:
            k = F.params.index(name)
            sites = self.sites(mid)
            for c, i in sites:
                args = self.facts(c).calls[i].args if i in self.facts(c).calls else ()
                if args:
                    step = cost + STEP["caller"] + 0.5 * math.log2(len(sites))
                    self.touch(c, step)
                    self.atoms(c, args[min(k, len(args) - 1)], step, True)

    def go_F(self, cost, field):
        self.fields[field] = cost
        self.changes(("F", field), self.writers.get(field, ()), cost, True)

    def changes(self, place, direct, cost, up):
        extra = 0.25 * math.log2(1 + len(direct))
        for m, atoms, ctrl, *_ in direct:
            self.touch(m, cost + extra)
            self.atoms(m, atoms, cost + extra, up if place[0] == "L" else True)
            self.conditions(m, ctrl, cost + extra, up if place[0] == "L" else True)
            if place[0] == "F":
                self.push(("E", m), cost + extra + STEP["run"])
        for m, i, k in self.passed.get(place, ()):
            for t in self.targets(m, i):
                if self.fills(t, k):
                    self.push(("M", t, k), cost + STEP["out"])
                    c = self.facts(m).calls[i]
                    self.touch(m, cost + extra)
                    self.atoms(m, frozenset().union(*c.args), cost + STEP["out"], up if place[0] == "L" else True)
                    self.conditions(m, c.ctrl, cost + STEP["out"], up if place[0] == "L" else True)

    def go_M(self, cost, mid, k):
        ps = self.facts(mid).params
        self.touch(mid, cost)
        if ps:
            p = ps[min(k, len(ps) - 1)]
            self.changes(("L", mid, p), self.changed.get((mid, p), ()), cost, False)
            for f in self.kept(mid, p):
                self.changes(("F", f), [w for w in self.writers[f] if len(w) > 3], cost + STEP["field"], True)

    def go_E(self, cost, mid):
        sites = self.sites(mid)
        for c, i in sites:
            step = cost + STEP["run"] + 0.5 * math.log2(len(sites))
            self.touch(c, step)
            call = self.facts(c).calls.get(i)
            if call:
                self.conditions(c, call.ctrl, step, True)
            self.push(("E", c), step)

    def sites(self, mid):
        """Calls that can enter the method; only the one in the stack when the stack names it."""
        all_sites = self.callers.get(mid, [])
        if mid in self.known:
            caller, line, name = self.known[mid]
            mine = [(c, i) for c, i in all_sites if c == caller]
            if not mine:
                mine = [(caller, i) for i, c in self.facts(caller).calls.items() if c.name == name]
            if mine:
                near = min(abs(self.facts(c).calls[i].line - line) if i in self.facts(c).calls else 999 for c, i in mine)
                return [(c, i) for c, i in mine if i in self.facts(c).calls and abs(self.facts(c).calls[i].line - line) == near] or mine
        if self.real is not None:
            all_sites = [x for x in all_sites if (x[0], mid) in self.real]
        return [x for x in all_sites if x[0] not in self.barred] if self.barred else all_sites

    def why(self, node):
        """The chain of nodes from the start to this node."""
        out = []
        while node is not None and len(out) < 60:
            out.append(node)
            node = self.link.get(node)
        return out[::-1]


def starts_of(frames, emitters):
    """Observed places as starts of the walk, and the known callers from the stacks. frames, emitters: as in features.Case."""
    starts, known, last = [], {}, {}
    for b, i, k, mid, at, callee in frames:
        starts.append((mid, at, k == 0, min(0.2 * k, 3)))
        if b in last and last[b][0] == k - 1:
            known.setdefault(last[b][1], (mid, at, callee))
        last[b] = (k, mid)
    for mid, (score, level, j, line) in sorted(emitters.items(), key=lambda x: (-x[1][1], -x[1][0]))[:20]:
        starts.append((mid, line, True, 0.5 if frames else 0.0))
    return starts, known
