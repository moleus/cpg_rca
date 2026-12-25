"""Retrieval layer of INQUEST. Y. Sehgal, S. Patel, M. Panahandeh, N. Ezzati-Jivan, INQUEST: Log-Guided Root-Cause Code Localization with a Staged Agent, 2026.
https://arxiv.org/abs/2611.19554, sections III and VI.E. The newest method for logs that needs neither a failing test nor training.

Files are ranked by S1 mentions in the report, S2 BM25 of the path, S3 BM25 of the text among the files of S1 and the 200 best of S2; the lists are merged by reciprocal rank,
1 / (60 + rank). Then BM25 ranks the methods of the ten best files.

Differences:
- The agent with a language model on top of this layer is not reproduced.
- S4, similar earlier incidents, is left out, and the lists have equal weights ("fusion, no memory" in table IV): the tuned weights are not in the paper.
- Mentions: the file of the reported line, then the files of the log lines in their order; without them the files whose name is a word of the report.
- The form and the parameters of BM25 are not in the paper; taken the form of Lucene (the pools are small), k1 = 1.2, b = 0.75. A file without a word of the report is not in the list of S2 or S3.
"""

import numpy as np

import bm25
from corpus import Corpus

POOL, FILES, SMOOTH = 200, 10, 60


def ranking(score):
    """Places by score, 0 for the best; only the ones above zero."""
    order = np.argsort(-score, kind="stable")
    return [int(i) for i in order if score[i] > 0]


def rank_files(mentioned, paths, texts, query):
    """mentioned: files named in the report, in order. paths, texts: words of every file. Returns the score of every file."""
    by_path = ranking(bm25.score(Corpus(paths), query, True))
    pool = list(dict.fromkeys(mentioned + by_path[:POOL]))
    by_text = [pool[i] for i in ranking(bm25.score(Corpus([texts[f] for f in pool]), query, True))] if pool else []
    out = np.zeros(len(paths))
    for ranked in (mentioned, by_path, by_text):
        for place, f in enumerate(ranked, 1):
            out[f] += 1 / (SMOOTH + place)
    return out


def score(files, home, documents, query):
    """files: score of every file; home: file of every method; documents: words of every method. -inf for the methods outside the ten best files."""
    best = set(ranking(files)[:FILES])
    inside = [i for i, f in enumerate(home) if f in best]
    out = np.full(len(home), -np.inf)
    if inside:
        out[inside] = bm25.score(Corpus([documents[i] for i in inside]), query, True)
    return out
