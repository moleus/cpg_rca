"""Execute fixtures and evaluate after static predictions have been saved."""
from collections import defaultdict, Counter
import csv
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys
import yaml

ROOT = Path(__file__).resolve().parents[1]
ARMS = 'TCAU'
MODES = ('free','fixed')
PAIRS = ('A-T','C-T','A-C','U-A')
K = (1,3,5,10,12)


def load(path):
    return json.loads(path.read_text())


def save(path, d):
    path.write_text(json.dumps(d, indent=2, sort_keys=True)+'\n')


def csv_file(path, rows):
    with path.open('w',newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def props(p):
    # Independent runtime reader, selecting the scenario's own config file.
    if p.suffix=='.properties':
        return dict(line.split('=',1) for line in p.read_text().splitlines() if line)
    obj = json.loads(p.read_text()) if p.suffix=='.json' else yaml.safe_load(p.read_text())
    pending, flat = list(obj.items()), {}
    while pending:
        k,v = pending.pop()
        if isinstance(v,dict):
            pending.extend((k+'.'+s, x) for s,x in v.items())
        else:
            flat[k] = v
    return flat


def trace(out, cases):
    data = out/'input'
    folder = out/'execution'
    folder.mkdir()
    classes = folder/'classes'
    classes.mkdir()
    subprocess.run(['java','com.sun.tools.javac.Main','-proc:none','-d',classes,
                    data/'App.java',data/'Api.java',ROOT/'design/Oracle.java'],check=True)
    (folder/'classes.txt').write_text(''.join(f.stem+'\n' for f in sorted(classes.glob('*.class'))))
    files = data/'assets'
    resources = ['asset:'+str(p.relative_to(files))+'='+props(p)['renderer']
                 for p in sorted(files.rglob('*')) if p.is_file() and 'renderer' in props(p)]
    execution = []
    for case in cases:
        settings = []
        if case['config']!='-':
            settings = ['setting:'+k+'='+v for k,v in props(files/case['config']).items()]
        for role in ('entry','local'):
            run = [str(case['scene'])+role,case['profile'],case[role],*settings,*resources]
            execution.append('\t'.join(run))
    (folder/'exercise.tsv').write_text('\n'.join(execution)+'\n')
    observed = subprocess.check_output(['java','-cp',classes,'Oracle',folder/'classes.txt',
                                        folder/'exercise.tsv'],text=True)
    result = dict(line.split('\t') for line in observed.splitlines())
    assert len(result)==2*len(cases)
    save(out/'trace.json',result)
    return result


def edge_stats(pairs, actual):
    tp = len(pairs & actual)
    return dict(tp=tp, fp=len(pairs-actual), fn=len(actual-pairs),
                precision=round(tp/len(pairs),6) if pairs else None,
                recall=round(tp/len(actual),6) if actual else None)


def evaluate_edges(cases, observed, edges, path):
    catalog = {c['entry']:c['family'] for c in cases}
    truth = {(c['entry'],observed[str(c['scene'])+'entry']) for c in cases}
    results, rows = {}, []
    for a in ARMS:
        pairs = {(e['src'],t) for e in edges for t in e['targets'] if a in e['arms']}
        results[a] = dict(all=edge_stats(pairs,truth))
        for family in sorted(set(catalog.values())):
            sub = lambda ps: {p for p in ps if catalog.get(p[0])==family}
            results[a][family] = edge_stats(sub(pairs),sub(truth))
        for s,t in sorted(pairs|truth):
            rows.append(dict(arm=a,src=s,dst=t,family=catalog.get(s,'other'),
                             outcome='FN' if (s,t) not in pairs else 'TP' if (s,t) in truth else 'FP'))
    csv_file(path/'edge-audit.csv',rows)
    return results


def paired(rows, group='scene'):
    # Resample whole equal-sized blocks, using the same draws for each endpoint.
    blocks = defaultdict(list)
    for row in rows:
        blocks[row[group]].append(row)
    assert len(set(len(b) for b in blocks.values()))==1
    n = len(blocks)
    rng = random.Random(71023)
    samples = [Counter(rng.choices(range(n),k=n)) for _ in range(10000)]
    results = {}
    for pair in PAIRS:
        a,b = pair.split('-')
        results[pair] = {}
        for k in K:
            diff = [[int(r[a]<=k)-int(r[b]<=k) for r in block] for block in blocks.values()]
            d = [sum(x) for x in diff]
            dist = sorted(sum(d[i]*m for i,m in c.items()) for c in samples)
            pp = lambda z:round(100*z/len(rows),4)
            results[pair][k] = dict(wins=sum(x.count(1) for x in diff),
                losses=sum(x.count(-1) for x in diff),pp=pp(sum(d)),
                ci95=[pp(dist[249]),pp(dist[9749])])
    return results


def rates(rows):
    results = dict(n=len(rows))
    for arm in ARMS:
        hits = {k:sum(r[arm]<=k for r in rows) for k in K}
        results[arm] = dict(hits=hits, mrr12=round(sum(1/r[arm] for r in rows if r[arm]<=12)/len(rows),6))
    return results


def by_report(out, cases, observed, predictions, docs, edges):
    reports = {item['qid']:item['text'] for item in load(out/'input/queries.json')}
    assert len(reports)==len(predictions)==72 and set(reports)==set(predictions)
    summary = dict(coverage=dict(submitted=len(reports), predicted=len(predictions), methods=len(docs),
                                  nonempty_seeds=sum(bool(p['seeds']) for p in predictions.values())))
    all_rows = []
    for mode in MODES:
        rows, turnover = [], {}
        for case in cases:
            for kind,qid in case['queries'].items():
                part = 'local' if kind=='control' else 'entry'
                target = observed[str(case['scene'])+part]
                row = dict(scene=case['scene'],family=case['family'],kind=kind,qid=qid,
                           mode=mode,report=reports[qid],entry=case['entry'],target=target)
                pred = predictions[qid]
                row['seed_rank'] = pred['seeds'].index(case['entry'])+1 if case['entry'] in pred['seeds'] else 0
                assert target in docs
                for arm in ARMS:
                    pool = pred[mode][arm]
                    assert len(pool)==len(set(pool))==12 and set(pool)<=set(docs)
                    if mode=='fixed':
                        assert set(pool)==set(pred['free']['T'])
                    row[arm] = pool.index(target)+1 if target in pool else 13
                rows.append(row)
        assert len(set(r['qid'] for r in rows))==len(predictions)
        for pair in PAIRS:
            a,b = pair.split('-')
            count = [len(set(p[mode][a])-set(p[mode][b])) for p in predictions.values()]
            turnover[pair] = dict(changed_queries=sum(bool(c) for c in count),
                                  total_swaps=sum(count),
                                  truth_entered=sum(r[a]<=12<r[b] for r in rows),
                                  truth_displaced=sum(r[b]<=12<r[a] for r in rows))
        groups = {}
        for g in ('family','kind'):
            groups[g] = {v:rates([r for r in rows if r[g]==v]) for v in sorted(set(r[g] for r in rows))}
        downstream = [r for r in rows if r['kind']!='control']
        reach = dict(n=len(downstream),entry_in_seeds=sum(bool(r['seed_rank']) for r in downstream))
        for a in ARMS:
            reach[a] = sum(any(a in e['arms'] and e['src'] in predictions[r['qid']]['seeds']
                               and r['target'] in e['targets'] for e in edges) for r in downstream)
        summary[mode] = dict(total=rates(rows),paired=paired(rows),by=groups,
                             turnover=turnover,downstream_seed_reach=reach)
        if mode=='free':
            summary['primary_by_family_bootstrap']=paired(rows,'family')['A-T'][5]
        all_rows.extend(rows)
    csv_file(out/'cases.csv',all_rows)
    return summary


def main(out):
    for p,d in load(out/'prediction-lock.json').items():
        assert hashlib.sha256((out/p).read_bytes()).hexdigest()==d
    cases = load(out/'heldout/cases.json')
    assert len(cases)==24
    observed = trace(out,cases)
    files = out/'predicted'
    edges = load(files/'edges.json')
    summary = by_report(out,cases,observed,load(files/'predictions.json'),load(files/'docs.json'),edges)
    summary['edges'] = evaluate_edges(cases,observed,edges,out)
    summary['extraction_states'] = dict(Counter(e['state'] for e in edges))
    save(out/'summary.json',summary)


if __name__=='__main__':
    main(Path(sys.argv[1]))
