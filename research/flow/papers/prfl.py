"""PRFL. M. Zhang, X. Li, L. Zhang, S. Khurshid, Boosting Spectrum-Based Fault Localization Using PageRank, ISSTA 2017. https://doi.org/10.1145/3092703.3092731

PageRank over tests, the methods that they run, and the call graph; once for the failing and once for the passing tests (equations 5 to 11). The scores replace the numbers of tests in
a formula for the spectrum (equation 12). d = 0.7, alpha = 0.001, delta = 1, 25 rounds: the default configuration of the authors (section 6.1).

Differences:
- The call graph is the one of this project, not a class hierarchy analysis of the compiled classes. Its nodes are the methods that the tests in question run ("all covered methods",
  section 4.3); a method that no failing test runs gets 0 failing tests.
- At most ten failing tests per bug, as in the records of the earlier runs.
"""

import numpy as np
from scipy.sparse import csr_matrix

import spectrum

DAMPING, ALPHA, DELTA, ROUNDS = 0.7, 0.001, 1.0, 25


def by_column(m):
    """Every column divided by its sum: how a node hands out its score."""
    total = np.asarray(m.sum(0)).ravel()
    m = m.tocsc(copy=True)
    m.data = m.data / np.repeat(total, np.diff(m.indptr))
    return m.tocsr()


def ranks(covers, calls, scope, alpha=ALPHA, damping=DAMPING, rounds=ROUNDS, constrained=True):
    """Scores of the methods and of the tests. covers: tests x methods, 1 where the test runs the method. calls: caller x callee, 1 where there is a call.
    scope: the weight of a test depends on how few methods it runs (failing tests). constrained=False: plain PageRank of equation 4, without dividing by the maximum."""
    tests, methods = covers.shape
    to_tests, to_methods = by_column(covers), by_column(covers.T)
    around = calls + DELTA * calls.T                                          # a call and the return from it
    among = by_column(around.T) if around.nnz else around
    if scope:
        jump = 1.0 / np.maximum(1, np.asarray(covers.sum(1)).ravel())
        jump = jump / jump.sum()
    else:
        jump = np.full(tests, 1.0 / tests)
    m, t = np.zeros(methods), np.zeros(tests)
    for _ in range(rounds):
        m, t = damping * (alpha * (among @ m) + to_methods @ t), damping * (to_tests @ m) + (1 - damping) * jump
        if constrained:
            m, t = m / (m.max() or 1.0), t / (t.max() or 1.0)
    return m, t


def spectra(failing, passing, calls):
    """Weighted numbers of tests (ef, ep, nf, np) for all methods, equation 12."""
    def scores(rows, scope):
        out = np.zeros(rows.shape[1])
        rows = rows[np.asarray(rows.sum(1)).ravel() > 0]                      # a test that runs no method of the project says nothing
        used = np.flatnonzero(np.asarray(rows.sum(0)).ravel())
        if len(used):
            got = ranks(rows[:, used], calls[used][:, used], scope)[0]
            out[used] = got / got.max()
        return out
    ef, ep = scores(failing, True) * failing.shape[0], scores(passing, False) * passing.shape[0]
    return ef, ep, failing.shape[0] - ef, passing.shape[0] - ep


def score(failing, passing, calls, formula=spectrum.ochiai):
    return formula(*spectra(csr_matrix(failing), csr_matrix(passing), csr_matrix(calls)))
