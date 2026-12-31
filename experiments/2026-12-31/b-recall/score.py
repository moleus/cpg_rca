"""Open labels only after an integrity-checked prediction ledger exists."""
from collections import Counter
import csv
from datetime import datetime
import json
from pathlib import Path
import platform
import random
import resource
import statistics
import time
from zipfile import ZipFile

from acquire import BUNDLE, D4J, PRIVATE, PROJECTS, PROTOCOL, persist, pick, sha
from labels import Rejected, truth
from retrieval import ARMS, BUDGET, decode

TOP = (1,5,10,50)
OUT = Path('results')
PRIMARY = ARMS[-1]
BASE = ARMS[0]


def indicators(prediction, gold):
    y = set(gold)
    baseline = set(prediction['order'][BASE])
    out = {}
    for arm, order in prediction['order'].items():
        selected = set(order)
        promotions = set(prediction['promotions'][arm])
        out[arm] = {
            'first':next((j+1 for j,i in enumerate(order) if i in y),BUDGET+1),
            'targets':len(selected & y), 'false':len(selected-y),
            'added':len(selected-baseline), 'added_false':len(selected-baseline-y),
            'added_true':len((selected-baseline)&y), 'lost_true':len((baseline-selected)&y),
            'promoted':len(promotions),'promoted_false':len(promotions-y),
            'order_changed':int(order != prediction['order'][BASE]),
            'top10_changed':int(set(order[:10]) != set(prediction['order'][BASE][:10]))}
    return out


def describe(rows):
    n = len(rows)
    if not n:
        return {'n':0}
    targets = sum(r['n_gold'] for r in rows)
    out = {'n':n, 'targets':targets, 'arms':{}}
    for arm in ARMS:
        m = [r['scores'][arm] for r in rows]
        metrics = {k:sum(x[k] for x in m) for k in m[0] if k!='first'}
        metrics['micro_recall50_pct'] = round(100*metrics['targets']/targets,3)
        metrics['macro_recall50_pct'] = round(100*statistics.mean(
            x['targets']/r['n_gold'] for x,r in zip(m,rows)),3)
        for k in TOP:
            hit = [x['first'] <= k for x in m]
            base = [r['scores'][BASE]['first'] <= k for r in rows]
            wins = sum(a and not b for a,b in zip(hit,base))
            losses = sum(b and not a for a,b in zip(hit,base))
            metrics[f'at{k}'] = dict(hits=sum(hit), pct=round(100*sum(hit)/n,3),
                                     delta_pp=round(100*(wins-losses)/n,3),
                                     wins=wins,losses=losses,
                                     missed_by_both=sum(not (a or b) for a,b in zip(hit,base)))
        out['arms'][arm] = metrics
    return out


def inference(projects, overall):
    groups = [v for v in projects.values() if v['n']]
    m = len(groups)
    rng = random.Random(20261231)
    draws = [rng.choices(range(m),k=m) for _ in range(10_000)]
    for arm in ARMS:
        for k in TOP:
            name = 'at'+str(k)
            delta = [p['arms'][arm][name]['hits']-p['arms'][BASE][name]['hits'] for p in groups]

            def difference(indices):
                return 100*sum(delta[i] for i in indices)/sum(groups[i]['n'] for i in indices)

            values = sorted(difference(indices) for indices in draws)
            leave = [difference([i for i in range(m) if i!=j]) for j in range(m)] if m>1 else []
            point = overall['arms'][arm][name]
            point['ci95_pp'] = [round(values[i],3) for i in (249,9749)]
            if leave:
                point['leave_one_project_out_pp'] = [round(min(leave),3),round(max(leave),3)]


