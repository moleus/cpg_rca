"""Scoring. This is the only module that sees labels."""
import math

import numpy as np
from scipy.special import gammaln

KS = (1, 3, 5, 10)


def _H(n):
    return float(np.log(n) + 0.5772156649 + 1 / (2 * n)) if n > 50 else sum(1.0 / i for i in range(1, int(n) + 1))


def tie_metrics(s, labels):
    """Tie-aware expected Top-k and reciprocal rank of the best label; also expected rank."""
    best = None
    pk = [0.0] * len(KS)
    rr, rank = 0.0, float('inf')
    for g in labels:
        v = s[g]
        gt = int((s > v).sum())
        eq = int((s == v).sum())
        for i, k in enumerate(KS):
            pk[i] = max(pk[i], min(1.0, max(0.0, (k - gt) / eq)))
        rr = max(rr, (_H(gt + eq) - _H(gt)) / eq)
        rank = min(rank, gt + (eq + 1) / 2.0)
    return pk + [rr, rank]


def file_metrics(s, file_of, nfiles, label_files):
    fs = np.full(nfiles, -np.inf)
    np.maximum.at(fs, file_of, s)
    return tie_metrics(fs, list(label_files))


def random_expectation(N, L, KSs=KS):
    L = min(L, N)
    out = []
    for k in KSs:
        k = min(k, N)
        # P(no label in first k) = C(N-L,k)/C(N,k)
        if N - L < k:
            out.append(1.0)
        else:
            out.append(1.0 - math.exp(gammaln(N - L + 1) - gammaln(N - L - k + 1) - gammaln(N + 1) + gammaln(N - k + 1)))
    R = min(N - L + 1, 200000)
    r = np.arange(1, R + 1)
    # P(first label at rank r) = C(N-r, L-1) / C(N, L)
    logp = (gammaln(N - r + 1) - gammaln(L) - gammaln(N - r - L + 2)) - (gammaln(N + 1) - gammaln(L + 1) - gammaln(N - L + 1))
    p = np.exp(logp)
    rr = float((p / r).sum())
    er = float((p * r).sum())
    return out + [rr, er]


def resolve_labels(idx, labels):
    out, unresolved = [], 0
    for lab in labels:
        f, q = lab.split('::', 1)
        fid = idx.by_qual.get((f, q))
        if fid is None:
            unresolved += 1
        else:
            out.append(fid)
    return out, unresolved


def distance_class(graph, labels, frame_fids, site_fids):
    labs = set(labels)
    anchors = list(dict.fromkeys(list(frame_fids) + list(site_fids)))
    info = {'dir': None}
    if not anchors:
        return 'g_no_anchor', info
    if frame_fids and frame_fids[0] in labs:
        return 'a_innermost_frame', info
    if labs & set(frame_fids):
        return 'b_other_frame', info
    if labs & set(site_fids):
        return 'c_emits_log', info
    dist = graph.hops(anchors, 'u', 2)
    ds = [int(dist[l]) for l in labs if dist[l] > 0]
    if ds:
        d = min(ds)
        if d == 1:
            callers = set(int(x) for a in anchors for x in graph.neighbours(a, 'callers'))
            callees = set(int(x) for a in anchors for x in graph.neighbours(a, 'callees'))
            lab1 = [l for l in labs if dist[l] == 1]
            in_cr = any(l in callers for l in lab1)
            in_ce = any(l in callees for l in lab1)
            info['dir'] = 'both' if (in_cr and in_ce) else ('caller' if in_cr else ('callee' if in_ce else 'contain'))
        return ('d_1hop' if d == 1 else 'e_2hop'), info
    return 'f_far_or_unconnected', info
