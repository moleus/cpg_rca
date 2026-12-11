"""Ranking methods. Nothing in this module reads labels. Every method returns a float score
vector over all functions of the index (higher is better; equal scores are ties)."""
import math
import re
from collections import Counter, defaultdict

import numpy as np
import scipy.sparse as sp

from .astindex import tokenize, tokenize_ident

LAMBDA = 0.5
RRF_K = 60
RRF_TOP = 100
PPR_ALPHA = 0.85
PPR_ITERS = 30
FALLBACK_TOP = 5


# ---------- text signals ----------
class Bm25:
    def __init__(self, idx, k1=1.2, b=0.75):
        N = idx.N
        self.N = N
        post = defaultdict(lambda: ([], []))
        dl = np.zeros(N)
        for r in idx.funcs:
            c = Counter(r['toks'])
            dl[r['fid']] = sum(c.values())
            for t, f in c.items():
                d, tf = post[t]
                d.append(r['fid'])
                tf.append(f)
        self.avg = max(dl.mean(), 1.0)
        self.dl = dl
        self.k1, self.b = k1, b
        self.post = {t: (np.array(d, dtype=np.int64), np.array(tf, dtype=np.float64)) for t, (d, tf) in post.items()}
        self.norm = k1 * (1 - b + b * dl / self.avg)

    def score(self, text):
        s = np.zeros(self.N)
        for t in set(tokenize(text)):
            p = self.post.get(t)
            if p is None:
                continue
            d, tf = p
            df = len(d)
            idf = math.log(1 + (self.N - df + 0.5) / (df + 0.5))
            s[d] += idf * tf * (self.k1 + 1) / (tf + self.norm[d])
        return s


_SYMBOL = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')


def symbol_scores(idx, text):
    N = idx.N
    s = np.zeros(N)
    toks = set(_SYMBOL.findall(text))
    by_short = idx.by_short
    cls_idx = getattr(idx, '_cls_idx', None)
    if cls_idx is None:
        cls_idx = defaultdict(list)
        for r in idx.funcs:
            if r['cls']:
                cls_idx[r['cls'].split('.')[-1]].append(r['fid'])
        idx._cls_idx = cls_idx
    for t in toks:
        if len(t) < 4 and '_' not in t:
            continue
        c = by_short.get(t)
        if c:
            w = math.log(1 + N / len(c))
            for f in c:
                s[f] += w
        c2 = cls_idx.get(t)
        if c2:
            w = 0.5 * math.log(1 + N / len(c2))
            for f in c2:
                s[f] += w
    return s


def avg_ranks_top(scores, top):
    """Average (tie-aware) ranks for the best `top` items with positive score. Returns {index: rank}."""
    pos = np.flatnonzero(scores > 0)
    if len(pos) == 0:
        return {}
    order = pos[np.argsort(-scores[pos], kind='stable')]
    out = {}
    i, n = 0, len(order)
    while i < n and i < top:
        j = i
        v = scores[order[i]]
        while j < n and scores[order[j]] == v:
            j += 1
        avg = (i + 1 + j) / 2.0
        for k in range(i, j):
            out[int(order[k])] = avg
        i = j
    return out


def rrf(score_list, N):
    s = np.zeros(N)
    for sc in score_list:
        for i, r in avg_ranks_top(sc, RRF_TOP).items():
            s[i] += 1.0 / (RRF_K + r)
    return s


