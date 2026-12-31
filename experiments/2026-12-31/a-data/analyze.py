"""Aggregate the sealed paired experiment. Never use replay results to rescore."""
from pathlib import Path
import math, json, statistics, re
from acquire import save,sha
from labels import verify
def read(name):return json.loads(Path(name).read_text())

def wilson(x,n):
    if not n:return None
    z=1.959963984540054
    p=x/n;d=1+z*z/n
    h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))
    return [round(100*(p+z*z/(2*n)+s*h)/d,4) for s in (-1,1)]

def upper(x,n):
    if x==n:return 1.
    l,r=0.,1.
    for _ in range(70):
        p=(l+r)/2
        prob=sum(math.comb(n,i)*p**i*(1-p)**(n-i) for i in range(x+1))
        if prob>.0125:l=p
        else:r=p
    return (l+r)/2

def ci(w,l,n):
    return [round(100*(1-upper(n-w,n)-upper(l,n)),4),
            round(100*(upper(w,n)+upper(n-l,n)-1),4)]

def paired(rows,k):
    n=len(rows)
    if n==0:return None
    pairs=[(r['text']<=k,r['graph']<=k) for r in rows]
    both=pairs.count((True,True));w=pairs.count((False,True));l=pairs.count((True,False))
    return dict(n=n,text=l+both,graph=w+both,both=both,neither=n-w-l-both,graph_only=w,text_only=l,
                delta_pp=round(100*(w-l)/n,4),ci95_pp=ci(w,l,n))

def replay_check(i):
    log=Path(f'audit/later-run-{i}.log')
    if not log.is_file():return False,False
    header,error=Path(f'buggy/{i}/trigger_tests.txt').read_text().splitlines()[:2]
    cls,method=header[4:].split('::')
    marker='1) '+method+'('+cls+')'
    lines=[line[len(marker):] for line in log.read_text().splitlines() if line.startswith(marker)]
    return (len(lines)==1 and lines[0].split(':')[0]==error.split(':')[0],lines==[error])

def case(i):
    pred=read(f'predictions/{i}.json');g=read(f'gold/{i}/targets.json')
    assert all(not f['unmatched'] for f in g['files'])
    size=pred['pool']; methods=pred['methods']
    for k in ('text','graph'):assert sorted(m[k] for m in methods)==list(range(1,size+1))
    gold=[m for m in methods if m['symbol'] in g['symbols']]
    assert len(gold)==len(g['symbols'])>0
    replay,exact=replay_check(i)
    return dict(id=i,pool=size,edges=pred['edges'],connected=pred['connected'],prod_frames=pred['production_frames'],
                line_hits=pred['aligned_frames'],targets=len(gold),text=min(m['text'] for m in gold),
                graph=min(m['graph'] for m in gold),strict=read('audit/checks.json')[str(i)]['status'],
                replay_type=replay,replay_headline=exact,blobs_ok=all(f['blob_verified'] for f in g['files']),
                estimated_hunks=sum(len(f['isolated']) for f in g['files']))

def times():
    def total(kind):return round(sum(read(p)['curl_s'] for p in Path('records',kind).glob('*.json')),4)
    def sumtimes(path):return round(sum(r['seconds'] for r in read(path).values()),4)
    def run(path):return round(sum(read(path).values()),4)
    return dict(buggy_download=total('buggy'),gold_download=total('gold'),junit_download=total('runtime'),
        index=round(sum(float(s.split('\t')[-1]) for s in Path('build/index-time.tsv').read_text().splitlines()),4),
        score=run('build/scoring-times.json'),labels=run('build/labels-time.json'),
        historical=sumtimes('audit/checks.json'),supplement=sumtimes('audit/later.json'))

def summary(rows):
    n=len(rows)
    sub={'archive':rows,'strict':[r for r in rows if r['strict']=='failure_matched'],
         'production_frame':[r for r in rows if r['prod_frames']>0],
         'no_production_frame':[r for r in rows if not r['prod_frames']],
         'drop_blob_warning':[r for r in rows if r['blobs_ok']],
         'replay_type':[r for r in rows if r['replay_type']],
         'replay_headline':[r for r in rows if r['replay_headline']]}
    return dict(coverage={k:dict(n=n,count=len(v),wilson95_pct=wilson(len(v),n)) for k,v in sub.items()},
        paired={k:{str(t):paired(v,t) for t in (1,5,10)} for k,v in sub.items()},
        rank_changes=dict(improved=sum(r['text']>r['graph'] for r in rows),
                          tied=sum(r['text']==r['graph'] for r in rows),
                          worse=sum(r['text']<r['graph'] for r in rows)),
        observations=rows,seconds=times(),seal_sha256=sha(Path('SEAL.json').read_bytes()))

if __name__=='__main__':
    verify()
    rows=[case(i) for i in range(1,11)]
    obj=summary(rows)
    save('results.json',obj)
    for k in ['coverage','rank_changes','seconds']:print(k,obj[k])
    print(obj['paired']['archive'])
