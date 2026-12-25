"""Counts of words in a set of documents, shared by the text methods."""

import numpy as np
from scipy.sparse import csr_matrix


class Corpus:
    def __init__(self, documents):
        """documents: lists of words."""
        self.ids = {}
        rows, columns = [], []
        for d, words in enumerate(documents):
            for w in words:
                rows.append(d)
                columns.append(self.ids.setdefault(w, len(self.ids)))
        self.size = len(documents)
        self.counts = csr_matrix((np.ones(len(rows)), (rows, columns)), shape=(self.size, max(1, len(self.ids))))    # repeated words are added up
        self.counts.sum_duplicates()
        self.length = np.asarray(self.counts.sum(1)).ravel()
        self.having = np.bincount(self.counts.indices, minlength=self.counts.shape[1])                                # documents that have the word
        self.columns = self.counts.tocsc()

    def query(self, words):
        """[(count in the query, documents with the word, counts there, number of these documents)] for the words that the corpus has."""
        seen = {}
        for w in words:
            if w in self.ids:
                seen[self.ids[w]] = seen.get(self.ids[w], 0) + 1
        c = self.columns
        return [(n, c.indices[c.indptr[t]:c.indptr[t + 1]], c.data[c.indptr[t]:c.indptr[t + 1]], int(self.having[t])) for t, n in seen.items()]


def normalized(x):
    """N of BugLocator, equation 6: from 0 for the smallest to 1 for the largest value."""
    x = np.asarray(x, float)
    span = x.max() - x.min() if len(x) else 0
    return (x - x.min()) / span if span else np.zeros(len(x))