def write_csv(path, rows):
    with path.open('w',newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows, all_rows):
    eligible = describe(rows)
    bygroup = {p:describe([r for r in rows if r['project']==p]) for p in PROJECTS}
    inference(bygroup, eligible)
    slices = {key:describe([r for r in rows if fn(r)]) for key,fn in {
        'with_anchors':lambda r:r['anchors'], 'without_anchors':lambda r:not r['anchors'],
        'no_insertion':lambda r:not r['insertions'], 'one_method':lambda r:r['n_gold']==1,
        'no_signal':lambda r:not r['signals'], 'snapshot_before_report':lambda r:r['early'],
        'report_before_snapshot':lambda r:not r['early']}.items()}
    public = []
    for r in rows:
        rec = {'case':r['key'][:12], 'project':r['project'], 'n_methods':r['methods'],
               'n_gold':r['n_gold'], 'anchors':int(r['anchors']),
               'has_gap':int(bool(r['insertions'])), 'signals':'|'.join(r['signals'])}
        for a in ARMS:
            rec.update({a+'_'+k:v for k,v in r['scores'][a].items()})
        public.append(rec)
    write_csv(OUT/'paired.csv', public)
    persist(OUT/'summary.json', dict(overall=eligible,by_project=bygroup,slices=slices))
    counts = {p:dict(Counter(r['status'] for r in all_rows if r['project']==p)) for p in PROJECTS}
    coverage = dict(selected=len(all_rows), status=Counter(r['status'] for r in all_rows),
                    per_project=counts, eligible=len(rows),
                    n_rewound=sum(bool(r['rewound']) for r in rows),
                    n_early=sum(r['early'] for r in rows),
                    n_anchor=sum(r['anchors'] for r in rows),
                    n_signal=sum(bool(r['signals']) for r in rows),
                    signal_types=Counter(k for r in rows for k in r['signals']),
                    inputs=dict(protocol_sha256=PROTOCOL,defects4j=D4J),
                    data_hash=sha('\n'.join(r['key']+r['buggy']+r['query_sha']+
                                           r['patch_sha']+r['rank_sha'] for r in rows).encode()),
                    per_issue={key:{'sum':sum(vals),'min':min(vals),'max':max(vals),
                                    'median':statistics.median(vals)}
                               for key in ('java_files','unparsed','methods','n_gold','hunks',
                                           'relocated','insertions')
                               if (vals:=[r[key] for r in rows])})
    persist(OUT/'coverage.json', coverage)
    return eligible


def evaluate():
    start = time.perf_counter()
    OUT.mkdir(exist_ok=True)
    data = (PRIVATE/'blind.json').read_bytes()
    digest = (PRIVATE/'blind.sha256').read_text().strip()
    assert sha(data) == digest
    blind = json.loads(data)
    assert sha(Path('retrieval.py').read_bytes()) == blind['ranker']
    assert sha(Path('predict.py').read_bytes()) == blind['predictor']
    records = blind['rows']
    assert sorted(r['key'] for r in records) == sorted(r['key'] for r in pick())
    for r in records:
        if r['status'] == 'ranked':
            assert sha((PRIVATE/r['issue']/'prediction.json').read_bytes()) == r['pred_sha']
    rows, times = [], []
    with ZipFile(BUNDLE) as z:
        prefix = z.namelist()[0].split('/')[0]
        for r in records:
            if r['status'] != 'ranked':
                continue
            root = PRIVATE/r['issue']
            assert sha((root/'code.zip').read_bytes()) == r['zip_sha']
            pred = json.loads((root/'prediction.json').read_text())
            times.append(dict(parse=r['parse_ms'], **pred['ms']))
            path = f"{prefix}/framework/projects/{r['project']}/patches/{r['bug']}.src.patch"
            if path not in z.namelist():
                r['status'] = 'missing_patch'
                continue
            patch = z.read(path)
            r['patch_sha'] = sha(patch)
            try:
                gold, info = truth(root/'code.zip',decode(patch),pred['universe'])
            except Rejected as e:
                r['status'] = 'label_'+str(e)
                continue
            signals = sorted(pred['signals'][PRIMARY])
            anchors = bool(set(signals) & {'stack','file_line','symbol','diagnostic'})
            ranks = sha(json.dumps(pred['order'], sort_keys=True).encode())
            r.update(info,status='eligible',n_gold=len(gold),signals=signals,anchors=anchors,
                     scores=indicators(pred,gold),rank_sha=ranks,
                     early=datetime.fromisoformat(r['snapshot']) < datetime.fromisoformat(r['created']))
            rows.append(r)
            persist(root/'gold.json',gold)
    persist(PRIVATE/'evaluated.json', records)
    print(Counter(r['status'] for r in records))
    if not rows:
        raise RuntimeError('No valid aligned labels')
    metrics = summarize(rows, records)
    ms = {}
    for k in times[0]:
        vals = sorted(r[k] for r in times)
        ms[k] = {'median':round(statistics.median(vals),3),'p95':round(vals[int(.95*(len(vals)-1))],3),
                 'total':round(sum(vals),3)}
    runtime = dict(n_ranked=len(times), python=platform.python_version(),ms=ms,
                   blind_sha256=digest,ranking_seconds=round(blind['wall_sec'],3),
                   ranking_peak_kib=blind['peak_rss_kib'],
                   scoring_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   scoring_seconds=round(time.perf_counter()-start,3))
    persist(OUT/'runtime.json', runtime)
    for a,v in metrics['arms'].items():
        print(a, v['at10'], v['at50'])


if __name__ == '__main__':
    evaluate()
