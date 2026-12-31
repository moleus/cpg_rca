"""Post hoc C2, independent replay checks and held-out profile switches."""
import csv
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from run import ROOT, hashes, save

sys.dont_write_bytecode = True
from src.evaluate import load, trace


def predict(folder):
    for f in ('predict.py','Inspect.java'):
        shutil.copyfile(ROOT/'src'/f, folder/f)
    subprocess.run([sys.executable,'-I','predict.py','input','predicted'],cwd=folder,check=True)
    names = ['predicted/'+n+'.json' for n in ('predictions','edges','docs')]
    save(folder/'prediction-lock.json',hashes(folder,names))


def verify(out, methods):
    data = load(out/'summary.json')
    assert data['coverage']==dict(methods=methods,nonempty_seeds=72,predicted=72,submitted=72)
    pred = load(out/'predicted/predictions.json')
    lock = load(out/'prediction-lock.json')
    assert hashes(out,lock)==lock
    with (out/'cases.csv').open() as f:
        cases = list(csv.DictReader(f))
    assert len(cases)==144
    for m in ['free','fixed']:
        rows = [r for r in cases if r['mode']==m]
        assert len(rows)==len(set(r['qid'] for r in rows))==72
        for arm in 'TCAU':
            ranks = []
            for r in rows:
                p = pred[r['qid']]
                pool = p[m][arm]
                assert len(set(pool))==len(pool)==12
                if m=='fixed':
                    assert set(pool)==set(p['free']['T'])
                rank = (pool+[r['target']]).index(r['target'])+1
                assert int(r[arm])==rank
                ranks.append(rank)
            expected = data[m]['total'][arm]
            assert abs(sum(1/i if i<=12 else 0 for i in ranks)/72-expected['mrr12'])<1e-6
            assert expected['hits']=={str(k):sum(i<=k for i in ranks) for k in (1,3,5,10,12)}
        for pair,deltas in data[m]['paired'].items():
            a,b = pair.split('-')
            for k,delta in deltas.items():
                wins = sum(int(r[a])<=int(k)<int(r[b]) for r in rows)
                losses = sum(int(r[b])<=int(k)<int(r[a]) for r in rows)
                assert delta['wins']==wins and delta['losses']==losses
                assert abs(delta['pp']-100*(wins-losses)/72)<1e-4
    observed = load(out/'trace.json')
    edges = load(out/'predicted/edges.json')
    truth = {(r['entry'],r['target']) for r in cases if r['kind']=='sparse'}
    assert len(truth)==24 and len(observed)==48
    for arm in 'CAU':
        got = {(e['src'],t) for e in edges if arm in e['arms'] for t in e['targets']}
        d = data['edges'][arm]['all']
        assert d['tp']==len(got&truth) and d['fn']==len(truth-got) and d['fp']==len(got-truth)
        assert abs(len(got&truth)/len(got)-d['precision'])<1e-6
        assert abs(len(got&truth)/len(truth)-d['recall'])<1e-6
    assert all(e['arms']=='U' for e in edges if e['state'] in ('conflict','unqualified'))
    assert all(not e['arms'] for e in edges if e['state']=='unresolved')


def run(main, aux):
    aux.mkdir(parents=True)
    verify(main,384)
    freeze = load(main/'freeze.json')
    assert hashes(main,freeze['inputs'])==freeze['inputs']
    assert hashes(ROOT,freeze['sources'])==freeze['sources']
    primary = load(main/'predicted/predictions.json')
    assert load(main/'summary.json')['free']['paired']['A-T']['5']['wins']==11

    slim = aux/'thin'
    t = time.perf_counter()
    shutil.copytree(main/'input',slim/'input')
    application = slim/'input/App.java'
    # Identify by the full 12-method block shape. Preserve singleton SeekHistory.
    reduced,n = re.subn(r'^class \w+History \{\n(?:    public static String [^\n]+\n){12}\}\n',
                        '',application.read_text(),flags=re.M)
    assert n==24
    application.write_text(reduced)
    predict(slim)
    shutil.copytree(main/'heldout',slim/'heldout')
    subprocess.run([sys.executable,'-I',ROOT/'src/evaluate.py',slim],check=True)
    verify(slim,96)
    assert load(slim/'trace.json')==load(main/'trace.json')
    assert load(slim/'predicted/edges.json')==load(main/'predicted/edges.json')
    thin_seconds = time.perf_counter()-t

    alt = aux/'profiles'
    shutil.copytree(main/'input',alt/'input')
    choices = {4:dict(config='south.yaml'),15:dict(profile='west'),
               16:dict(profile='north'),19:dict(profile='west')}
    runs = [dict(c,**choices[c['scene']]) for c in load(main/'heldout/cases.json') if c['scene'] in choices]
    flipped,base = trace(alt,runs),load(main/'trace.json')
    profile_test = []
    for c in runs:
        key = str(c['scene'])+'entry'
        assert flipped[key]!=base[key]
        predictions = primary[c['queries']['sparse']]['free']
        rank = lambda pool,method:pool.index(method)+1 if method in pool else None
        profile_test.append(dict(scene=c['scene'],entry=c['entry'],old=base[key],new=flipped[key],
              ranks={a:[rank(pool,base[key]),rank(pool,flipped[key])] for a,pool in predictions.items()}))

    shuffled = aux/'shuffled'
    shutil.copytree(main/'input',shuffled/'input')
    queries = load(main/'input/queries.json')[::-1]
    mapping = {f'replay{i}':r['qid'] for i,r in enumerate(queries)}
    save(shuffled/'input/queries.json',[dict(qid=k,text=q['text']) for k,q in zip(mapping,queries)])
    predict(shuffled)
    rep = load(shuffled/'predicted/predictions.json')
    assert {mapping[k]:p for k,p in rep.items()}==primary
    assert load(shuffled/'predicted/edges.json')==load(main/'predicted/edges.json')
    save(aux/'checks.json',dict(profile_switch=profile_test, identical_predictions=len(rep),
        c1_verified=True, c2_verified=True, unchanged_executions=48, removed_methods=n*12,
        thin_seconds=thin_seconds))
    print('PASS: C1/C2 endpoints and budgets, edge counts, 48 executions, 4 switches, 72 ID/order checks')


if __name__=='__main__':
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
