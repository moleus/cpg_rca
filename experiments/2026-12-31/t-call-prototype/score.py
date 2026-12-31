"""Join frozen FLOW selections to independent execution observations."""
import csv
import json
from pathlib import Path
import sys


def load(path):
    return json.loads(path.read_text())


def score(work, prefix, observations, output):
    before, after = [load(work / f'{prefix}-{v}.json') for v in ('base', 'treatment')]
    assert before['stats'] == after['stats']
    assert before['sites'].keys() == after['sites'].keys()
    if prefix == 't':
        fallback = load(work / 't-fallback.json')
        for field in ('method_edges', 'roots', 'pipeline'):
            assert fallback[field] == before[field]
        for site, data in fallback['sites'].items():
            assert data['selected'] == before['sites'][site]['selected'] and not data['raw']
    truth = {}
    with observations.open() as f:
        for record in csv.DictReader(f, delimiter='\t'):
            targets = truth.setdefault(record['site'], set())
            if record['body'] != '-':
                targets.add(record['body'])
    assert truth.keys() == after['sites'].keys()
    cases = {}
    for site, right in after['sites'].items():
        left = before['sites'][site]
        for k in ('line', 'caller', 'declared', 'raw', 'pool'):
            assert left[k] == right[k]
        assert right['raw'] and right['selected'] == right['pool'][:2]
        row = dict(right)
        row['observed'] = sorted(truth[site])
        row['baseline'] = left['selected']
        row['serialized_base'] = left['serialized']
        cases[site] = row

    def tally(key, k=None):
        rows = [(set(d[key][:k]), set(d['observed'])) for d in cases.values()]
        return dict(matched=sum(len(a & b) for a, b in rows),
                    returned=sum(len(a) for a, _ in rows),
                    observed=sum(len(b) for _, b in rows),
                    covered=sum(bool(a) for a, _ in rows),
                    exact=sum(a == b for a, b in rows),
                    ambiguous=sum(len(a) > 1 for a, _ in rows),
                    max_returned=max(len(a) for a, _ in rows))

    changes = {label: [] for label in ('improved', 'tied', 'worse')}
    for site, row in cases.items():
        delta = len(truth[site].intersection(row['selected'])) - len(truth[site].intersection(row['baseline']))
        changes['improved' if delta > 0 else 'worse' if delta < 0 else 'tied'].append(site)
    stats = dict(graph=after['stats'], full_name=tally('baseline'), native=tally('selected'),
                 diagnostic_k1=tally('pool', 1), diagnostic_uncapped=tally('pool'),
                 changes=changes, sites=cases)
    for label, src in [('base', before), ('treatment', after)]:
        stats[label] = {k: v for k, v in src.items() if k not in ('sites', 'stats')}
    if prefix == 't':
        stats['without_call_layer_matches_base'] = True
    output.write_text(json.dumps(stats, sort_keys=True, indent=2) + '\n')
    print(prefix, stats['full_name'], stats['native'], changes)


if __name__ == '__main__':
    score(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]))