# ---------- graph ----------
class Graph:
    def __init__(self, N, edges):
        self.N = N
        self.edges = edges
        e = edges
        if len(e):
            A = sp.csr_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(N, N))
        else:
            A = sp.csr_matrix((N, N))
        self.A = A                       # caller -> callee
        self.AT = A.T.tocsr()
        U = ((A + A.T) > 0).astype(np.float64).tocsr()
        U.setdiag(0)
        U.eliminate_zeros()
        self.U = U
        self.deg = np.asarray(U.sum(axis=1)).ravel()
        self._P = {}

    def trans(self, kind):
        """Column-stochastic transition: mass of a node is spread along its outgoing edges."""
        if kind in self._P:
            return self._P[kind]
        M = {'u': self.U, 'd': self.A, 'r': self.A.T}[kind].tocsr().astype(np.float64)
        out = np.asarray(M.sum(axis=1)).ravel()
        inv = np.where(out > 0, 1.0 / np.maximum(out, 1), 0.0)
        P = (sp.diags(inv) @ M).T.tocsr()
        self._P[kind] = P
        return P

    def ppr(self, seed, kind):
        tot = seed.sum()
        if tot <= 0:
            return np.zeros(self.N)
        p = seed / tot
        P = self.trans(kind)
        r = p.copy()
        for _ in range(PPR_ITERS):
            r = (1 - PPR_ALPHA) * p + PPR_ALPHA * (P @ r)
            lost = 1.0 - r.sum()
            if lost > 1e-12:
                r += PPR_ALPHA * 0 + lost * p
        return r

    def neighbours(self, v, kind):
        if kind == 'u':
            M = self.U
        elif kind == 'callees':
            M = self.A
        else:
            M = self.AT
        return M.indices[M.indptr[v]:M.indptr[v + 1]]

    def hops(self, seeds, kind, depth):
        """Distance (<= depth) from the seed set, -1 where farther."""
        dist = np.full(self.N, -1, dtype=np.int32)
        front = list(dict.fromkeys(int(x) for x in seeds))
        for v in front:
            dist[v] = 0
        for d in range(1, depth + 1):
            nxt = []
            for v in front:
                for u in self.neighbours(v, kind):
                    if dist[u] < 0:
                        dist[u] = d
                        nxt.append(int(u))
            front = nxt
        return dist

    def callers_callees_score(self, seeds_w, kind):
        """score = max over seeds of seed_weight / (1 + hops), hops <= 2 along `kind`."""
        s = np.zeros(self.N)
        for v, w in seeds_w:
            s[v] = max(s[v], w)
            front = [v]
            seen = {v}
            for d in (1, 2):
                nxt = []
                for x in front:
                    for u in self.neighbours(x, kind):
                        u = int(u)
                        if u not in seen:
                            seen.add(u)
                            nxt.append(u)
                            s[u] = max(s[u], w / (1.0 + d))
                front = nxt
        return s

    def between(self, ordered, maxd=3):
        """Functions on shortest call paths between consecutive symptom functions (either direction)."""
        s = np.zeros(self.N)
        for v in ordered:
            s[v] += 0.01
        for a, b in zip(ordered, ordered[1:]):
            if a == b:
                continue
            da = self.hops([a], 'u', maxd)
            if da[b] < 0:
                continue
            db = self.hops([b], 'u', maxd)
            L = da[b]
            on = (da >= 0) & (db >= 0) & (da + db == L)
            s[on] += 1.0
        return s


def rewire(edges, seed, n_swap_factor=5):
    rng = np.random.default_rng(seed)
    E = len(edges)
    if E < 4:
        return edges.copy()
    src = edges[:, 0].copy()
    dst = edges[:, 1].copy()
    present = set(zip(src.tolist(), dst.tolist()))
    k = rng.integers(0, E, size=(n_swap_factor * E, 2))
    for i, j in k.tolist():
        if i == j:
            continue
        a, b, c, d = src[i], dst[i], src[j], dst[j]
        if a == d or c == b or (a, d) in present or (c, b) in present:
            continue
        present.discard((a, b))
        present.discard((c, d))
        present.add((a, d))
        present.add((c, b))
        dst[i], dst[j] = d, b
    return np.stack([src, dst], axis=1)


def relabel(edges, N, seed):
    perm = np.random.default_rng(seed).permutation(N)
    return perm[edges]


# ---------- per-case driver ----------
def structure_scores(idx, frame_fids, site_w):
    N = idx.N
    fo = np.zeros(N)
    for pos, f in enumerate(frame_fids):
        fo[f] = 1.0 / (1 + pos)
    ls = np.zeros(N)
    for f, w in site_w.items():
        ls[f] = w
    return fo, ls


