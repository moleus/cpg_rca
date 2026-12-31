"""Blind pass. No patch data, changed file list or tests enter rank()."""
from pathlib import Path
import json
import re
import resource
import time

from acquire import PRIVATE, persist, pick, sha
from retrieval import ARMS, BUDGET, corpus, rank

GUARD = re.compile(r'(?im)\b(?:fix(?:es|ed|ing)?|patch\w*|commit(?:ted)?|diff|'
                   r'(?:possible|proposed|only|suggested|my|a) solution|workaround|'
                   r'vulnerab\w*|exploit\w*|CVE-\d+|security|attack\w*)\b'
                   r'|(?:=>|should|can|could|must|would)\s+(?:be\s+)?replace'
                   r'|\b(?:change|replace)\b.{0,80}\b(?:with|to)\s+(?:\{\{|[A-Za-z]+\()'
                   r'|^\s*(?:\+{2,}|-{3,})\s*\S')


def run():
    start = time.perf_counter()
    results = []
    selected = sorted(pick(), key=lambda x:(x['project'], x['bug']))
    for item in selected:
        root = PRIVATE/item['issue']
        meta = root/'fetch.json'
        if not meta.exists():
            raise RuntimeError('Acquisition incomplete')
        r = json.loads(meta.read_text())
        assert all(r[k] == item[k] for k in item)
        if r['status'] == 'ready':
            query = (root/'query.txt').read_text()
            # Preserve the original newline sequence when checking source identity.
            assert sha((root/'query.txt').read_bytes()) == r['query_sha']
            assert sha((root/'code.zip').read_bytes()) == r['zip_sha']
            if GUARD.search(query):
                r['status'] = 'proposal_or_scope_guard'
            else:
                t = time.perf_counter()
                ms, info = corpus(root/'code.zip')
                r.update(info, parse_ms=(time.perf_counter()-t)*1000)
                if len(ms) < BUDGET:
                    r['status'] = 'too_few_methods'
                else:
                    output = rank(ms, query)
                    output['universe'] = [m.identity() for m in ms]
                    assert set(output['order']) == set(ARMS)
                    for order in output['order'].values():
                        assert len(set(order)) == len(order) == BUDGET
                        assert min(order) >= 0 and max(order) < len(ms)
                    path = root/'prediction.json'
                    persist(path, output)
                    r['pred_sha'] = sha(path.read_bytes())
                    r['status'] = 'ranked'
        results.append(r)
        if len(results) % 10 == 0:
            print(len(results), 'input rows processed', flush=True)
    stats = {'rows':results, 'wall_sec':time.perf_counter()-start,
             'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             'ranker':sha(Path('retrieval.py').read_bytes()),
             'predictor':sha(Path('predict.py').read_bytes())}
    persist(PRIVATE/'blind.json', stats)
    digest = sha((PRIVATE/'blind.json').read_bytes())
    (PRIVATE/'blind.sha256').write_text(digest+'\n')
    print('blind pass complete', digest)


if __name__ == '__main__':
    run()
