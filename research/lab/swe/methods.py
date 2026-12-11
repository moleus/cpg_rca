"""Ranking methods. Nothing here reads the gold patch: inputs are the issue text and the repository index.
`rank_instance` is a generator of (level, method, keys); keys is a list of float arrays over the
candidates (most significant first, higher is better). Ties are kept and scored tie-aware."""
import keyword
import math
import re

import numpy as np
import scipy.sparse as sp

from .index import RepoIndex

STOP = set("""a about above after again all also am an and any are as at be because been before being below between both but by
can could did do does doing down during each few for from further had has have having he her here hers him his how i if in into is it its
just me more most my no nor not now of off on once only or other our out over own same she should so some such than that the their then
there these they this those through to too under until up very was we were what when where which while who why will with would you your
issue bug error problem expected actual using use used get gets got set like one two see following example code run running work works
working does doesnt dont cant wont isnt""".split()) | set(keyword.kwlist)
GENERIC_SYMS = STOP | {"self", "cls", "none", "true", "false", "object", "str", "int", "float", "list", "dict", "set", "tuple",
                       "print", "len", "type", "isinstance", "range", "Exception", "ValueError", "TypeError", "KeyError",
                       "AttributeError", "RuntimeError", "ImportError", "NotImplementedError", "IndexError", "traceback",
                       "File", "line", "module", "main", "stdout", "stderr", "python", "pip", "import", "test", "tests"}

FRAME = re.compile(r'File "([^"]+)", line (\d+)(?:, in (\S+))?')
FRAME2 = re.compile(r"([\w./\\-]+\.py):(\d+)(?:: in (\w+)|:)")
PATHTOK = re.compile(r"[A-Za-z0-9_./\\-]+\.py\b")
DOTTED = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+")
BACKTICK = re.compile(r"`+([^`\n]+)`+")
SNAKE = re.compile(r"\b[A-Za-z]\w*_\w*\b|\b_\w+\b")
CAMELW = re.compile(r"\b[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]*)+\b")
CALLNAME = re.compile(r"\b([A-Za-z_]\w*)\(")
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def parse_issue(text):
    """Features of the issue text: path tokens, dotted names, symbol identifiers, traceback frames."""
    frames = [(m.group(1), m.group(3)) for m in FRAME.finditer(text)]
    frames += [(m.group(1), m.group(3)) for m in FRAME2.finditer(text)]
    has_tb = ("Traceback (most recent call last)" in text) or bool(FRAME.search(text))
    paths = {m.group(0).replace("\\", "/").lstrip("./") for m in PATHTOK.finditer(text)}
    dotted = set(DOTTED.findall(text))
    syms = set()
    for m in BACKTICK.finditer(text):
        syms.update(IDENT.findall(m.group(1)))
    syms.update(SNAKE.findall(text))
    syms.update(CAMELW.findall(text))
    syms.update(CALLNAME.findall(text))
    for d in dotted:
        if not d.endswith(".py"):
            syms.update(d.split(".")[-2:])
    for _, fn in frames:
        if fn and fn != "<module>":
            syms.add(fn)
    syms = {s for s in syms if len(s) >= 3 and s not in GENERIC_SYMS and s.lower() not in GENERIC_SYMS}
    return {"frames": frames, "has_tb": has_tb, "paths": paths, "dotted": dotted, "syms": syms,
            "words": set(IDENT.findall(text))}


def rank_avg(scores):
    """Average ranks (1 = best), ties share the mean rank."""
    n = len(scores)
    u, inv, cnt = np.unique(-scores, return_inverse=True, return_counts=True)
    starts = np.cumsum(cnt) - cnt + 1
    avg = starts + (cnt - 1) / 2.0
    return avg[inv]


def frame_files(idx, frames):
    """Map traceback frames to repository files; returns ordered list of (file, funcname)."""
    out = []
    for p, fn in frames:
        comps = p.replace("\\", "/").strip("/").split("/")
        for s in range(len(comps)):
            suf = "/".join(comps[s:])
            hit = idx.suffix.get(suf)
            if hit and (len(comps) - s >= 2 or len(comps) == 1):
                if len(hit) == 1:
                    out.append((hit[0], fn))
                break
    return out


def path_scores(idx, feat):
    sc = np.zeros(idx.F)
    for p in feat["paths"]:
        comps = p.split("/")
        for s in range(len(comps)):
            hit = idx.suffix.get("/".join(comps[s:]))
            if hit:
                tier = 3.0 if len(comps) - s >= 2 else 1.0
                for i in hit:
                    if idx.paths[i].endswith("__init__.py") and tier == 1.0:
                        continue
                    sc[i] = max(sc[i], tier)
                break
    for d in feat["dotted"]:
        parts = d.split(".")
        for L in range(len(parts), 1, -1):
            f = idx.mod2file.get(".".join(parts[:L]))
            if f is not None:
                sc[f] = max(sc[f], 3.0)
                break
    for f, _ in frame_files(idx, feat["frames"]):
        sc[f] = max(sc[f], 3.0)
    return sc


