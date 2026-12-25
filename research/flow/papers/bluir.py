"""BLUiR. R. K. Saha, M. Lease, S. Khurshid, D. E. Perry, Improving Bug Localization Using Structured Information Retrieval, ASE 2013.
https://doi.org/10.1109/ASE.2013.6693093

Four fields of a document (class, method, variable, comments) and two of a report (summary, description); a separate search for each of the eight pairs, the scores are added
(equation 8). One search: equation 7 with the weights of equations 5 and 6, idf = log((N + 1) / (n + 0.5)). k1 = 1.0, b = 0.3 (tuned by the authors on AspectJ), k3 = 1000.
Names are indexed whole and in parts (section IV.B).

Differences:
- A document is a method. class: names of the classes around it; method: its own name; variable: every other name in its code; comments: its comment and the comments inside.
- Equation 6 of the paper has x in the denominator, the count of the word in the document. The text says "defined similarly" to equation 5 with b = 0, so it is read as y.
- Porter stems instead of Krovetz (the authors measured no significant difference, Table III) and the stop words of NLTK instead of Indri.
- Similar bugs that were fixed earlier are not used, as for BugLocator.
"""

import numpy as np

K1, B, K3 = 1.0, 0.3, 1000.0


def search(corpus, query):
    out = np.zeros(corpus.size)
    size = corpus.length / max(corpus.length.mean(), 1e-9)
    for n, where, tf, having in corpus.query(query):
        out[where] += K1 * tf / (tf + K1 * (1 - B + B * size[where])) * K3 * n / (n + K3) * np.log((corpus.size + 1) / (having + 0.5)) ** 2
    return out


def score(fields, queries):
    """fields: a corpus per field of the documents. queries: lists of words, one per field of the report."""
    return sum(search(c, q) for c in fields for q in queries)
