"""Features of every candidate method for one bug report. Labels are never read here."""

import re
from collections import defaultdict

import numpy as np
import scipy.sparse as sp

import slices
from snapshot import production
from javafacts import (F_ABSTRACT, F_CATCH, F_CLINIT, F_CTOR, F_FIELD, F_NULLRET, F_PUBLIC, F_STATIC, F_SYNC, M_CALLS, M_END,
                       M_FLAGS, M_LOGS, M_NAME, M_PARAMS, M_START, M_THROWS, M_TOKENS, VOCAB, tokens)

FAR = 9.0
SPLIT = re.compile(r"\{\w*\}|%[-+0-9.,]*[a-zA-Z]|\{\d+(?:,[^}]*)?\}")
EXC_KINDS = ["NullPointer", "ClassCast", "IndexOutOfBounds", "IllegalState", "IllegalArgument", "ClassNotFound|NoClassDef|NoSuchMethod",
             "OutOfMemory|StackOverflow", "Timeout", "FileNotFound", "IOException|EOF|Connect|Socket|Closed", "Interrupted",
             "ConcurrentModification", "Security|Access|Auth|Permission|Kerberos|Sasl", "Parse|Format|Semantic|Syntax", "Assertion",
             "RuntimeException", "UnsupportedOperation", "Remote|Rpc"]


class FileCache:
    """Per-blob arrays derived from facts, kept between consecutive snapshots."""

    def __init__(self):
        self.store = {}

    def get(self, sha, facts):
        if sha not in self.store:
            package, _, types, methods = facts
            docs = [m[M_TOKENS] for m in methods]
            names = [sorted(set(tokens(types[m[0]][0].replace("$", " ") + " " + m[M_NAME]))) for m in methods]
            logs, throws = [], []
            for i, m in enumerate(methods):
                for level, parts, line, _ in m[M_LOGS]:
                    q = literals(parts)
                    if q:
                        logs.append((i, level, q, line))
                for ty, parts, line, _ in m[M_THROWS]:
                    throws.append((i, ty.split(".")[-1], literals(parts), line))
            cat = lambda xs: (np.fromiter((t for x in xs for t in x), np.int32), np.array([len(x) for x in xs], np.int32))
            self.store[sha] = (cat(docs), cat(names), logs, throws)
        return self.store[sha]

    def keep(self, shas):
        for s in list(self.store):
            if s not in shas:
                del self.store[s]


def literals(parts):
    """Literal pieces of a message template with at least two letters."""
    out = []
    for p in parts:
        if p:
            for q in SPLIT.split(p):
                q = q.strip(" .:,;-'\"()[]=!")
                if sum(c.isalpha() for c in q) >= 2:
                    out.append(q)
    return out


def matches(parts, text):
    at = 0
    for p in parts:
        at = text.find(p, at)
        if at < 0:
            return False
        at += len(p)
    return True


def weight(parts):
    return sum(sum(c.isalpha() for c in p) for p in parts)