def symbol_scores(idx, feat):
    """File and function scores from identifiers of the issue matched to definition names."""
    F = idx.F
    fsc = np.zeros(F)
    nsc = np.zeros(idx.M)
    for s in feat["syms"]:
        files = idx.name_files.get(s)
        if not files:
            continue
        idf = math.log((F + 1.0) / (1.0 + len(files)))
        if idf <= 0:
            continue
        for f in files:
            fsc[f] += idf
        for g in idx.name_nodes[s]:
            nsc[g] += idf
            c = idx.nparent[g]
            if c >= 0 and idx.nkind[c] == 2 and idx.nname[c] in feat["syms"]:
                nsc[g] += 0.5 * math.log((F + 1.0) / (1.0 + len(idx.name_files[idx.nname[c]])))
    return fsc, nsc


def bm25(rows, cols, data, dl, N, V, qcols, qw, k1=1.2, b=0.75):
    df = np.bincount(cols, minlength=V)
    idf = np.log(1.0 + (N - df + 0.5) / (df + 0.5))
    qvec = np.zeros(V)
    qvec[qcols] = qw * idf[qcols]
    sel = qvec[cols] != 0
    r = rows[sel]
    tf = data[sel].astype(np.float64)
    avg = max(dl.mean(), 1.0)
    w = tf * (k1 + 1) / (tf + k1 * (1 - b + b * dl[r] / avg))
    return np.bincount(r, weights=w * qvec[cols[sel]], minlength=N)


def query_vec(vocab, text):
    from collections import Counter
    c = Counter()
    for ident, n in Counter(IDENT.findall(text)).items():
        for i in vocab.ident_ids(ident):
            c[i] += n
    inv = None
    cols, w = [], []
    stopids = {vocab.ids[s] for s in STOP if s in vocab.ids}
    for i, n in c.items():
        if i in stopids:
            continue
        cols.append(i)
        w.append(1 + math.log(n))
    return np.array(cols, np.int64), np.array(w)


def assemble(idx):
    """Sparse count matrices for files and functions (COO arrays)."""
    F = idx.F
    fr, fc, fd, fl = [], [], [], np.zeros(F)
    for i, s in enumerate(idx.S):
        c, d, ln = s["file_tok"]
        fr.append(np.full(len(c), i, np.int64))
        fc.append(c)
        fd.append(d)
        fl[i] = ln
    file_m = (np.concatenate(fr), np.concatenate(fc).astype(np.int64), np.concatenate(fd), fl)
    gr, gc, gd, gl, gnode = [], [], [], [], []
    base = 0
    for i, s in enumerate(idx.S):
        ft = s["fn_tok"]
        if ft is None:
            continue
        r, c, d, ln, k = ft
        gr.append(r.astype(np.int64) + base)
        gc.append(c)
        gd.append(d)
        gl.append(ln)
        o = int(idx.off[i])
        gnode.extend(o + li for li, n in enumerate(s["nodes"]) if n["k"] == "f")
        base += k
    if base == 0:
        return file_m, None
    fn_m = (np.concatenate(gr), np.concatenate(gc).astype(np.int64), np.concatenate(gd), np.concatenate(gl).astype(np.float64), base)
    return file_m, (fn_m, np.array(gnode, np.int64))


def rrf(score_list, k=60):
    tot = 0
    for s in score_list:
        tot = tot + 1.0 / (k + rank_avg(s))
    return tot


# ---------------- graph helpers
def adj(n, src, dst, w, mode):
    if mode == "dir":
        return sp.csr_matrix((w, (src, dst)), shape=(n, n))
    if mode == "rev":
        return sp.csr_matrix((w, (dst, src)), shape=(n, n))
    return sp.csr_matrix((np.concatenate([w, w]), (np.concatenate([src, dst]), np.concatenate([dst, src]))), shape=(n, n))


def ppr(A, p, d, iters=60):
    n = A.shape[0]
    out = np.asarray(A.sum(1)).ravel()
    inv = np.where(out > 0, 1.0 / np.maximum(out, 1e-12), 0.0)
    PT = (sp.diags(inv) @ A).T.tocsr()
    dang = out == 0
    x = p.copy()
    for _ in range(iters):
        xn = d * (PT @ x + x[dang].sum() * p) + (1 - d) * p
        if np.abs(xn - x).sum() < 1e-10:
            x = xn
            break
        x = xn
    return x


def rewire(src, dst, seed, factor=3):
    rng = np.random.default_rng(seed)
    E = len(src)
    s = src.tolist()
    t = dst.tolist()
    es = set(zip(s, t))
    pairs = rng.integers(0, E, size=(E * factor, 2)).tolist() if E > 1 else []
    for i, j in pairs:
        u, v, x, y = s[i], t[i], s[j], t[j]
        if u == x or v == y or u == y or x == v:
            continue
        if (u, y) in es or (x, v) in es:
            continue
        es.discard((u, v))
        es.discard((x, y))
        es.add((u, y))
        es.add((x, v))
        t[i] = y
        t[j] = v
    return src, np.array(t, np.int64)


