"""Outcome settlement only after frozen prediction manifests."""
import csv
import io
import json
import zipfile
from collections import defaultdict
from pathlib import Path
import numpy as np
from graph import N_DRAWS, subseed
from prepare import ARCHIVE, PIN, WORK, sha
from predict import SCENARIOS

CUTS = (1, 5, 10)
MISS = 10**6
BOOT = 5000
RESULTS = Path('results')


def read_predictions(name, count):
    rows = json.loads((WORK/(name+'_pred.json')).read_text())
    assert len(rows) == count
    for r in rows:
        path = WORK/r['file']
        assert sha(path) == r['sha256']
        with np.load(path, allow_pickle=False) as a:
            yield r, a


def assess(ranks, mask, degree, distance, **meta):
    best = (
        ranks[:,mask].min(axis=1).astype(int) if mask.any() else np.full(N_DRAWS+3, MISS))
    assert best.shape == (N_DRAWS+3,)
    return dict(meta, n=len(mask), targets=int(mask.sum()), best=best,
                isolated=bool(mask.any() and not degree[mask].any()),
                reachable=bool(distance[mask].any()))


def real_results():
    assert sha(ARCHIVE) == PIN
    cohort = json.loads((WORK/'cohort.json').read_text())
    with zipfile.ZipFile(ARCHIVE) as z:
        records = {r['key']:r for r in map(json.loads,z.read('test.jsonl').splitlines()) if r.get('group')=='test'}
        assert len(records) == len(cohort) == 31
        for info,a in read_predictions('real',62):
            i = info['i']
            desc = cohort[i]
            rec = records[desc['key']]
            assert rec['available'] == max(rec['receipts']) < min(rec['authored'],rec['committed'])
            assert rec['created'] <= rec['sent'] <= rec['available']
            assert desc['snapshot']==rec['snapshot'] and desc['created']==rec['created']
            truth = {x['id'] for x in rec['truth']}
            assert 1 <= len(truth) <= 10 and not truth.intersection(rec['observed'])
            with np.load(io.BytesIO(z.read('rawdata/'+rec['key']+'.npz')), allow_pickle=False) as ref:
                use = ref['pool'] & info['pool'] > 0
                assert np.array_equal(a['ids'], ref['ids'][use])
                y = np.isin(a['ids'], list(truth))
                assert np.array_equal(y, ref['y'][use])
            yield 'mask'+str(info['pool']), assess(a['ranks'], y, a['degree'], a['distance'],
                    case=i, project='calcite', year=info['year'], anchors=info['anchors'], seed=0)


def toy_results():
    for info,a in read_predictions('toy',72):
        s,p,y = (info[k] for k in ('seed','project','year'))
        for q, ids in enumerate(a['ids']):
            t = a['text'][q, ids]
            deg = a['degree'][ids]
            dist = a['dist'][q,ids]
            assert a['anchor'][q] not in ids
            for j, scenario in enumerate(SCENARIOS):
                weights = np.exp(3*t) * ((dist==1), (1.+deg)**3, (deg==0))[j]
                rng = np.random.default_rng(subseed(4,s,p,y,q,j))
                mask = np.zeros(len(ids), bool)
                if q != 11:  # predeclared outside-pool observation
                    mask[rng.choice(len(ids), p=weights/weights.sum())] = True
                yield scenario, assess(a['ranks'][q], mask, deg, dist, case=q,
                    project=f'{s}-{p}', year=y, anchors=1, seed=s)


def holm(values):
    order = np.argsort(values, kind='stable')
    adj = np.empty(len(values))
    adj[order] = np.minimum(1, np.maximum.accumulate(np.array(values)[order] * np.arange(len(order),0,-1)))
    return adj.tolist()


def ci_cluster(matrix, keys, seed):
    groups, ix = np.unique(keys, return_inverse=True)
    counts = np.bincount(ix)
    totals = np.zeros((len(groups), matrix.shape[1]))
    np.add.at(totals, ix, matrix)
    resample = np.random.default_rng(seed).integers(0,len(groups),size=(BOOT,len(groups)))
    means = totals[resample].sum(1)/counts[resample].sum(1)[:,None]
    return np.quantile(means,[.025,.975],axis=0).T, len(groups)


def pair_counts(a,b):
    return {'win':int((a>b).sum()), 'loss':int((a<b).sum()),
            'both':int(((a==1)&(b==1)).sum()),'neither':int(((a==0)&(b==0)).sum())}


def array_hits(rows, k):
    return (np.stack([r['best'] for r in rows])<=k).astype(int)


def summary(rows,k,seed):
    h = array_hits(rows,k)
    t,d,g = h[:,:3].T
    leaves = h[:,3:]
    n = len(g)
    null = leaves.sum(axis=0)
    assert len(null)==N_DRAWS
    keys = [r['project'] for r in rows]
    if len(set(keys))==1:
        keys=[r['year'] for r in rows]
    diffs = np.column_stack((g-t, d-t, g-d, g-leaves.mean(axis=1)))
    ci,clusters = ci_cluster(diffs, keys, seed)
    tests = {name:dict(pp=average*100, ci95_pp=(bounds*100).tolist())
             for name,average,bounds in zip(('G-T','D-T','G-D','G-null'),diffs.mean(0),ci)}
    for name,pair in [('G-T',(g,t)), ('D-T',(d,t)), ('G-D',(g,d))]:
        tests[name].update(pair_counts(*pair))
    return dict(k=k, n=n, clusters=clusters, T=int(t.sum()), D=int(d.sum()), G=int(g.sum()),
        null_mean_hits=float(null.mean()), null_hits_q025_50_975=np.quantile(null,[.025,.5,.975]).tolist(),
        null_minus_T_pp_q025_50_975=np.quantile((null-t.sum())*100/n,[.025,.5,.975]).tolist(),
        tail=int((null>=g.sum()).sum()), p=float((1+(null>=g.sum()).sum())/(1+N_DRAWS)), tests=tests)


