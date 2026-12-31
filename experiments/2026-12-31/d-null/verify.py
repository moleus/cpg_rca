"""Standard library replay of the public paired null and multiplicity results."""
import json
import math
from pathlib import Path
import sys
import hashlib


def verify(folder):
    report=json.loads((folder/'summary.json').read_text())
    null=json.loads((folder/'null_hits.json').read_text())
    assert len(set(null))==len(null)
    arms=0
    families=[['planted','popularity','disconnected']]
    if 'mask5' in report:
        families.append(['mask5','mask7'])
    for family in families:
        checks=[]
        for name in family:
            r=report[name]
            assert [x['k'] for x in r['endpoints']]==[1,5,10]
            prev=[0]*399
            for row in r['endpoints']:
                arms+=1
                n=row['n']
                assert n==r['errors']['coverage']+r['errors']['missing']
                assert n==(31 if name.startswith('mask') else 864)
                assert 0<=min(row[x] for x in 'TDG')<=max(row[x] for x in 'TDG')<=r['errors']['coverage']
                leaves=null[name][str(row['k'])]
                assert len(leaves)==399
                assert all(a<=b<=r['errors']['coverage'] for a,b in zip(prev,leaves))
                prev=leaves
                avg=sum(leaves)/399
                tail=sum(x>=row['G'] for x in leaves)
                assert row['tail']==tail and row['p']==(1+tail)/400
                assert math.isclose(row['null_mean_hits'],avg)
                for key,stats in row['tests'].items():
                    a,b=key.split('-')
                    diff=row[a]-(avg if b=='null' else row[b])
                    assert math.isclose(100*diff/n,stats['pp'],abs_tol=1e-10)
                    assert stats['ci95_pp'][0]<=stats['ci95_pp'][1]
                    if b!='null':
                        assert row[a]==stats['win']+stats['both']
                        assert row[b]==stats['loss']+stats['both']
                        assert n==sum(stats[x] for x in ('win','loss','both','neither'))
                checks.append(row)
        top=0
        for i,row in enumerate(sorted(checks,key=lambda x:x['p'])):
            top=max(top,min(1,row['p']*(len(checks)-i)))
            assert math.isclose(top,row['holm'])
            gate=top<=.05 and all(row['tests'][key]['ci95_pp'][0]>0 for key in ('G-T','G-null'))
            assert gate==row['passes']
    assert arms==len(null)*3
    if 'mask5' in report:
        assert report['audit']['real']['permutations']==31*399
        assert report['mask5']['errors']['coverage']<=report['mask7']['errors']['coverage']
    assert report['audit']['toy']['permutations']==72*399
    print('Verified',arms,'endpoints,',arms*399,'paired null totals and',len(families),'Holm families.')


if __name__=='__main__':
    assert __debug__
    assert hashlib.sha256(Path('PROTOCOL.md').read_bytes()).hexdigest() == (
        '192fe771ac37673ddea5e4ea10d86587b02f029cba9d2af2d487a3cc6171da6e')
    verify(Path(sys.argv[1] if len(sys.argv)>1 else 'results'))
