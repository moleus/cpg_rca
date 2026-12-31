"""Supplemental diagnostic, specified after the blind pass. Never changes candidates."""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
import sys
from blind import as_project
from common import OUT, P, canonical, keyhash, read, sha, source
from evidence import ledger
from summarize import PRIMARY


def examine(item):
    from retrieval import corpus, rank, references
    sys.setrecursionlimit(30000)
    (coord, version), rows = item
    jar, meta = source(coord, version)
    methods, _ = corpus(as_project(jar))
    digest = sha(canonical([m.identity() for m in methods]))
    evidence = {}
    for row, query in rows:
        assert meta == row['source'] and digest == row['universe']
        assert sha(query.encode()) == row['query_sha']
        result = rank(methods, query)
        result.pop('ms')
        assert sha(canonical(result)) == row['prediction']
        refs, _ = references(methods, query, True)
        evidence[row['id']] = (result['order'], set(refs))
    return evidence


def run():
    rows = ledger()
    query = {keyhash(k)[:16]: v['query'] for path in P.glob('opening-*.json')
             for k, v in read(path).items() if v['status'] == 'ready'}
    labels = {a['id']: a for a in read(P / 'labels.json') if 'targets' in a}
    batches = defaultdict(list)
    for r in rows:
        if r['id'] in labels:
            batches[(r['coord'], r['version'])].append((r, query[r['id']]))
    checked = {}
    with ProcessPoolExecutor(max_workers=4) as pool:
        for replay in pool.map(examine, batches.items()):
            checked.update(replay)
    assert set(checked) == set(labels)
    with (OUT / 'opportunity.csv').open('w', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(['id', 'matched'])
        for key in sorted(checked):
            order, refs = checked[key]
            targets = labels[key]['targets']
            for arm in (PRIMARY, 'CF_anchor'):
                assert set(order[arm]) - set(order['BM25']) <= refs
            writer.writerow([key, ' '.join(str(int(t in refs)) for t in targets)])
    print('Paired replays verified', len(checked))


if __name__ == '__main__':
    run()
