"""Offline check and summary of the supplemental diagnostic."""
import csv
from summarize import ROOT, PRIMARY, ranks


def audit():
    with (ROOT / 'paired.csv').open() as f:
        rows = list(csv.DictReader(f))
    with (ROOT / 'opportunity.csv').open() as f:
        evidence = {r['id']: list(map(int, r['matched'].split())) for r in csv.DictReader(f)}
    assert set(evidence) == {r['id'] for r in rows}
    for r in rows:
        mask = evidence[r['id']]
        assert len(mask) == int(r['targets']) and set(mask) <= {0, 1}
        for old, new, matched in zip(ranks(r, 'BM25'), ranks(r, PRIMARY), mask):
            if old == 51 and new < 51:
                assert matched
    for name in ('confirmed', 'proposal'):
        print(name)
        misses = [r for r in rows if r['cohort'] == name and min(ranks(r, 'BM25')) == 51]
        available = sum(any(evidence[r['id']]) for r in misses)
        print('Baseline misses with matching reference', available, 'of', len(misses))
        gaps = [matched for r in rows if r['cohort'] == name
                for rank, matched in zip(ranks(r, 'BM25'), evidence[r['id']]) if rank == 51]
        print('Missing methods with matching reference', sum(gaps), 'of', len(gaps))


if __name__ == '__main__':
    audit()
