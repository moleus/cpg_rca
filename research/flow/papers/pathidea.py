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

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import breadth_first_order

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


def on_paths(calls, lines, absent=frozenset(), between=True):
    """(methods on the execution paths, methods that these call). lines: methods in the order of their log lines, the one that reported the failure last.
    calls: node -> nodes. A tuple is not a method but a set of methods that can be entered from one place, it is no step of its own."""
    number, links = {}, []

    def add(node):
        if node not in number:
            number[node] = len(links)
            links.append(None)
            front.append(node)
        return number[node]
    front = []
    for m in lines:
        add(m)
    while front:
        node = front.pop()
        links[number[node]] = [add(t) for t in calls(node) if t not in absent]
    nodes = list(number)
    found = {number[m] for m in lines}
    if between:
        starts = np.cumsum([0] + [len(x) for x in links])
        down = csr_matrix((np.ones(starts[-1]), np.array([t for x in links for t in x], int), starts), shape=(len(links),) * 2)
        up, memo = down.T.tocsr(), {}

        def reach(way, i):
            if (way, i) not in memo:
                memo[way, i] = seen = np.zeros(len(links), bool)
                seen[breadth_first_order((down, up)[way], i, return_predecessors=False)] = True
            return memo[way, i]
        on = np.zeros(len(links), bool)
        row = [number[m] for i, m in enumerate(lines) if i == 0 or m != lines[i - 1]]         # equal lines in a row count once
        for a, b in dict.fromkeys(zip(row, row[1:])):
            if reach(0, a)[b]:
                on |= reach(0, a) & reach(1, b)                                               # what lies on some way from a to b
        found |= set(np.flatnonzero(on).tolist())
    called, front = set(), [t for i in found for t in links[i]]
    while front:
        i = front.pop()
        if i not in called:
            called.add(i)
            if type(nodes[i]) is tuple:
                front += links[i]
    methods = lambda ids: {nodes[i] for i in ids if type(nodes[i]) is not tuple}
    return methods(found), methods(called)


def final(similar, logs, path):
    """Equation 4. similar: similarity per unit; logs: {unit: log score}; path: units on the paths."""
    n = normalized(similar)
    return n + np.array([logs.get(i, 0) for i in range(len(n))]) + BETA * n * np.array([i in path for i in range(len(n))])
