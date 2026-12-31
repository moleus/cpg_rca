"""Offline cross-checks, standard library only. Run without python -O."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
from summarize import ROOT, report, PRIMARY


def obj(name):
    return json.loads((ROOT / (name + '.json')).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify():
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    frame, coverage, seal = obj('frame'), obj('coverage'), obj('seal')
    assert set(frame) == set(coverage['projects'])
    assert sha('PROTOCOL.md') == seal['pinned']['PROTOCOL.md']
    for name, digest in seal['inputs'].items():
        assert sha(name) == digest
    with (ROOT / 'paired.csv').open() as f:
        rows = list(csv.DictReader(f))
    totals = Counter()
    for p, frame_p in frame.items():
        stages = coverage['projects'][p]
        blind, label = stages['blind'], stages.get('label', {})
        totals.update(blind)
        assert frame_p['pool'] + sum(frame_p['exclusions'].values()) == frame_p['n']
        assert min(frame_p['pool'], 200) == frame_p['selected'] == sum(blind.values())
        assert sum(label.values()) == blind.get('ranked', 0)
        cases = [r for r in rows if r['project'] == p]
        for c in ('confirmed', 'proposal'):
            assert sum(r['cohort'] == c for r in cases) == label.get(c, 0)
        assert Counter(r['reason'] for r in cases if r['cohort'] == 'proposal') == stages.get(
            'unconfirmed', {})
    assert all(r['project'] in frame for r in rows)
    assert dict(totals) == seal['status']
    assert all(url.startswith('https://repo.maven.apache.org/maven2/') and
               url.endswith('-sources.jar') and len(meta['sha256']) == 64
               for url, meta in obj('releases').items())
    assert report() == obj('summary')
    for name, block in obj('summary').items():
        print(name, block['n'], 'issues', block['targets'], 'methods')
        for k in ('10', '50'):
            b, a = block['arms']['BM25'][k], block['arms'][PRIMARY][k]
            assert a['hits'] - b['hits'] == a['wins'] - a['losses']
            print('k', k, b['hits'], a['hits'], 'wins/losses', a['wins'], a['losses'])
    print('OK', len(frame), 'projects in frame,', sum(totals.values()), 'selected,',
          totals['ranked'], 'ranked')


if __name__ == '__main__':
    verify()
