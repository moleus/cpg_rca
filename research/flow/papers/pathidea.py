"""Pathidea. A. R. Chen, T.-H. Chen, S. Wang, Pathidea: Improving Information Retrieval-Based Bug Localization by Re-Constructing Execution Paths Using Logs, IEEE TSE 48(8), 2022.
https://doi.org/10.1109/TSE.2021.3071473

Final score = N(similarity) + log score + path score (equation 4).
Similarity: cosine between the report and the text cut into segments of 800 words, the best segment counts (equation 1). N maps it to 0..1.
Log score (equation 2): 1 / place in the stack trace for the first ten places, 0.1 below; 0.1 for a log line.
Path score (equation 3): 0.2 * N(similarity) for everything on the paths that are put together from the logs. For every two log lines in a row, all paths in the call graph from the
first to the second (algorithm 1), and what the code on these paths calls; branches whose log line is absent are left out (figure 5).

Differences:
- The unit is a method. `methods` applies the equations to methods. `files` applies them to files, as the authors did, and orders the methods of one file by their own similarity;
  the classes named in the code on the path get the score, as in the data that the authors published (github.com/SPEAR-SE/Pathidea_Data, path.json).
- That data has, for every logged method, the classes in its body, and no methods between two log lines. `near` is this reading: only what the logged methods call themselves.
- The call graph is the one of this project and not one built with JavaParser.
- The paper does not give the weights of the words. Taken: those of BugLocator, on which its predecessor BRTracer is built.
- The stack trace is one line, the method that reported the failure. The simulated log lines have no text, so they add nothing to the report as text.
"""

from collections import defaultdict

import numpy as np

import buglocator
from corpus import Corpus, normalized

SEGMENT, ALPHA, BETA = 800, 0.1, 0.2


def similarity(documents, query):
    """Equation 1."""
    pieces = [(d, words[i:i + SEGMENT]) for d, words in enumerate(documents) for i in range(0, max(1, len(words)), SEGMENT)]
    out = np.zeros(len(documents))
    np.maximum.at(out, [d for d, _ in pieces], buglocator.cosine(Corpus([w for _, w in pieces]), query))
    return out


def log_score(trace, lines):
    """trace: units of a stack trace, innermost first. lines: units that wrote a log line."""
    out = dict.fromkeys(lines, ALPHA)
    for i, u in enumerate(trace, 1):
        out[u] = max(out.get(u, 0), 1 / i if i <= 10 else 0.1)
    return out


def reach(links, starts, inside=None):
    seen, front = set(starts), list(starts)
    while front:
        for t in links(front.pop()):
            if t not in seen and (inside is None or t in inside):
                seen.add(t)
                front.append(t)
    return seen


def on_paths(calls, lines, absent=frozenset(), between=True):
    """(methods on the execution paths, methods that these call). lines: methods in the order of their log lines, the one that reported the failure last.
    calls: method -> called methods."""
    memo = {}

    def walk(m):
        if m not in memo:
            memo[m] = [t for t in calls(m) if t not in absent]
        return memo[m]
    found = set(lines)
    if between:
        row = [m for i, m in enumerate(lines) if i == 0 or m != lines[i - 1]]                 # equal lines in a row count once
        callers = defaultdict(list)
        for m in reach(walk, row):
            for t in walk(m):
                callers[t].append(m)
        for a, b in dict.fromkeys(zip(row, row[1:])):
            after = reach(walk, [a])
            if b in after:
                found |= reach(lambda m: callers[m], [b], after)                              # what lies on some way from a to b
    return found, {t for m in found for t in walk(m)}


def final(similar, logs, path):
    """Equation 4. similar: similarity per unit; logs: {unit: log score}; path: units on the paths."""
    n = normalized(similar)
    return n + np.array([logs.get(i, 0) for i in range(len(n))]) + BETA * n * np.array([i in path for i in range(len(n))])
