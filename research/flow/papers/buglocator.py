"""BugLocator. J. Zhou, H. Zhang, D. Lo, Where Should the Bugs Be Fixed? More Accurate Information Retrieval-Based Bug Localization Based on Bug Reports, ICSE 2012.
https://doi.org/10.1109/ICSE.2012.6227210

rVSM, equation 7: the cosine of the vectors with weights (log f + 1) * log(documents / documents with the word), times g = 1 / (1 + exp(-N(number of words))), N from equation 6.

Differences:
- A document is a method with its comment and the name of its class, in the paper a file. The place of the bug is a method here.
- SimiScore, the similarity to bugs that were fixed earlier (section III.D), is left out: no method of this comparison gets the history of the project. The final score is then
  the rVSM score alone (alpha = 0 in equation 9).
- The bug report is the message of the failure and the code that reported it, see RULES.md.
"""

import numpy as np

from corpus import normalized


def cosine(corpus, query):
    """Equation 1 with the weights of equations 3 and 4."""
    words = corpus.query(query)
    if not words:
        return np.zeros(corpus.size)
    idf = np.log(corpus.size / np.maximum(corpus.having, 1))
    weights = corpus.counts.copy()
    weights.data = (np.log(weights.data) + 1) * idf[weights.indices]
    length = np.sqrt(np.asarray(weights.multiply(weights).sum(1)).ravel())
    out, own = np.zeros(corpus.size), 0.0
    for n, where, tf, having in words:
        w = np.log(corpus.size / having)
        out[where] += (np.log(n) + 1) * (np.log(tf) + 1) * w * w
        own += ((np.log(n) + 1) * w) ** 2
    return np.divide(out, length * np.sqrt(own), out=np.zeros(corpus.size), where=length * own > 0)


def score(corpus, query):
    return cosine(corpus, query) / (1 + np.exp(-normalized(corpus.length)))