def slice_stats(rows):
    a = array_hits(rows,10)
    return dict(n=len(rows), eligible=sum(r['targets']>0 for r in rows),
                T=int(a[:,0].sum()), D=int(a[:,1].sum()), G=int(a[:,2].sum()),
                null_mean_hits=float(a[:,3:].sum(0).mean()),
                paired=pair_counts(a[:,2],a[:,0]))


def diagnostics(rows):
    h = array_hits(rows,10)
    losses = h[:,0]>h[:,2]
    targets = np.array([r['targets']>0 for r in rows])
    near = np.array([r['reachable'] for r in rows])
    anchors = np.array([r['anchors']>0 for r in rows])
    return dict(candidates=sum(r['n'] for r in rows), coverage=int(targets.sum()),
                missing=int((~targets).sum()), no_anchor=int((~anchors).sum()),
                all_targets_isolated=sum(r['isolated'] for r in rows),
                covered_none_within_two=int((targets&~near).sum()),
                covered_none_within_two_G_miss=int((targets&~near&~h[:,2].astype(bool)).sum()),
                lost_T_hits_outside_two=int((losses&~near).sum()),
                covered_G_miss=int((targets & (h[:,2]==0)).sum()))


def write_csv(path, rows):
    with path.open('w', newline='') as f:
        writer=csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def audit_info(paths):
    audits=[]
    for p in paths:
        with np.load(p) as a:
            audits.append(a['audit'][1:])
    x=np.concatenate(audits)
    return dict(graphs=len(audits), permutations=len(x),
                acceptance_range=[float(x[:,0].min()), float(x[:,0].mean()), float(x[:,0].max())],
                overlap_range=[float(x[:,1].min()), float(x[:,1].mean()), float(x[:,1].max())])


def evaluate(toy_only=False):
    results = Path("toy-results") if toy_only else RESULTS
    sources = {"toy": toy_results} if toy_only else {"real": real_results, "toy": toy_results}
    assert __debug__
    for block in sources:
        assert (WORK/(block+'_pred.json')).exists()
    results.mkdir(exist_ok=True)
    report = {}
    counts, detail, ranks = [], [], {}
    for family,source in sources.items():
        datasets=defaultdict(list)
        for group,r in source():
            datasets[group].append(r)
        tests=[]
        for j,(group,rows) in enumerate(datasets.items()):
            stats = [summary(rows,k,subseed(5, int(family=='real'), j, k)) for k in CUTS]
            tests.extend(stats)
            info = dict(errors=diagnostics(rows), endpoints=stats)
            if family=='real':
                info['folds']={str(y)+'-'+str(y+1):slice_stats([r for r in rows if y<=r['year']<=y+1])
                               for y in (2018,2020,2022)}
                info['omit_year']={str(y):slice_stats([r for r in rows if r['year']!=y])
                                   for y in range(2018,2024)}
            else:
                info['seeds']={str(s):slice_stats([r for r in rows if r['seed']==s])
                               for s in sorted({r['seed'] for r in rows})}
            ranks[group]=np.stack([r['best'] for r in rows])
            report[group]=info
            for r in rows:
                detail.append(dict(group=group, **{k:v for k,v in r.items() if k!='best'},
                       **{name:int(r['best'][j]) for j,name in enumerate(('T','D','G'))},
                       null_top10=float((r['best'][3:]<=10).mean())))
            for k in CUTS:
                h=array_hits(rows,k)
                for b in range(N_DRAWS):
                    z=h[:,3+b]
                    counts.append(dict(group=group,k=k,draw=b+1,hits=int(z.sum()),
                        delta_T=int(z.sum()-h[:,0].sum()),delta_D=int(z.sum()-h[:,1].sum()),
                        delta_G=int(z.sum()-h[:,2].sum()),**pair_counts(z,h[:,0])))
        for t,adj in zip(tests,holm([t['p'] for t in tests])):
            t['holm']=adj
            t['passes']=bool(adj<=.05 and t['tests']['G-T']['ci95_pp'][0]>0
                             and t['tests']['G-null']['ci95_pp'][0]>0)
    report['audit']={'toy':audit_info([WORK/r['file'] for r in json.loads((WORK/'toy_pred.json').read_text())])}
    locks=['toy_pred']
    if not toy_only:
        report['audit']['real']=audit_info([WORK/f'dist{i:02}.npz' for i in range(31)])
        locks += ['real_pred','cohort']
    report['locks']={name:sha(WORK/(name+'.json')) for name in locks}
    prefix='toy_' if toy_only else ''
    (results/'summary.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    public_null={k:{str(c):(a[:,3:]<=c).sum(0).tolist() for c in CUTS}
                 for k,a in ranks.items()}
    (results/'null_hits.json').write_text(json.dumps(public_null,separators=(',',':'))+'\n')
    write_csv(WORK/(prefix+'null.csv'),counts)
    write_csv(WORK/(prefix+'case_trace.csv'),detail)
    np.savez_compressed(WORK/(prefix+'best_ranks.npz'),**ranks)
    print('summary', sha(results/'summary.json'))


if __name__ == '__main__':
    import sys
    assert sys.argv[1:] in ([], ["toy"])
    evaluate(bool(sys.argv[1:]))