class Case:
    def __init__(self, snap, shas, cache, observation, summary, blob):
        self.s, self.o, self.summary, self.blob = snap, observation, summary, blob
        self.shas = shas
        self.n = snap.n
        self.file = np.array(snap.m_file, np.int32)
        self.parts = [cache.get(sha, f[1]) for sha, f in zip(shas, snap.files)]
        counts = np.bincount(self.file, minlength=len(snap.files))
        self.offset = np.concatenate([[0], np.cumsum(counts)])
        flags = np.fromiter((snap.m(i)[M_FLAGS] for i in range(self.n)), np.int32, self.n)
        self.flags = flags
        self.test = np.array([not production(f[0]) for f in snap.files], bool)[self.file]
        self.body = ((flags & F_ABSTRACT) == 0) & ((flags & F_FIELD) == 0) & ~self.test
        self.trees = {}
        self.calls_memo = {}

    def column(self, fill=0.0):
        return np.full(self.n, fill, np.float32)

    # ---------- observations ----------
    def frames(self):
        """(block, position in block, position among project frames, method, line, callee name) for project frames."""
        out = []
        for b, block in enumerate(self.o["blocks"][:12]):
            k, callee, owner = 0, None, ""
            for i, (cls, method, _, line) in enumerate(block["frames"][:80]):
                mid = self.s.find_frame(cls, method, line)
                if mid >= 0:
                    m = self.s.m(mid)
                    at = 0
                    if callee:
                        at = slices.align(m[M_CALLS], line, callee, owner)
                    else:
                        ty = block["exc"].split(".")[-1].split("$")[-1]
                        near = [t[2] for t in m[M_THROWS] if t[0].split(".")[-1] == ty]
                        if near:
                            at = min(near, key=lambda x: abs(x - line))
                    if not at and m[M_START] <= line <= m[M_END]:
                        at = line
                    out.append((b, i, k, mid, at, callee))
                    k += 1
                if not re.match(r"(access|lambda)\$", method):
                    callee, owner = method, re.split(r"[.$]", cls)[-1]
        return out

    def emitters(self):
        """Logging statements that can have produced the log lines: {method: (score, level, index, line)}."""
        logs, seen = [], set()
        for i, x in enumerate(self.o["logs"]):
            k = re.sub(r"\d+", "0", x["msg"])[:200]
            if k not in seen:
                seen.add(k)
                logs.append((i, x))
        logs = logs[:150]
        best = defaultdict(list)
        joined = "\n".join(x["msg"] for _, x in logs)
        simple = defaultdict(list)
        for j, (_, x) in enumerate(logs):
            if x["cls"]:
                simple[x["cls"]].append(j)
        if logs:
            for fi, (_, _, templates, _) in enumerate(self.parts):
                base = self.offset[fi]
                for local, level, parts, line in templates:
                    if max(parts, key=len) not in joined:
                        continue
                    w = weight(parts)
                    owner = self.s.files[fi][1][2][self.s.files[fi][1][3][local][0]][0].split("$")
                    for j, (i, x) in enumerate(logs):
                        same = x["cls"] in owner
                        if (w >= 10 or same and w >= 4) and matches(parts, x["msg"]):
                            score = w + (30 if same else 0) + (30 if same and x["line"] and abs(x["line"] - line) <= 3 else 0)
                            best[j].append((score, int(base + local), line))
        out = {}
        for j, xs in best.items():
            top = max(s for s, _, _ in xs)
            ties = {(m, line) for s, m, line in xs if s == top}
            for m, line in ties:
                v = (top / len({a for a, _ in ties}), logs[j][1]["level"], j, line)
                if m not in out or v[0] > out[m][0]:
                    out[m] = v
        self.log_classes = simple
        self.weak = {}
        for j, (_, x) in enumerate(logs):
            if j in best or not x["cls"]:
                continue
            sites = [(int(self.offset[fi] + a), line) for fi in self.by_simple(x["cls"]) for a, _, _, line in self.parts[fi][2]]
            if x["line"]:
                near = [(abs(line - x["line"]), m, line) for m, line in sites if abs(line - x["line"]) <= 12]
                if near:
                    _, m, line = min(near)
                    out.setdefault(m, (4, x["level"], j, line))
                    continue
            for m in {m for m, _ in sites}:
                self.weak[m] = max(self.weak.get(m, 0), (1 + x["level"]) / 5 / len({m for m, _ in sites}))
        return out

    def by_simple(self, name):
        """Files whose top-level class has this simple name."""
        if not hasattr(self, "simple_files"):
            self.simple_files = defaultdict(list)
            for i, (path, _) in enumerate(self.s.files):
                self.simple_files[path.rsplit("/", 1)[-1][:-5]].append(i)
        return self.simple_files.get(name, ())

    def throwers(self):
        """Throw statements that fit an observed exception: {method: score}."""
        seen = {}
        for ty, msg in self.o["headers"] + [(b["exc"], b["msg"]) for b in self.o["blocks"]]:
            if ty:
                seen.setdefault(ty.split(".")[-1].split("$")[-1], set()).add(msg)
        out, same_type = {}, defaultdict(list)
        for fi, (_, _, _, throws) in enumerate(self.parts):
            base = self.offset[fi]
            for local, ty, parts, line in throws:
                if ty in seen:
                    mid = int(base + local)
                    same_type[ty].append(mid)
                    if parts and weight(parts) >= 5 and any(matches(parts, m) for m in seen[ty]):
                        out[mid] = max(out.get(mid, 0), weight(parts))
        rare = {}
        for ty, ms in same_type.items():
            for m in set(ms):
                rare[m] = max(rare.get(m, 0), 1.0 / len(set(ms)))
        return out, rare

    # ---------- text ----------
    def index_text(self):
        self.docs = [np.concatenate([p[k][0] for p in self.parts]) if self.parts else np.zeros(0, np.int32) for k in (0, 1)]
        self.lens = [np.concatenate([p[k][1] for p in self.parts]) for k in (0, 1)]
        self.rows = [np.repeat(np.arange(self.n, dtype=np.int32), ln) for ln in self.lens]
        self.df = [np.bincount(d, minlength=VOCAB) for d in self.docs]

    def bm25(self, query, field=0):
        """query: {token: weight}. Binary term frequency, k1 = 1.2, b = 0.75."""
        out, by_file = self.column(), np.zeros(len(self.parts), np.float32)
        if not query:
            return out, by_file
        w = np.zeros(VOCAB, np.float32)
        df = self.df[field]
        for t, x in query.items():
            if df[t]:
                w[t] = x * np.log(1 + (self.n - df[t] + 0.5) / (df[t] + 0.5))
        hit = w[self.docs[field]] > 0
        rows, toks = self.rows[field][hit], self.docs[field][hit]
        ln = self.lens[field]
        norm = 2.2 / (1 + 1.2 * (0.25 + 0.75 * ln / max(ln.mean(), 1)))
        np.add.at(out, rows, w[toks])
        out *= norm.astype(np.float32)
        pairs = np.unique(self.file[rows].astype(np.int64) * VOCAB + toks)
        np.add.at(by_file, pairs // VOCAB, w[pairs % VOCAB])
        return out, by_file

    # ---------- graph ----------
    def matrices(self):
        s, n = self.s, self.n
        self.down = sp.csr_matrix((s.w, (s.src, s.dst)), shape=(n, n))
        self.up = self.down.T.tocsr()
        self.both = (self.down + self.up).tocsr()
        a, b, x = [], [], []
        for f, ws in s.writers.items():
            ws = sorted(set(ws))
            rs = set(s.readers.get(f, ()))
            if len(ws) <= 12 and len(rs) <= 60:
                for r in rs:
                    for m in ws:
                        if r != m:
                            a.append(r)
                            b.append(m)
                            x.append(1.0 / len(ws))
        self.data = sp.csr_matrix((np.array(x, np.float32), (np.array(a, np.int32), np.array(b, np.int32))), shape=(n, n))

    def distance(self, graph, seeds, depth):
        out = self.column(FAR)
        front = np.array(sorted(set(seeds)), np.int64)
        if not len(front):
            return out
        out[front] = 0
        for d in range(1, depth + 1):
            nxt = np.unique(np.concatenate([graph.indices[graph.indptr[i]:graph.indptr[i + 1]] for i in front]) if len(front) else front)
            nxt = nxt[out[nxt] == FAR] if len(nxt) else nxt
            if not len(nxt):
                break
            out[nxt] = d
            front = nxt
        return out

    def walk(self, graph, seeds, restart=0.25, steps=12):
        p0 = np.zeros(self.n, np.float32)
        for m, w in seeds.items():
            p0[m] += w
        if p0.sum() == 0:
            return p0
        p0 /= p0.sum()
        deg = np.asarray(graph.sum(1)).ravel()
        inv = np.where(deg > 0, 1 / np.maximum(deg, 1e-9), 0).astype(np.float32)
        t = graph.T.tocsr()
        p = p0.copy()
        for _ in range(steps):
            q = t @ (p * inv)
            p = (1 - restart) * q + restart * p0
            p += (1 - p.sum()) * p0
        return p.astype(np.float32)

    # ---------- dependencies of the observed lines ----------
    def method_node(self, mid):
        fi = self.s.m_file[mid]
        if fi not in self.trees:
            self.trees[fi] = slices.tree(self.blob(self.shas[fi]))
        m = self.s.m(mid)
        return slices.find_method(self.trees[fi], m[M_START], m[M_END])

    def calls(self, mid):
        if mid not in self.calls_memo:
            table = defaultdict(list)
            for call, ts in self.s.calls_of(mid):
                table[(call[0], call[2])].extend(ts)
            self.calls_memo[mid] = table
        return self.calls_memo[mid]

    def relate(self, mid, relations, cost, out):
        table, tid = self.calls(mid), self.s.m_type[mid]
        for relation, items in relations.items():
            for kind, name, line, depth in items:
                if kind == "call":
                    for t in table.get((name, line), ()):
                        put(out[relation], t, cost + depth)
                else:
                    f = self.s.access(tid, "", name)
                    k = self.s.field_ids.get(f) if f else None
                    ws = set(self.s.writers.get(k, ())) if k is not None else ()
                    for t in ws if len(ws) <= 25 else ():
                        if t != mid:
                            put(out[relation + "_field"], t, cost + depth + min(len(ws) / 25, 1))

    def order(self, mid, node, at, callee, cost, out, prefix):
        """Callees of one method sorted by what is known about their execution before the line."""
        table = self.calls(mid)
        for kind, calls in slices.execution_order(node, at).items():
            for name, line in calls:
                if name != callee or line != at:
                    for t in table.get((name, line), ()):
                        put(out[prefix + kind], t, cost)

    def rebuilt_stack(self, frames, emitters):
        """Callers above the places seen in the log or at the bottom of a stack, while the choice stays small: (method, line, callee, cost)."""
        start = [(mid, v[3], 0) for mid, v in sorted(emitters.items(), key=lambda x: (-x[1][1], -x[1][0]))[:10]]
        out, seen = [(m, line, None, 0) for m, line, _ in start], {m for m, _, _ in start} | {f[3] for f in frames}
        last = {}
        for f in frames:
            last[f[0]] = f[3]
        front = [(m, 0) for m, _, _ in start] + [(m, 0) for m in set(last.values())]
        for depth in range(1, 5):
            nxt = []
            for m, _ in front:
                callers = self.up.indices[self.up.indptr[m]:self.up.indptr[m + 1]]
                if len(callers) > 4:
                    continue
                name = self.s.m(m)[M_NAME]
                for c in callers:
                    c = int(c)
                    if c in seen:
                        continue
                    seen.add(c)
                    lines = [k[1] for k, ts in self.calls(c).items() if m in ts]
                    if lines:
                        out.append((c, min(lines), name, depth))
                        nxt.append((c, depth))
            front = nxt[:12]
        return out

    def dependencies(self, frames, emitters):
        out = defaultdict(dict)
        chains = defaultdict(list)
        for f in frames:
            chains[f[0]].append(f)
        done = set()
        for b in list(chains)[:5]:
            params = None
            for _, _, k, mid, at, callee in chains[b][:12]:
                if not at or (mid, at) in done:
                    params = None
                    continue
                done.add((mid, at))
                node = self.method_node(mid)
                if node is None:
                    params = None
                    continue
                arguments = None if k == 0 or params is None or not callee else (callee, params)
                relations, params = slices.slice_at(node, at, arguments)
                self.relate(mid, relations, k, out)
                for call, ts in self.s.calls_of(mid):
                    if call[0] != callee:
                        for t in ts:
                            put(out["before" if call[2] <= at else "after"], t, k)
                self.order(mid, node, at, callee, k, out, "")
        for mid, at, callee, k in self.rebuilt_stack(frames, emitters):
            node = self.method_node(mid)
            if node is not None:
                self.order(mid, node, at, callee, k, out, "up_")
        for name in ("sure", "maybe", "up_sure", "up_maybe"):
            wide = out[name + "2"]
            for m, c in list(out[name].items()):
                row = self.down.indices[self.down.indptr[m]:self.down.indptr[m + 1]]
                if len(row) <= 25:
                    for t in row:
                        if t not in out[name]:
                            put(wide, int(t), c + 1)
        logs = defaultdict(dict)
        for mid, (score, level, j, line) in sorted(emitters.items(), key=lambda x: (-x[1][1], -x[1][0]))[:15]:
            node = self.method_node(mid)
            if node is not None:
                relations, _ = slices.slice_at(node, line)
                self.relate(mid, relations, 0, logs)
        for name, d in logs.items():
            out["log_" + name] = d
        ext = {}
        for name in ("line", "data", "cond", "log_data", "log_cond"):
            for m, c in out.get(name, {}).items():
                put(ext, m, c)
        reach, front = dict(ext), dict(ext)
        for _ in range(2):
            nxt = {}
            for m, c in front.items():
                row = self.down.indices[self.down.indptr[m]:self.down.indptr[m + 1]]
                if len(row) <= 40:
                    for t in row:
                        if t not in reach:
                            put(nxt, int(t), c + 1)
            for m, c in nxt.items():
                put(reach, m, c)
            front = nxt
        out["deep"] = reach
        return out


F_DEPTH = {"g_any": 6, "g_down_stack": 4, "g_up_stack": 4, "g_down_log": 4, "g_up_log": 4, "g_data_out": 2, "g_data_in": 2}


def put(d, k, v):
    if v < d.get(k, 1e9):
        d[k] = v


def compute(case, history, similar, evolution=None):
    """Return (names, matrix over all methods, pool mask bits, info)."""
    s, o = case.s, case.o
    F = {}
    frames = case.frames()
    emitters = case.emitters()
    case.seen = (frames, emitters)
    throw_message, throw_type = case.throwers()
    observed = {f[3] for f in frames} | set(emitters)
    last_cause = max([b for b, x in enumerate(o["blocks"][:12]) if x["cause"]], default=0)

    # stack
    pos, root, cnt, blocks = case.column(99), case.column(99), case.column(), defaultdict(set)
    for b, i, k, mid, at, _ in frames:
        pos[mid] = min(pos[mid], k)
        cnt[mid] += 1
        blocks[mid].add(b)
        if b == last_cause:
            root[mid] = min(root[mid], k)
    F["f_stack_pos"], F["f_stack_root"], F["f_stack_count"] = pos, root, cnt
    F["f_stack_blocks"] = case.column()
    for m, bs in blocks.items():
        F["f_stack_blocks"][m] = len(bs)
    # logs and throws
    F["f_log_score"], F["f_log_level"], F["f_log_order"] = case.column(), case.column(-1), case.column(-1)
    for m, (score, level, j, _) in emitters.items():
        F["f_log_score"][m], F["f_log_level"][m], F["f_log_order"][m] = score, level, j
    F["f_throw_msg"], F["f_throw_type"] = case.column(), case.column()
    for m, v in throw_message.items():
        F["f_throw_msg"][m] = v
    for m, v in throw_type.items():
        F["f_throw_type"][m] = v
    # same class, file, package
    ftype = np.array(s.m_type, np.int32)
    by_type, by_file = {}, {}
    line_gap = case.column(9999)
    start = np.fromiter((s.m(i)[M_START] for i in range(case.n)), np.int32, case.n)
    end = np.fromiter((s.m(i)[M_END] for i in range(case.n)), np.int32, case.n)
    for _, _, k, mid, at, _ in frames:
        put(by_type, s.m_type[mid], k)
        put(by_file, s.m_file[mid], k)
    seen_lines = [(f[3], f[4]) for f in frames if f[4]] + [(m, v[3]) for m, v in emitters.items()]
    for mid, at in seen_lines[:60]:
        a, b = case.offset[s.m_file[mid]], case.offset[s.m_file[mid] + 1]
        gap = np.maximum(np.maximum(start[a:b] - at, at - end[a:b]), 0)
        line_gap[a:b] = np.minimum(line_gap[a:b], gap)
    lt, lf = {}, {}
    for m, v in emitters.items():
        put(lt, s.m_type[m], 5 - v[1])
        put(lf, s.m_file[m], 5 - v[1])
    spread = lambda d, key, size: np.array([d.get(i, 99) for i in range(size)], np.float32)[key]
    F["f_class_stack"] = spread(by_type, ftype, len(s.types))
    F["f_file_stack"] = spread(by_file, case.file, len(s.files))
    F["f_class_log"] = spread(lt, ftype, len(s.types))
    F["f_file_log"] = spread(lf, case.file, len(s.files))
    F["f_line_gap"] = line_gap
    simple = [s.type_facts(t)[0].split("$")[-1] for t in range(len(s.types))]
    top = [s.type_facts(t)[0].split("$")[0] for t in range(len(s.types))]
    said = {}
    for c, js in case.log_classes.items():
        said[c] = max(o["logs"][j]["level"] if j < len(o["logs"]) else 0 for j in js) + 1
    F["f_logger"] = np.array([max(said.get(a, 0), said.get(b, 0)) for a, b in zip(simple, top)], np.float32)[ftype]
    seen_text = " ".join([x["msg"] for x in o["logs"]] + [h[0] + " " + h[1] for h in o["headers"]] + [b["exc"] + " " + b["msg"] for b in o["blocks"]])
    said_words = set(re.findall(r"[A-Za-z_]\w{3,}", seen_text))
    F["f_class_said"] = np.array([float(x in said_words and len(x) > 4) for x in simple], np.float32)[ftype]
    F["f_name_said"] = np.fromiter((float(len(s.m(i)[M_NAME]) > 5 and s.m(i)[M_NAME] in said_words) for i in range(case.n)), np.float32, case.n)
    packs = [p.split(".") for p in s.packages]
    seen_packs = {tuple(packs[s.m_file[m]]) for m in observed}
    common = lambda a, b: sum(1 for _ in takewhile_equal(a, b))
    memo = {}
    vals = []
    for p in packs:
        t = tuple(p)
        if t not in memo:
            memo[t] = max((common(t, q) / max(len(t), len(q)) for q in seen_packs), default=0)
        vals.append(memo[t])
    F["f_package"] = np.array(vals, np.float32)[case.file]
    # text
    case.index_text()
    exc, log, frm = defaultdict(float), defaultdict(float), defaultdict(float)
    for ty, msg in o["headers"] + [(b["exc"], b["msg"]) for b in o["blocks"]]:
        for t in set(tokens(ty.split(".")[-1] + " " + msg)):
            exc[t] = 1.0
    for x in o["logs"]:
        for t in set(tokens(x["msg"])):
            log[t] = max(log[t], 1.0 if x["level"] >= 3 else 0.3)
    for b in o["blocks"]:
        for k, (cls, method, _, _) in enumerate(b["frames"][:30]):
            for t in set(tokens(cls.split(".")[-1].replace("$", " ") + " " + method)):
                frm[t] = max(frm[t], 1.0 / (1 + 0.2 * k))
    tst = defaultdict(float)
    for f in frames[:20]:
        if case.test[f[3]]:
            for t in s.m(f[3])[M_TOKENS]:
                tst[t] = 1.0
    txt, smm = defaultdict(float), defaultdict(float)
    for t in tokens(case.summary):
        txt[t] = smm[t] = 1.0
    for t in tokens(o["prose"][:6000]):
        txt[t] = max(txt[t], 0.5)
    text = {}
    for name, q in (("exc", exc), ("log", log), ("frames", frm), ("test", tst), ("text", txt), ("summary", smm)):
        a, fa = case.bm25(q, 0)
        b, _ = case.bm25(q, 1)
        pre = "t_" if name in ("text", "summary") else "f_"
        F[pre + "bm_" + name], F[pre + "bmname_" + name], F[pre + "bmfile_" + name] = a, b, fa[case.file]
        text[name] = a + b
    words_prose = set(re.findall(r"[A-Za-z_]\w{3,}", case.summary + " " + o["prose"]))
    F["t_class_said"] = np.array([float(x in words_prose and len(x) > 4) for x in simple], np.float32)[ftype]
    F["t_name_said"] = np.fromiter((float(len(s.m(i)[M_NAME]) > 5 and s.m(i)[M_NAME] in words_prose) for i in range(case.n)), np.float32, case.n)
    # method shape
    F["f_lines"] = (end - start + 1).astype(np.float32)
    F["f_calls"] = np.fromiter((len(s.m(i)[M_CALLS]) for i in range(case.n)), np.float32, case.n)
    F["f_params"] = np.fromiter((len(s.m(i)[M_PARAMS]) for i in range(case.n)), np.float32, case.n)
    F["f_throws"] = np.fromiter((len(s.m(i)[M_THROWS]) for i in range(case.n)), np.float32, case.n)
    F["f_logs"] = np.fromiter((len(s.m(i)[M_LOGS]) for i in range(case.n)), np.float32, case.n)
    for name, bit in (("ctor", F_CTOR), ("static", F_STATIC), ("public", F_PUBLIC), ("catch", F_CATCH), ("null", F_NULLRET), ("sync", F_SYNC)):
        F["f_is_" + name] = ((case.flags & bit) > 0).astype(np.float32)
    nm = [s.m(i)[M_NAME] for i in range(case.n)]
    F["f_is_getter"] = np.fromiter((float(bool(re.match(r"(get|is|has)[A-Z]", x))) for x in nm), np.float32, case.n)
    F["f_is_setter"] = np.fromiter((float(bool(re.match(r"(set|add|put|init|register)[A-Z]", x))) for x in nm), np.float32, case.n)
    F["f_is_object"] = np.fromiter((float(x in ("toString", "equals", "hashCode", "compareTo", "close", "run", "main")) for x in nm), np.float32, case.n)
    # history and earlier bugs
    paths = [f[0] for f in s.files]
    h = np.array([history(p) for p in paths], np.float32).reshape(len(paths), -1)
    seen_files = {paths[s.m_file[m]] for m in observed}
    for i, name in enumerate(("changes", "changes_year", "fixes", "fixes_year", "age")):
        F["f_hist_" + name] = h[:, i][case.file]
    co = history.together(seen_files)
    F["f_hist_together"] = np.array([co.get(p, 0) for p in paths], np.float32)[case.file]
    sim = similar(exc, log, frm)
    F["f_past_bugs"] = np.array([sim.get(p, 0) for p in paths], np.float32)[case.file]
    simt = similar(exc, log, frm, txt)
    F["t_past_bugs"] = np.array([simt.get(p, 0) for p in paths], np.float32)[case.file]
    # case level
    kinds = " ".join(h_[0] for h_ in o["headers"]) + " " + " ".join(b["exc"] for b in o["blocks"])
    kind = next((i for i, k in enumerate(EXC_KINDS) if re.search(k, kinds)), len(EXC_KINDS))
    for name, v in (("c_exc", kind), ("c_frames", len({f[3] for f in frames})), ("c_emitters", len(emitters)), ("c_logs", len(o["logs"])),
                    ("c_blocks", len(o["blocks"])), ("c_methods", np.log1p(case.n))):
        F[name] = case.column(v)

    # ---------- graph ----------
    case.matrices()
    stack_seeds = {}
    for _, _, k, mid, _, _ in frames:
        stack_seeds[mid] = max(stack_seeds.get(mid, 0), 1.0 / (1 + k))
    log_seeds = {m: (1 + v[1]) * min(v[0], 60) / 60 for m, v in emitters.items()}
    seeds = dict(log_seeds)
    for m, v in stack_seeds.items():
        seeds[m] = max(seeds.get(m, 0), 3 * v)
    weak = dict(case.weak)
    for m, v in throw_message.items():
        weak[m] = max(weak.get(m, 0), min(v, 40) / 40)
    if sum(weak.values()):
        for m, v in weak.items():
            seeds[m] = max(seeds.get(m, 0), (0.5 if seeds else 1.0) * v)
    tops = {f[3] for f in frames if f[2] == 0}
    bottoms = {}
    for f in frames:
        bottoms[f[0]] = f[3]
    st = [f[3] for f in frames]
    F["g_down_stack"], F["g_up_stack"] = case.distance(case.down, st, 4), case.distance(case.up, st, 4)
    F["g_down_top"], F["g_up_top"] = case.distance(case.down, tops, 4), case.distance(case.up, tops, 4)
    F["g_down_log"], F["g_up_log"] = case.distance(case.down, emitters, 4), case.distance(case.up, emitters, 4)
    F["g_up_throw"] = case.distance(case.up, throw_message, 3)
    F["g_any"] = case.distance(case.both, observed, 6)
    F["g_weak"] = case.distance(case.both, weak, 3)
    F["g_data_out"] = case.distance(case.data, observed, 2)
    F["g_data_in"] = case.distance(case.data.T.tocsr(), observed, 2)
    a = case.distance(case.down, set(bottoms.values()) | set(emitters), 6)
    b = case.distance(case.up, tops | set(emitters), 6)
    F["g_between"] = np.where((a < FAR) & (b < FAR), a + b, 2 * FAR).astype(np.float32)
    mixed = (case.both + case.data + case.data.T).tocsr()
    for name, g, sd in (("rwr_any", case.both, seeds), ("rwr_down", case.down, seeds), ("rwr_up", case.up, seeds), ("rwr_data", mixed, seeds),
                        ("rwr_stack", case.both, stack_seeds), ("rwr_log", case.both, log_seeds), ("rwr_weak", case.both, weak)):
        F["g_" + name] = np.log10(case.walk(g, sd) + 1e-9).astype(np.float32)
    F["g_in"] = np.log1p(np.diff(case.up.indptr)).astype(np.float32)
    F["g_out"] = np.log1p(np.diff(case.down.indptr)).astype(np.float32)
    if evolution:
        F.update(evolved(case, evolution, frames, seeds))
    ob = np.zeros(case.n, np.float32)
    ob[list(observed)] = 1
    pat = lambda g: sp.csr_matrix((np.ones_like(g.data), g.indices, g.indptr), shape=g.shape)
    down1, up1 = pat(case.down), pat(case.up)
    F["g_callers_seen"], F["g_callees_seen"] = (up1 @ ob).astype(np.float32), (down1 @ ob).astype(np.float32)
    inv = lambda g: 1.0 / np.maximum(np.diff(g.indptr), 1)
    F["g_narrow_down"] = maxprod(case.up, ob * inv(case.down))
    F["g_narrow_up"] = maxprod(case.down, ob * inv(case.up))
    for name in ("exc", "log"):
        F["g_near_" + name] = np.maximum(maxprod(case.down, text[name]), maxprod(case.up, text[name]))
    dep = case.dependencies(frames, emitters)
    dep["up_path"] = {m: k for m, _, _, k in case.rebuilt_stack(frames, emitters) if k}
    for name in ("line", "data", "data_field", "cond", "cond_field", "before", "after", "log_data", "log_data_field", "log_cond",
                 "log_cond_field", "deep", "sure", "maybe", "never", "later", "sure2", "maybe2", "up_sure", "up_maybe", "up_never", "up_later",
                 "up_sure2", "up_maybe2", "up_path"):
        c = case.column(30)
        for m, v in dep.get(name, {}).items():
            c[m] = v
        F["g_dep_" + name] = c
    over = case.column()
    for m in list(observed)[:80]:
        for t in s.overrides(m):
            over[t] = max(over[t], 2)
        me = s.m(m)
        for sup in s._supers(s.m_type[m]):
            for t in s.lookup(sup, me[M_NAME], len(me[M_PARAMS])):
                over[t] = max(over[t], 3)
                for x in s.overrides(t):
                    over[x] = max(over[x], 1)
    F["g_override"] = over

    # ---------- candidate pool ----------
    bits = np.zeros(case.n, np.int32)
    ok = case.body

    def add(mask, bit):
        bits[mask & ok] |= bit

    def best(score, k, bit):
        x = np.where(ok, score, 0)
        k = min(k, int((x > 0).sum()))
        if k:
            bits[np.argpartition(-x, k - 1)[:k]] |= bit
    add(ob > 0, 1)
    add((F["f_file_stack"] < 99) | (F["f_file_log"] < 99), 1)
    add((F["f_logger"] > 0) | (F["f_throw_msg"] > 0) | (F["f_throw_type"] > 0.02), 1)
    for name, k in (("exc", 200), ("log", 200), ("frames", 200), ("test", 200)):
        best(text[name], k, 1)
    best(F["f_past_bugs"] * (1 + text["exc"] + text["log"] + text["frames"]), 200, 1)
    best(F["f_hist_together"] * (1 + text["exc"] + text["log"] + text["frames"]), 100, 1)
    best(text["text"], 300, 4)
    add((F["g_dep_line"] < 30) | (F["g_dep_data"] < 30) | (F["g_dep_cond"] < 30) | (F["g_dep_data_field"] < 30) | (F["g_dep_cond_field"] < 30)
        | (F["g_dep_sure"] < 30) | (F["g_dep_maybe"] < 30) | (F["g_dep_up_path"] < 30) | (F["g_dep_up_sure"] < 30) | (F["g_dep_up_maybe"] < 30)
        | (F["g_dep_log_data"] < 30) | (F["g_dep_log_cond"] < 30) | (F["g_dep_log_data_field"] < 30) | (F["g_dep_log_cond_field"] < 30), 2)
    best(np.where(F["g_any"] <= 1, 10 + F["g_rwr_any"], 0), 600, 2)
    best(F["g_rwr_any"] + 9.0, 600, 2)
    best(F["g_rwr_data"] + 9.0, 500, 2)
    best(np.where(F["g_dep_deep"] < 30, 31 - F["g_dep_deep"], 0), 300, 2)
    if evolution:
        for name in ("e_walk", "e_direct", "e_fixes", "e_cases"):
            best(F[name], 300, 8)
    names = list(F)
    count = lambda mask: int((mask & ok).sum())
    sizes = {f"{g}<={d}": count(F[g] <= d) for g in ("g_any", "g_down_stack", "g_up_stack", "g_down_log", "g_up_log", "g_data_out", "g_data_in")
             for d in (1, 2, 3, 4, 6) if d <= F_DEPTH[g]}
    sizes["g_between"] = count(F["g_between"] < 2 * FAR)
    sizes["file"] = count((F["f_file_stack"] < 99) | (F["f_file_log"] < 99))
    for name in dep:
        sizes["g_dep_" + name] = count(F["g_dep_" + name] < 30) if "g_dep_" + name in F else 0
    info = {"sizes": sizes, "methods": int(ok.sum()), "files": len(s.files), "frames": len(frames), "frames_total": sum(len(b["frames"]) for b in o["blocks"]),
            "frame_methods": len({f[3] for f in frames}), "emitters": len(emitters), "logs": len(o["logs"]), "blocks": len(o["blocks"]),
            "throwers": len(throw_message), "test_frames": sum(bool(case.test[f[3]]) for f in frames), "weak": len(weak), "exc": kind, "pool": int((bits > 0).sum())}
    return names, F, bits, info, observed


def evolved(case, view, frames, seeds):
    """History of single methods (m_) and links through earlier changes and earlier bugs to the observed methods (e_)."""
    s, ids = case.s, view.h.ids
    top = [path.rsplit("/", 1)[-1][:-5] for path, _ in s.files]
    own = np.fromiter((ids.get((top[s.m_file[i]], s.m(i)[M_NAME]), -1) for i in range(case.n)), np.int64, case.n)
    take = lambda v: np.where(own >= 0, np.asarray(v)[np.maximum(own, 0)], 0).astype(np.float32)
    F = {}
    for name, v in zip(("changes", "fixes", "year", "age"), view.churn()):
        F["m_" + name] = take(v)
    F["m_age"][own < 0] = 5000
    start = defaultdict(float)
    for m, w in seeds.items():
        if own[m] >= 0:
            start[int(own[m])] += w
    for name, v in zip(("direct", "fixes", "strongest", "walk"), view.together(start)):
        F["e_" + name] = take(v)
    places = {ids[p] for p in {(top[s.m_file[f[3]]], s.m(f[3])[M_NAME]) for f in frames} if p in ids}
    past = view.cases(places)
    v = np.zeros(view.h.n + 1, np.float32)
    for k, x in past.items():
        v[k] = x
    F["e_cases"] = take(v)
    return F


def takewhile_equal(a, b):
    for x, y in zip(a, b):
        if x != y:
            return
        yield x


def maxprod(graph, v):
    """For each row the largest v over its neighbours."""
    out = np.zeros(graph.shape[0], np.float32)
    rows = np.repeat(np.arange(graph.shape[0]), np.diff(graph.indptr))
    np.maximum.at(out, rows, v[graph.indices].astype(np.float32))
    return out