def run_conditions(idx, graph, bm25, texts, frame_fids, site_w, controls=True):
    """texts: {condition: (query_text, use_structure)}. Yields (condition, method, scores, meta)."""
    N = idx.N
    fo_all, ls_all = structure_scores(idx, frame_fids, site_w)
    pop = graph.deg.astype(np.float64)
    size = np.array([r['hi'] - r['lo'] + 1 for r in idx.funcs], dtype=np.float64)
    rw = [Graph(N, rewire(graph.edges, 100 + s)) for s in range(3)] if controls else []
    rl = [Graph(N, relabel(graph.edges, N, 200 + s)) for s in range(3)] if controls else []
    for cond, (text, use_struct) in texts.items():
        bm = bm25.score(text)
        sm = symbol_scores(idx, text)
        fo = fo_all if use_struct else np.zeros(N)
        ls = ls_all if use_struct else np.zeros(N)
        fused_text = rrf([bm, sm], N)
        fused_ng = rrf([bm, sm, ls, fo], N)
        base = {'frame_order': fo, 'log_site': ls, 'bm25': bm, 'symbol_mention': sm,
                'fused_text': fused_text, 'fused_nongraph': fused_ng,
                'ctl_popularity': pop, 'ctl_size': size}
        # symptom set
        sym = []
        if use_struct:
            seen = set()
            for f in frame_fids:
                if f not in seen:
                    seen.add(f); sym.append(f)
            for f in sorted(site_w, key=lambda x: -site_w[x]):
                if f not in seen:
                    seen.add(f); sym.append(f)
        fallback = False
        if not sym:
            fallback = True
            top = np.argsort(-fused_text, kind='stable')[:FALLBACK_TOP]
            sym = [int(i) for i in top if fused_text[i] > 0]
        weights = []
        for k, f in enumerate(sym):
            weights.append((f, 1.0 / (1 + 0.1 * k)))
        meta = {'symptom_fallback': fallback, 'n_symptom': len(sym)}
        tmax = fused_text.max()
        t = fused_text / tmax if tmax > 0 else fused_text
        sym_tier = np.zeros(N)
        for f, w in weights:
            sym_tier[f] = 3.0 + w
        base['sym_text'] = np.where(sym_tier > 0, sym_tier, t)
        for m, s in base.items():
            yield cond, m, s, meta

        def graph_methods(g, tag):
            out = {}
            out['g_callers'] = g.callers_callees_score(weights, 'callers')
            out['g_callees'] = g.callers_callees_score(weights, 'callees')
            out['g_between'] = g.between(sym[:10])
            seed_sites = np.zeros(N)
            for f, w in weights:
                seed_sites[f] = w
            out['g_ppr_sites_u'] = g.ppr(seed_sites, 'u')
            out['g_ppr_fused_u'] = g.ppr(fused_ng, 'u')
            b = fused_ng / fused_ng.max() if fused_ng.max() > 0 else fused_ng
            wdeg = np.where(g.deg > 0, 1.0 / np.maximum(g.deg, 1), 0.0)
            nb = g.U @ (b * wdeg)
            nb = nb / nb.max() if nb.max() > 0 else nb
            out['g_rerank'] = b + LAMBDA * nb
            # symptom functions first, then functions within 2 undirected hops ordered by text, then the rest by text
            dist = g.hops([f for f, _ in weights], 'u', 2)
            tier = np.where(dist == 1, 2.0, np.where(dist == 2, 1.0, 0.0))
            out['g_nbhd_text'] = np.where(sym_tier > 0, sym_tier, tier + t)
            return out
        main = graph_methods(graph, '')
        extra = {}
        extra['g_ppr_text_u'] = graph.ppr(fused_text, 'u')
        extra['g_ppr_fused_d'] = graph.ppr(fused_ng, 'd')
        extra['g_ppr_fused_r'] = graph.ppr(fused_ng, 'r')
        for m, s in {**main, **extra}.items():
            yield cond, m, s, meta
        if controls:
            for kind, gs in (('rw', rw), ('rl', rl)):
                for si, g in enumerate(gs):
                    for m, s in graph_methods(g, kind).items():
                        yield cond, f'{m}@{kind}{si + 1}', s, meta
