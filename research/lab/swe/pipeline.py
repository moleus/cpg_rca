"""Per-instance ranking pipeline (no access to the gold patch)."""
import numpy as np

from .methods import (assemble, bm25, frame_files, graph_variants, parse_issue, path_scores, query_vec, rank_avg,
                      rewire, rrf, symbol_scores, adj)

N_RANDOM_SEEDS = 3


class Ranker:
    def __init__(self, idx, vocab, text):
        self.idx = idx
        self.text = text
        self.feat = parse_issue(text)
        self.vocab = vocab
        self.aux = {}

    def control_graphs(self, n, edges, level):
        src, dst, w = edges
        out = {}
        for s in range(1, N_RANDOM_SEEDS + 1):
            _, d2 = rewire(src, dst, 1000 * s + (7 if level == "fn" else 3))
            out[f"ctl_rewired_s{s}"] = (src, d2, w)
            perm = np.random.default_rng(500 + 10 * s + (1 if level == "fn" else 0)).permutation(n)
            out[f"ctl_relabel_s{s}"] = (perm[src], perm[dst], w)
        out["ctl_reversed"] = (dst, src, w)
        return out

    def run(self):
        idx, feat = self.idx, self.feat
        F = idx.F
        file_m, fn_pack = assemble(idx)
        qcols, qw = query_vec(self.vocab, self.text)
        V = len(self.vocab.ids)
        # ---------------- file level
        fr, fc, fd, fl = file_m
        ps = path_scores(idx, feat)
        bf = bm25(fr, fc, fd, fl, F, V, qcols, qw)
        fsc, nsc = symbol_scores(idx, feat)
        fused = rrf([ps, bf, fsc])
        yield "file", "random", [np.zeros(F)]
        yield "file", "path_mention", [ps]
        yield "file", "bm25_text", [bf]
        yield "file", "symbol_mention", [fsc]
        yield "file", "fused_text", [fused]
        n_edges = len(idx.file_graph[0])
        Ab = adj(F, *idx.file_graph[:2], np.ones(n_edges), "und")
        deg = np.asarray(Ab.sum(1)).ravel()
        yield "file", "ctl_popularity_degree", [deg]
        yield "file", "ctl_popularity_size", [fl]
        fusedn = fused / max(fused.max(), 1e-300)
        top = np.argsort(-fused)[:20]
        seedF = np.zeros(F)
        seedF[top] = fusedn[top]
        seedE = np.zeros(F)
        seedE[ps >= 3] = 1.0
        if fsc.max() > 0:
            t = np.argsort(-fsc)[:10]
            t = t[fsc[t] > 0]
            seedE[t] = np.maximum(seedE[t], fsc[t] / fsc.max())
        self.aux["seedE_files"] = np.nonzero(seedE)[0].tolist()
        self.aux["has_tb_files"] = [f for f, _ in frame_files(idx, feat["frames"])]
        bmn_f = bf / max(bf.max(), 1e-300)
        seedB = np.zeros(F)
        tb_ = np.argsort(-bf)[:20]
        seedB[tb_] = bmn_f[tb_]
        cand = np.arange(F)
        edges = idx.file_graph
        ctl = self.control_graphs(F, edges, "file")
        self.aux["file_ctl_graphs"] = ctl
        self.aux["file_graph"] = edges
        kw = dict(seedB=seedB, bmn=bmn_f, bm_key=bf)
        for name, keys in graph_variants(F, edges, cand, seedF, seedE if seedE.sum() > 0 else None, fusedn, fused, **kw):
            yield "file", name, keys
        for cname, ce in ctl.items():
            for name, keys in graph_variants(F, ce, cand, seedF, seedE if seedE.sum() > 0 else None, fusedn, fused,
                                             only_dir=(cname == "ctl_reversed"), **kw):
                yield "file", f"{cname}:{name}", keys
        # ---------------- function level
        if fn_pack is None:
            return
        (gr, gc, gd, gl, K), gnode = fn_pack
        M = idx.M
        cand = gnode
        fps = ps[idx.nfile[cand]]
        fb = bm25(gr, gc, gd, gl, K, V, qcols, qw)
        fs = nsc[cand]
        ffused = rrf([fps, fb, fs])
        yield "fn", "random", [np.zeros(K)]
        yield "fn", "path_mention", [fps]
        yield "fn", "bm25_text", [fb]
        yield "fn", "symbol_mention", [fs]
        yield "fn", "fused_text", [ffused]
        edges = idx.fn_graph
        Ab = adj(M, edges[0], edges[1], np.ones(len(edges[0])), "und")
        deg = np.asarray(Ab.sum(1)).ravel()
        yield "fn", "ctl_popularity_degree", [deg[cand]]
        yield "fn", "ctl_popularity_size", [(idx.nend - idx.nstart + 1)[cand].astype(float)]
        ffn = ffused / max(ffused.max(), 1e-300)
        fusedn = np.zeros(M)
        fusedn[cand] = ffn
        top = np.argsort(-ffused)[:50]
        seedF = np.zeros(M)
        seedF[cand[top]] = ffn[top]
        seedE = np.zeros(M)
        for f, fnm in frame_files(idx, feat["frames"]):
            if fnm and fnm != "<module>":
                for g in idx.name_nodes.get(fnm, []):
                    if idx.nfile[g] == f and idx.nkind[g] == 1:
                        seedE[g] = 1.0
        if fs.max() > 0:
            t = np.argsort(-fs)[:30]
            t = t[fs[t] > 0]
            seedE[cand[t]] = np.maximum(seedE[cand[t]], fs[t] / fs.max())
        bmn_g = np.zeros(M)
        bmn_g[cand] = fb / max(fb.max(), 1e-300)
        seedB = np.zeros(M)
        tb_ = np.argsort(-fb)[:50]
        seedB[cand[tb_]] = bmn_g[cand[tb_]]
        kw = dict(seedB=seedB, bmn=bmn_g, bm_key=fb)
        self.aux["seedE_fns"] = int((seedE > 0).sum())
        seedE_ = seedE if seedE.sum() > 0 else None
        fused_key = ffused
        ctl = self.control_graphs(M, edges, "fn")
        for name, keys in graph_variants(M, edges, cand, seedF, seedE_, fusedn, fused_key, **kw):
            yield "fn", name, keys
        for cname, ce in ctl.items():
            for name, keys in graph_variants(M, ce, cand, seedF, seedE_, fusedn, fused_key,
                                             only_dir=(cname == "ctl_reversed"), **kw):
                yield "fn", f"{cname}:{name}", keys
