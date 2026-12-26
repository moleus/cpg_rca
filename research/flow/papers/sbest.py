"""SBEST. M. N. Rafi, L. B. S. Pacheco et al., SBEST: Spectrum-Based Fault Localization Without Fault-Triggering Tests, 2024. https://arxiv.org/abs/2405.00565, section 4 (equations 2 to 5).

For a failure without a failing test: the 15 passing tests that cover the most lines of the methods in the stack trace stand in for the failing ones, Ochiai over them, plus
1 / place in the stack trace.

Differences:
- The stack trace is one line here, so the methods that wrote a log line are used as well to choose the 15 tests. They have no place in the trace and get no second part.
- Coverage is known per method: a test that runs a method covers all its lines.
"""

import numpy as np

import spectrum

PROXIES = 15


def score(passing, observed, length, trace):
    """passing: tests x methods. observed: methods seen in the failing run. length: lines of every method. trace: methods of the stack trace, innermost first."""
    seen = np.zeros(passing.shape[1])
    seen[list(observed)] = np.asarray(length, float)[list(observed)]
    covered = passing @ seen
    chosen = [int(i) for i in np.argsort(-covered, kind="stable")[:PROXIES] if covered[i] > 0]
    every = np.asarray(passing.sum(0)).ravel()
    ef = np.asarray(passing[chosen].sum(0)).ravel() if chosen else np.zeros(len(every))
    out = spectrum.ochiai(ef, every - ef, len(chosen) - ef)
    for i, m in enumerate(trace, 1):
        out[m] += 1 / i if i <= 10 else 0.1
    return out
