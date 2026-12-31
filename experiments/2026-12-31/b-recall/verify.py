"""Offline cross-check of exported paired outcomes. Requires no source downloads."""
import csv
from itertools import product
import json
from pathlib import Path

from acquire import PROTOCOL, sha
from score import ARMS, TOP, PRIMARY, BASE, BUDGET, describe, inference


def check(folder):
    coverage = json.loads((folder/'coverage.json').read_text())
    raw = list(csv.DictReader((folder/'paired.csv').open()))
    assert len(raw) == coverage['eligible'] == coverage['status']['eligible']
    assert sum(coverage['status'].values()) == coverage['selected']
    keys = {r['case'] for r in raw}
    assert len(keys)==len(raw)
    assert sum(int(r['n_gold']) for r in raw)==coverage['per_issue']['n_gold']['sum']
    rows = []
    for r in raw:
        assert len(r['case'])==12 and int(r['case'],16)>=0
        fields = {}
        for arm in ARMS:
            fields[arm] = {k[len(arm)+1:]:int(v) for k,v in r.items()
                           if k.startswith(arm+'_') and
                           not any(k.startswith(a+'_') and len(a)>len(arm) for a in ARMS)}
            x = fields[arm]
            assert x['targets']+x['false']==BUDGET
            assert x['targets']<=int(r['n_gold'])
            assert x['targets']==fields[BASE]['targets']+x['added_true']-x['lost_true']
            assert x['added']==x['added_true']+x['added_false']
            assert x['promoted_false']<=x['promoted']<=15
            assert 0 < x['first'] <= BUDGET+1
            assert (x['first']<=BUDGET)==bool(x['targets'])
            assert (x['first']==1)==(fields[BASE]['first']==1)
        rows.append(dict(project=r['project'],n_gold=int(r['n_gold']),scores=fields))
    byproject = {p:describe([x for x in rows if x['project']==p]) for p in coverage['per_project']}
    for p,s in byproject.items():
        assert s['n']==coverage['per_project'][p].get('eligible',0)
    overall = describe(rows)
    inference(byproject,overall)
    summary = folder/'summary.json'
    if summary.exists():
        reported = json.loads(summary.read_text())
        assert overall == reported['overall'] and byproject == reported['by_project']
    print(folder, 'n',len(rows),'groups',len([p for p in byproject.values() if p['n']]))
    for arm in ARMS:
        a = overall['arms'][arm]
        print(arm, *[a[f'at{k}']['hits'] for k in TOP], 'added_unlabeled', a['added_false'])
    for k in ('at10','at50'):
        deltas = [v['arms'][PRIMARY][k]['hits']-v['arms'][BASE][k]['hits']
                  for v in byproject.values() if v['n']]
        obs = abs(sum(deltas))
        tail = sum(abs(sum(s*d for s,d in zip(signs,deltas)))>=obs
                   for signs in product([-1,1],repeat=len(deltas)))
        print(k,overall['arms'][PRIMARY][k], 'diagnostic two-sided project sign-flip p',
              tail/2**len(deltas))
    return keys


if __name__ == '__main__':
    assert sha(Path('PROTOCOL.md').read_bytes())==PROTOCOL
    first = check(Path('results'))
    second = check(Path('results/replication'))
    assert first.isdisjoint(second)
