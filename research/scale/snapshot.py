"""One source snapshot: name resolution, call edges, field edges."""

import re
from collections import defaultdict

import numpy as np

from javafacts import (simple_name, F_ABSTRACT, F_CLINIT, M_CALLS, M_FLAGS, M_NAME, M_PARAMS, M_READS, M_RET, M_START, M_END, M_TYPE,
                       M_WRITES, F_VARARGS)

TEST = re.compile(r"(^|/)(test|tests|testing|it|itest|itests|jmh|testFixtures|test-\w+|\w+-tests?|src/test\w*|testutils?)(/|$)|"
                  r"(^|/)(Test\w*|\w*(Test|Tests|TestCase|TestBase|IT|ITCase|Benchmark))\.java$|(package|module)-info\.java$")
GENERATED = re.compile(r"(^|/)(gen|generated|gen-java\w*|gen-javabean|generated-sources|thrift-gen|proto-gen)(/|$)")
MAX_VIRTUAL = 25


def production(path):
    return path.endswith(".java") and not TEST.search(path) and not GENERATED.search(path)


class Snapshot:
    def __init__(self, files):
        """files: list of (path, facts)."""
        self.files = files
        self.type_id = {}
        self.types = []          # (file index, type index in file)
        self.m_file, self.m_local, self.m_type = [], [], []
        self.type_methods = []   # tid -> {name: [method ids]}
        first_type = []
        for fi, (path, facts) in enumerate(files):
            package, _, types, methods = facts
            base = len(self.types)
            first_type.append(base)
            prefix = package + "." if package else ""
            for ti, t in enumerate(types):
                self.type_id.setdefault(prefix + t[0], base + ti)
                self.types.append((fi, ti))
                self.type_methods.append({})
            for li, m in enumerate(methods):
                mid = len(self.m_file)
                self.m_file.append(fi)
                self.m_local.append(li)
                tid = base + m[M_TYPE]
                self.m_type.append(tid)
                self.type_methods[tid].setdefault(m[M_NAME], []).append(mid)
        self.first_type = first_type
        self.small = {x for x in (simple_name(t[0]) for _, f in files for t in f[2]) if x[:1].islower()}   # classes named against the custom
        self.local, self.locals = {}, []       # (outer class, name) -> a local class; visible by name only inside its method
        for tid, (fi, ti) in enumerate(self.types):
            binary = self.files[fi][1][2][ti][0]
            head, _, last = binary.rpartition("$")
            if head and last[:1].isdigit() and not last.isdigit():
                self.local.setdefault((self.packages_of(fi) + head, simple_name(binary)), tid)
                self.locals.append(tid)
        self.n = len(self.m_file)
        self.names = [{} for _ in files]       # per-file memo: simple name -> tid
        self.packages = [f[1][0] for f in files]
        self.imports = []
        for _, facts in files:
            exact, wild = {}, []
            for name, static, wildcard in facts[1]:
                if wildcard:
                    wild.append(name)
                elif not static:
                    exact[name.rsplit(".", 1)[-1]] = name
                elif "$".join(name.rsplit(".", 1)) in self.type_id:      # a nested class can be imported as a static member
                    exact.setdefault(name.rsplit(".", 1)[-1], name)
            self.imports.append((exact, wild))
        self.supers = [None] * len(self.types)
        self.subs = defaultdict(list)
        for tid in range(len(self.types)):
            for s in self._supers(tid):
                self.subs[s].append(tid)
        self.lookup_memo, self.field_memo, self.target_memo = {}, {}, {}
        self.by_name = defaultdict(list)
        for tid, ms in enumerate(self.type_methods):
            for name, ids in ms.items():
                if name[0] != "<":
                    self.by_name[name].extend(ids)

    def packages_of(self, fi):
        package = self.files[fi][1][0]
        return package + "." if package else ""

    def m(self, mid):
        return self.files[self.m_file[mid]][1][3][self.m_local[mid]]

    def path(self, mid):
        return self.files[self.m_file[mid]][0]

    def type_facts(self, tid):
        fi, ti = self.types[tid]
        return self.files[fi][1][2][ti]

    def outer(self, tid):
        o = self.type_facts(tid)[6]
        return self.first_type[self.types[tid][0]] + o if o >= 0 else -1

    def binary(self, tid):
        fi, ti = self.types[tid]
        p = self.packages[fi]
        return (p + "." if p else "") + self.files[fi][1][2][ti][0]

    def resolve_type(self, name, tid):
        """Type id for a name written inside type tid, or -1 when it is not a project type."""
        name = name.rstrip("[]")
        if not name or name[0].islower() and "." not in name and name not in self.small:
            return -1
        fi = self.types[tid][0]
        memo = self.names[fi]
        key = (name, tid) if self.type_facts(tid)[6] >= 0 or self.type_facts(tid)[2] else name
        if key in memo:
            return memo[key]
        memo[key] = -1
        memo[key] = out = self._resolve_type(name, tid, fi)
        return out

    def _resolve_type(self, name, tid, fi):
        get = self.type_id.get
        head, _, tail = name.partition(".")
        package = self.packages[fi]
        prefix = package + "." if package else ""
        if head[:1].islower() and head not in self.small:
            parts = name.split(".")
            for i, p in enumerate(parts):                      # a package can have a capital letter too: every cut is tried
                found = get(".".join(parts[:i + 1]) + "".join("$" + q for q in parts[i + 1:]), -1)
                if found >= 0:
                    return found
            return -1
        found = -1
        binary = self.files[fi][1][2][self.types[tid][1]][0]
        scope = binary
        while found < 0:
            found = get(prefix + scope + "$" + head, -1)
            if simple_name(scope) == head:
                found = get(prefix + scope, found)
            if "$" not in scope:
                break
            scope = scope.rsplit("$", 1)[0]
        if found < 0:                                          # a member class that an enclosing class inherits hides imports and the package
            scope = tid
            while scope >= 0 and found < 0:
                found = self.member(scope, head)
                scope = self.outer(scope)
        exact, wild = self.imports[fi]
        if found < 0 and head in exact:
            q = exact[head]
            found = get(q, -1)
            if found < 0:
                outer, inner = q, ""
                while found < 0 and "." in outer:
                    outer, _, last = outer.rpartition(".")
                    inner = "$" + last + inner
                    found = get(outer + inner, -1)
            if found < 0:
                return -1
        if found < 0:
            found = get(prefix + head, -1)
        if found < 0:
            for w in wild:
                found = get(w + "." + head, get(w + "$" + head, -1))
                if found >= 0:
                    break
        if found < 0:                                          # a local class that another local class names
            scope = binary
            while found < 0 and scope:
                found = self.local.get((prefix + scope, head), -1)
                scope = scope.rpartition("$")[0]
        for part in tail.split(".") if tail else ():
            if found < 0:
                break
            found = get(self.binary(found) + "$" + part, self.member(found, part))
        return found

    def member(self, tid, name):
        """A member class that the type inherits, -1 when there is none."""
        seen, queue = {tid}, [tid]
        while queue and len(seen) < 40:
            for s in self._supers(queue.pop(0)):
                if s not in seen:
                    seen.add(s)
                    queue.append(s)
                    x = self.type_id.get(self.binary(s) + "$" + name, -1)
                    if x >= 0:
                        return x
        return -1

    def _supers(self, tid):
        if self.supers[tid] is None:
            self.supers[tid] = []
            out = [self.resolve_type(s, tid) for s in self.type_facts(tid)[2]]
            self.supers[tid] = [s for s in out if s >= 0 and s != tid]
        return self.supers[tid]

    def field(self, tid, name):
        """(owner type id, declared type name) of a field visible from tid, or None."""
        key = (tid, name)
        if key in self.field_memo:
            return self.field_memo[key]
        out, scope = None, tid
        while scope >= 0 and out is None:
            seen, queue = {scope}, [scope]
            while queue:
                t = queue.pop(0)
                ty = self.type_facts(t)[5].get(name)
                if ty is not None:
                    out = (t, ty)
                    break
                for s in self._supers(t):
                    if s not in seen:
                        seen.add(s)
                        queue.append(s)
            scope = self.outer(scope)
        self.field_memo[key] = out
        return out

    def _own(self, tid, name, argc):
        ms = self.type_methods[tid].get(name)
        if not ms:
            return []
        if name == "<init>":
            ms = [m for m in ms if not self.m(m)[M_FLAGS] & F_CLINIT] or ms
        if argc < 0:
            return ms
        fit = [m for m in ms if len(self.m(m)[M_PARAMS]) == argc]
        if fit:
            return fit
        return [m for m in ms if self.m(m)[M_FLAGS] & F_VARARGS and len(self.m(m)[M_PARAMS]) - 1 <= argc]

    def lookup(self, tid, name, argc):
        """Declarations of name visible in tid, nearest supertype first."""
        key = (tid, name, argc)
        if key in self.lookup_memo:
            return self.lookup_memo[key]
        seen, queue, out = {tid}, [tid], []
        while queue and not out:
            t = queue.pop(0)
            out = self._own(t, name, argc)
            if name == "<init>":
                break
            for s in self._supers(t):
                if s not in seen:
                    seen.add(s)
                    queue.append(s)
        self.lookup_memo[key] = out
        return out

    def overrides(self, mid):
        """Methods in subtypes with the same name and arity."""
        m, tid = self.m(mid), self.m_type[mid]
        out, seen, queue = [], {tid}, [tid]
        while queue and len(out) < MAX_VIRTUAL and len(seen) < 400:
            for s in self.subs.get(queue.pop(0), ()):
                if s not in seen:
                    seen.add(s)
                    queue.append(s)
                    out += self._own(s, m[M_NAME], len(m[M_PARAMS]))
        return out[:MAX_VIRTUAL]

    def targets(self, tid, name, argc, virtual=True):
        key = (tid, name, argc, virtual)
        if key in self.target_memo:
            return self.target_memo[key]
        out = list(self.lookup(tid, name, argc))
        if virtual and name != "<init>":
            for m in list(out):
                out += self.overrides(m)
        out = list(dict.fromkeys(out))
        self.target_memo[key] = out
        return out

    def constant(self, name, tid):
        """Type of a constant written like a class: Color.BLUE, Foo.INSTANCE."""
        owner, _, last = name.rpartition(".")
        t = self.resolve_type(owner, tid)
        if t < 0:
            t = self.constant(owner, tid) if "." in owner else -1
        f = self.field(t, last) if t >= 0 else None
        return self.resolve_type(f[1], f[0]) if f else -1

    def receiver(self, tid, recv, results):
        """Type id of a receiver description produced by javafacts.receiver, -1 when unknown."""
        if recv == "":
            return tid
        c = recv[0]
        if c == "T":
            t = self.resolve_type(recv[2:], tid)
            return t if t >= 0 or "." not in recv else self.constant(recv[2:], tid)
        if c == "?":
            f = self.field(tid, recv[1:])
            if f:
                return self.resolve_type(f[1], f[0])
            return self.resolve_type(recv[1:], tid) if recv[1:2].isupper() or recv[1:] in self.small else -1
        if c == "#":
            i = int(recv[1:])
            return results[i] if 0 <= i < len(results) else -1
        if c == "^":
            s = self._supers(tid)
            return s[0] if s else -1
        return -1

    def calls_of(self, mid):
        """[(call, [target ids])] for one method."""
        m, tid = self.m(mid), self.m_type[mid]
        results, out = [], []
        for call in m[M_CALLS]:
            name, argc, _, recv = call
            if recv[:1] == "@":
                own = self.type_methods[self.first_type[self.types[tid][0]] + int(recv[1:])]
                results.append(-1)
                out.append((call, [t for ms in own.values() for t in ms][:MAX_VIRTUAL]))
                continue
            rt = self.receiver(tid, recv, results)
            ts = []
            if rt >= 0:
                if recv == "" and name != "<init>":
                    scope = tid
                    while scope >= 0 and not ts:
                        ts = self.targets(scope, name, argc)
                        scope = self.outer(scope)
                else:
                    ts = self.targets(rt, name, argc, virtual=recv != "^")
            elif recv[:1] in ("!", "#") and argc >= 0:
                same = self.by_name.get(name, ())
                if len(same) <= 8:
                    same = [t for t in same if len(self.m(t)[M_PARAMS]) == argc]
                    ts = same if len(same) <= 3 else []
            res = -1
            if name == "<init>":
                res = rt
                if rt >= 0 and recv[:1] == "T":
                    own = self.type_methods[rt]
                    ts = ts + [t for x in ("run", "call") for t in own.get(x, ()) if not self.m(t)[M_PARAMS]]
            elif ts:
                d = self.m(ts[0])
                res = self.resolve_type(d[M_RET], self.m_type[ts[0]])
            results.append(res)
            out.append((call, ts))
        return out

    def anonymous(self, tid, call):
        if call[3][:1] != "@":
            return []
        own = self.type_methods[self.first_type[self.types[tid][0]] + int(call[3][1:])]
        return [t for ms in own.values() for t in ms]

    def build(self, calls=True):
        """Arrays of call edges and field accesses. Without calls only the fields: FlowGraph finds the calls itself."""
        src, dst, w = [], [], []
        field_ids, fr, fw = {}, [], []
        self.targets_of = {}
        for mid in range(self.n):
            m, tid = self.m(mid), self.m_type[mid]
            seen = {}
            if m[M_CALLS]:
                resolved = self.calls_of(mid) if calls else [(c, self.anonymous(tid, c)) for c in m[M_CALLS]]
                self.targets_of[mid] = [ts for _, ts in resolved]
                for call, ts in resolved:
                    if ts:
                        x = 1.0 / len(ts)
                        for t in ts:
                            if t != mid and seen.get(t, 0) < x:
                                seen[t] = x
            for t, x in seen.items():
                src.append(mid)
                dst.append(t)
                w.append(x)
            for kind, store in ((M_READS, fr), (M_WRITES, fw)):
                done = set()
                for owner, name, _ in m[kind]:
                    if (owner, name) in done:
                        continue
                    done.add((owner, name))
                    f = self.access(tid, owner, name)
                    if f is not None:
                        store.append((mid, field_ids.setdefault(f, len(field_ids))))
        self.src, self.dst, self.w = np.array(src, np.int32), np.array(dst, np.int32), np.array(w, np.float32)
        self.field_ids = field_ids
        self.reads = np.array(fr, np.int32).reshape(-1, 2)
        self.writes = np.array(fw, np.int32).reshape(-1, 2)
        self.writers, self.readers = defaultdict(list), defaultdict(list)
        for a, b in fw:
            self.writers[b].append(a)
        for a, b in fr:
            self.readers[b].append(a)

    def access(self, tid, owner, name):
        if owner == "":
            f = self.field(tid, name)
            return (f[0], name) if f else None
        rt = self.receiver(tid, owner, ())
        if rt < 0:
            return None
        f = self.field(rt, name)
        return (f[0], name) if f else None

    def find_frame(self, cls, method, line):
        """Method id for a stack frame, or -1."""
        method = re.sub(r"^lambda\$(\w+?|new|static)\$\d+$", r"\1", method)
        method = {"new": "<init>", "static": "<clinit>"}.get(method, method)
        tid = self.type_id.get(cls, -1)
        scope = cls
        while tid < 0 and "$" in scope:
            scope = scope.rsplit("$", 1)[0]
            tid = self.type_id.get(scope, -1)
        if tid < 0:
            return -1
        ms = self.type_methods[tid].get(method, [])
        if not ms and scope != cls:
            fi = self.types[tid][0]
            base = self.first_type[fi]
            for ti in range(len(self.files[fi][1][2])):
                ms = ms + self.type_methods[base + ti].get(method, [])
        if not ms:
            for s in self._supers(tid):
                ms = self.type_methods[s].get(method, [])
                if ms:
                    break
        if not ms:
            return -1
        if line > 0:
            inside = [m for m in ms if self.m(m)[M_START] <= line <= self.m(m)[M_END]]
            if inside:
                return inside[-1]
            return min(ms, key=lambda m: min(abs(self.m(m)[M_START] - line), abs(self.m(m)[M_END] - line)))
        return max(ms, key=lambda m: self.m(m)[M_END] - self.m(m)[M_START])