def graph_variants(n, edges, cand, seedF, seedE, fusedn, fused_key, only_dir=False, seedB=None, bmn=None, bm_key=None):
    """Yield (name, keys) for all graph variants on one graph. `cand` is the candidate node index array;
    seed vectors, `fusedn` and `bmn` are over all n graph nodes (zero outside candidates).
    Seed sets: F = top fused_text, E = explicit mentions, B = top bm25_text."""
    src, dst, w = edges
    Au = adj(n, src, dst, w, "und")
    Ad = adj(n, src, dst, w, "dir")
    Ab = Au.copy()
    Ab.data[:] = 1.0
    deg = np.asarray(Ab.sum(1)).ravel()
    invdeg = np.where(deg > 0, 1.0 / np.maximum(deg, 1), 0.0)
    Abd = adj(n, src, dst, np.ones_like(w), "dir")
    outdeg = np.asarray(Abd.sum(1)).ravel()
    inv_out = np.where(outdeg > 0, 1.0 / np.maximum(outdeg, 1), 0.0)
    seeds = {"F": seedF, "E": seedE}
    if seedB is not None:
        seeds["B"] = seedB
    base_n = {"F": fusedn, "E": fusedn, "B": bmn}
    tie = {"F": fused_key, "E": fused_key, "B": bm_key}

    def fin(x):
        return np.round(x[cand], 12)

    for sname, sv in seeds.items():
        if sv is None or sv.sum() <= 0:
            continue
        p = sv / sv.sum()
        for mode, A in (("und", Au), ("dir", Ad)):
            if only_dir and mode == "und":
                continue
            for d, dn in ((0.85, "85"), (0.5, "50")):
                x = ppr(A, p, d)
                yield f"g_ppr_{mode}_d{dn}_{sname}", [fin(x / max(x.sum(), 1e-300)), tie[sname]]
                if mode == "und" and dn == "85" and not only_dir:
                    base = bm_key if sname == "B" else fused_key
                    yield f"g_rrfppr_und_d85_{sname}", [rrf([base, fin(x)])]
        if only_dir:
            continue
        # neighbours: seed tier, 1-hop, 2-hop
        k = 5 if sname in ("F", "B") else 10
        top = np.argsort(-sv)[:k]
        s0 = np.zeros(n)
        s0[top] = sv[top]
        n1 = Au.T @ s0
        n2 = Au.T @ ((n1 > 0).astype(float) * np.maximum(n1, 1e-300))
        tier = np.where(s0 > 0, 3, np.where(n1 > 0, 2, np.where(n2 > 0, 1, 0))).astype(float)
        score = np.where(s0 > 0, s0, np.where(n1 > 0, n1, n2))
        yield f"g_nbr_{sname}", [tier[cand], np.round(score[cand], 12), tie[sname]]
        if sname == "E":
            # scope: restrict to the neighbourhood of explicit mentions, order inside by a text score
            reach1 = (sv > 0).astype(float)
            reach1 = ((Ab @ reach1) > 0).astype(float) + reach1
            reach1 = (reach1 > 0).astype(float)
            reach2 = ((Ab @ reach1) > 0).astype(float) + reach1
            reach2 = (reach2 > 0).astype(float)
            for h, r in ((1, reach1), (2, reach2)):
                yield f"g_scope{h}_E_bm", [r[cand], bm_key]
                yield f"g_scope{h}_E_fu", [r[cand], fused_key]
    # rerank
    for sname, sv in seeds.items():
        if sv is None or sv.sum() <= 0:
            continue
        lams = (0.25, 0.5, 1.0, 2.0) if sname in ("F", "B") else (0.5,)
        mean_und = (Ab @ sv) * invdeg
        for lam in (() if only_dir else lams):
            yield f"g_rerank_und_l{str(lam).replace('.', '')}_{sname}", [base_n[sname][cand] + lam * mean_und[cand]]
        if sname in ("F", "B"):
            mean_out = (Abd @ sv) * inv_out
            yield f"g_rerank_out_l05_{sname}", [base_n[sname][cand] + 0.5 * mean_out[cand]]


def oracle_hops(n, edges, seed_nodes, gold_nodes):
    """Fraction of gold nodes within 0, 1, 2 undirected hops of the seed nodes, plus 'any gold' flags."""
    src, dst, w = edges
    Ab = adj(n, src, dst, np.ones_like(w), "und")
    reach = np.zeros(n)
    reach[list(seed_nodes)] = 1
    res = []
    cur = reach
    for h in range(3):
        if h > 0:
            cur = ((Ab @ cur) > 0).astype(float) + cur
        hit = [bool(cur[g] > 0) for g in gold_nodes]
        res.append((float(np.mean(hit)), bool(any(hit))))
    return res
