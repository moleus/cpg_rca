"""Measure incremental Python allocations for ranking with a shared parsed index."""
import json
from pathlib import Path
import tracemalloc

from acquire import PRIVATE, persist
from retrieval import ARMS, BUDGET, bm25, corpus, references, expand


def profile(folder, result):
    rows = sorted((r for r in json.loads((folder/'evaluated.json').read_text())
                   if r['status']=='eligible'),key=lambda r:r['methods'])
    output = []
    for r in (rows[0],rows[len(rows)//2],rows[-1]):
        root = folder/r['issue']
        docs, _ = corpus(root/'code.zip')
        query = (root/'query.txt').read_text()
        expected = json.loads((root/'prediction.json').read_text())['order']
        stats = dict(case=r['key'][:12], methods=len(docs))
        for arm in ARMS:
            tracemalloc.start()
            base = bm25(docs,query)
            if arm == 'BM25':
                order = base[:BUDGET]
            else:
                prio, _ = references(docs,query,'anchor' in arm)
                order, _ = expand(docs,base,prio,3 if arm.endswith('_cap') else None)
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            assert order == expected[arm]
            stats[arm] = peak
        output.append(stats)
    persist(result/'ranking_peak_bytes.json',output)


if __name__ == '__main__':
    profile(PRIVATE,Path('results'))
    if (PRIVATE/'replication/evaluated.json').exists():
        profile(PRIVATE/'replication',Path('results/replication'))
