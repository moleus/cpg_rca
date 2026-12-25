"""BM25. S. Robertson, H. Zaragoza, The Probabilistic Relevance Framework: BM25 and Beyond, Foundations and Trends in Information Retrieval 3(4), 2009.
https://doi.org/10.1561/1500000019

Equation 3.15 with the weight of a word without relevance information (3.3); a word that occurs several times in the query counts several times (section 3.5.1).
The survey gives no values, only the range 1.2 < k1 < 2, 0.5 < b < 0.8. Taken: k1 = 1.2, b = 0.75, called the traditional setting in the paper of BLUiR.

Differences: a document is a method and not a text of a collection.
"""

import numpy as np

K1, B = 1.2, 0.75


def score(corpus, query, positive=False):
    """positive: the form of Lucene, ln(1 + ...), in which a word of more than half of the documents does not count against them."""
    out = np.zeros(corpus.size)
    size = corpus.length / max(corpus.length.mean(), 1e-9)
    for n, where, tf, having in corpus.query(query):
        out[where] += n * tf / (K1 * (1 - B + B * size[where]) + tf) * np.log(positive + (corpus.size - having + 0.5) / (having + 0.5))
    return out
