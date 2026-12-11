"""Repository index: file table, definitions, import / call / inheritance / containment graphs.
Pure name resolution on parsed summaries; nothing is executed."""
from collections import defaultdict

import numpy as np

from .parse import modname

CONTAINER_METHODS = set()
for _t in (str, list, dict, set, tuple, int, float, bytes, frozenset):
    CONTAINER_METHODS |= set(dir(_t))
CONTAINER_METHODS |= {"read", "write", "close", "open", "run", "main", "setup", "start", "stop", "send", "recv", "flush"}


class RepoIndex:
    def __init__(self, paths, summs):
        self.paths = paths
        self.S = summs
        F = len(paths)
        self.F = F
        self.mod = [modname(p) for p in paths]
        self.mod2file = {}
        for i, m in enumerate(self.mod):
            if m:
                self.mod2file.setdefault(m, i)
        self.suffix = defaultdict(list)
        for i, p in enumerate(paths):
            comps = p.split("/")
            for s in range(len(comps)):
                self.suffix["/".join(comps[s:])].append(i)
        # global node table
        self.off = np.zeros(F + 1, np.int64)
        for i, s in enumerate(summs):
            self.off[i + 1] = self.off[i] + len(s["nodes"])
        M = int(self.off[-1])
        self.M = M
        self.nfile = np.zeros(M, np.int64)
        self.nkind = np.zeros(M, np.int8)  # 1 function, 2 class
        self.nparent = -np.ones(M, np.int64)
        self.ncls = -np.ones(M, np.int64)
        self.nstart = np.zeros(M, np.int64)
        self.nend = np.zeros(M, np.int64)
        self.nname = [None] * M
        self.nqual = [None] * M
        self.top_defs = [dict() for _ in range(F)]
        self.methods_of = {}
        self.by_name_fn = defaultdict(list)
        self.by_name_top = defaultdict(list)
        self.name_files = defaultdict(set)
        self.name_nodes = defaultdict(list)
        for i, s in enumerate(summs):
            o = int(self.off[i])
            for li, n in enumerate(s["nodes"]):
                g = o + li
                self.nfile[g] = i
                self.nkind[g] = 1 if n["k"] == "f" else 2
                p = n["parent"]
                self.nparent[g] = o + p if p >= 0 else -1
                c = n["cls"]
                self.ncls[g] = o + c if c >= 0 else -1
                self.nstart[g] = n["start"]
                self.nend[g] = n["end"]
                self.nname[g] = n["name"]
                self.nqual[g] = n["qual"]
                self.name_files[n["name"]].add(i)
                self.name_nodes[n["name"]].append(g)
                if p < 0:
                    self.top_defs[i].setdefault(n["name"], g)
                    self.by_name_top[n["name"]].append(g)
                if n["k"] == "f" and (p < 0 or s["nodes"][p]["k"] == "c"):
                    self.by_name_fn[n["name"]].append(g)
                if p >= 0 and s["nodes"][p]["k"] == "c" and n["k"] == "f":
                    self.methods_of.setdefault(o + p, {}).setdefault(n["name"], g)
        self.is_fn = self.nkind == 1
        self._imap = {}
        self.bases = {}
        self.stats = defaultdict(int)
        self.file_edges = defaultdict(set)
        self.fn_edges = defaultdict(set)
        self._build()

    # ----- imports
    def imap(self, i):
        r = self._imap.get(i)
        if r is not None:
            return r
        self._imap[i] = {}  # guards recursion
        m = {}
        mod = self.mod[i]
        pkg = mod if self.paths[i].endswith("__init__.py") else (mod.rsplit(".", 1)[0] if "." in mod else "")
        for imp in self.S[i]["imports"]:
            if imp[0] == "imp":
                _, dotted_, asname = imp
                if asname:
                    f = self.mod2file.get(dotted_)
                    if f is not None:
                        m[asname] = ("m", f)
                else:
                    first = dotted_.split(".")[0]
                    f = self.mod2file.get(first)
                    m[first] = ("m", f) if f is not None else ("p", first)
                    f2 = self.mod2file.get(dotted_)
                    if f2 is not None:
                        self.file_edges[(i, f2)].add("imp")
                        self.stats["imp_edges"] += 0
            else:
                _, level, module, names = imp
                if level:
                    base = pkg.split(".") if pkg else []
                    if level - 1 > len(base):
                        continue
                    base = base[:len(base) - (level - 1)]
                    absmod = ".".join(base + ([module] if module else []))
                else:
                    absmod = module
                fm = self.mod2file.get(absmod)
                for name, asname in names:
                    if name == "*":
                        continue
                    local = asname or name
                    sub = self.mod2file.get(absmod + "." + name if absmod else name)
                    if sub is not None:
                        m[local] = ("m", sub)
                        self.file_edges[(i, sub)].add("imp")
                    elif fm is not None:
                        m[local] = ("s", fm, name)
                if fm is not None and fm != i:
                    self.file_edges[(i, fm)].add("imp")
        self._imap[i] = m
        # edge to the file that really defines a re-exported symbol
        for local, v in m.items():
            if v[0] == "s":
                g = self.resolve_symbol(v[1], v[2])
                if g is not None:
                    j = int(self.nfile[g])
                    if j != i:
                        self.file_edges[(i, j)].add("imp")
        return m

    def resolve_symbol(self, f, name, depth=0):
        g = self.top_defs[f].get(name)
        if g is not None:
            return g
        if depth < 3:
            im = self.imap(f).get(name)
            if im and im[0] == "s":
                return self.resolve_symbol(im[1], im[2], depth + 1)
        return None

    def resolve_dotted(self, i, recv, attr):
        parts = recv.split(".")
        im = self.imap(i).get(parts[0])
        if not im:
            return None
        if im[0] == "m":
            full = ".".join([self.mod[im[1]]] + parts[1:])
        elif im[0] == "p":
            full = recv
        else:
            return None
        f = self.mod2file.get(full)
        if f is None:
            return None
        return self.resolve_symbol(f, attr)

    def unique_top(self, name):
        l = self.by_name_top.get(name)
        return l[0] if l and len(l) == 1 else None

    def unique_method(self, name):
        if name.startswith("__") or name in CONTAINER_METHODS:
            return None
        l = self.by_name_fn.get(name)
        return l[0] if l and len(l) == 1 else None

    def find_method(self, c, attr, depth=0):
        g = self.methods_of.get(c, {}).get(attr)
        if g is not None:
            return g
        if depth < 4:
            for b in self.bases.get(c, ()):
                g = self.find_method(b, attr, depth + 1)
                if g is not None:
                    return g
        return None

    def enclosing_class(self, g):
        p = g
        while p >= 0:
            if self.ncls[p] >= 0:
                return int(self.ncls[p])
            p = int(self.nparent[p])
        return -1

    def resolve_bare(self, i, name):
        g = self.top_defs[i].get(name)
        if g is not None:
            return g, "local"
        im = self.imap(i).get(name)
        if im and im[0] == "s":
            g = self.resolve_symbol(im[1], im[2])
            if g is not None:
                return g, "import"
        g = self.unique_top(name)
        if g is not None:
            return g, "unique"
        return None, None

    def resolve_call(self, i, g, call):
        kind = call[0]
        if kind == "n":
            return self.resolve_bare(i, call[1])
        if kind == "s":
            c = self.enclosing_class(g) if g >= 0 else -1
            if c >= 0:
                t = self.find_method(c, call[1])
                if t is not None:
                    return t, "self"
            t = self.unique_method(call[1])
            return (t, "unique") if t is not None else (None, None)
        if kind == "a":
            _, recv, attr = call
            im = self.imap(i).get(recv)
            if im and im[0] == "m":
                t = self.resolve_symbol(im[1], attr)
                if t is not None:
                    return t, "import"
            elif im and im[0] == "s":
                c = self.resolve_symbol(im[1], im[2])
                if c is not None and self.nkind[c] == 2:
                    t = self.find_method(c, attr)
                    if t is not None:
                        return t, "import"
            else:
                c = self.top_defs[i].get(recv)
                if c is not None and self.nkind[c] == 2:
                    t = self.find_method(c, attr)
                    if t is not None:
                        return t, "local"
            t = self.unique_method(attr)
            return (t, "unique") if t is not None else (None, None)
        if kind == "d":
            t = self.resolve_dotted(i, call[1], call[2])
            if t is not None:
                return t, "import"
            t = self.unique_method(call[2])
            return (t, "unique") if t is not None else (None, None)
        t = self.unique_method(call[1])
        return (t, "unique") if t is not None else (None, None)

    # ----- graphs
    def _build(self):
        st = self.stats
        for i in range(self.F):
            self.imap(i)
        # bases
        for i, s in enumerate(self.S):
            o = int(self.off[i])
            for li, n in enumerate(s["nodes"]):
                if n["k"] != "c":
                    continue
                g = o + li
                res = []
                for b in n["bases"]:
                    t = None
                    if "." in b:
                        recv, attr = b.rsplit(".", 1)
                        t = self.resolve_dotted(i, recv, attr)
                    else:
                        t, _ = self.resolve_bare(i, b)
                    if t is not None and self.nkind[t] == 2 and t != g:
                        res.append(t)
                        self.fn_edges[(g, t)].add("inh")
                        j = int(self.nfile[t])
                        if j != i:
                            self.file_edges[(i, j)].add("inh")
                        st["inh_edges"] += 1
                self.bases[g] = res
        for g in range(self.M):
            p = int(self.nparent[g])
            if p >= 0:
                self.fn_edges[(p, g)].add("cont")
        # calls
        for i, s in enumerate(self.S):
            o = int(self.off[i])
            work = [(-1, s["modcalls"])] + [(o + li, n["calls"]) for li, n in enumerate(s["nodes"])]
            for g, calls in work:
                for call in calls:
                    st["calls_total"] += 1
                    t, rule = self.resolve_call(i, g, call)
                    if t is None:
                        st["calls_unresolved"] += 1
                        continue
                    st["calls_res_" + rule] += 1
                    targets = [t]
                    if self.nkind[t] == 2:
                        init = self.methods_of.get(t, {}).get("__init__")
                        if init is not None:
                            targets.append(init)
                    j = int(self.nfile[t])
                    if j != i:
                        self.file_edges[(i, j)].add("call")
                    if g >= 0:
                        for tt in targets:
                            if tt != g:
                                self.fn_edges[(g, tt)].add("call")
        # arrays
        self.file_graph = self._arrays(self.file_edges)
        self.fn_graph = self._arrays(self.fn_edges)
        for typ in ("imp", "call", "inh"):
            st["file_edges_" + typ] = sum(1 for v in self.file_edges.values() if typ in v)
        for typ in ("call", "inh", "cont"):
            st["fn_edges_" + typ] = sum(1 for v in self.fn_edges.values() if typ in v)
        st["file_nodes"] = self.F
        st["file_edges"] = len(self.file_edges)
        st["fn_nodes"] = self.M
        st["fn_cand"] = int(self.is_fn.sum())
        st["fn_edges"] = len(self.fn_edges)
        st["files_unparsed"] = sum(1 for s in self.S if not s["parsed"])

    @staticmethod
    def _arrays(edges):
        if not edges:
            z = np.zeros(0, np.int64)
            return z, z, np.zeros(0)
        keys = sorted(edges)
        src = np.fromiter((k[0] for k in keys), np.int64, len(keys))
        dst = np.fromiter((k[1] for k in keys), np.int64, len(keys))
        w = np.fromiter((len(edges[k]) for k in keys), np.float64, len(keys))
        return src, dst, w

    def file_by_path_suffix(self, p):
        return self.suffix.get(p, [])
