"""Evaluate source-derived log-to-RPC catalogs against paired windows from RCAEval."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from eval.rca_flow_projection import graph_scores
from eval.rca_rank import SIGNALS, fuse, log_scores, profiles, rank_bounds
from eval.rca_rank_benchmark import load_windows

REV = '8b6c06a7a15bcecdbf70b611a13b789c5925dc17'
BASE = 'https://huggingface.co/datasets/phamquiluan/RCAEval/resolve/' + REV


def fetch(cache, name):
    path = cache / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix('.part')
        subprocess.run(['curl', '-fsSL', '--retry', '3', '--max-time', '180',
                        BASE + '/' + name, '-o', str(part)], check=True)
        part.replace(path)
    return path


def dominant_rivals(channels):
    """For each service, find rivals at least as strong on every independent vote."""
    votes = [fuse([c]) for c in channels]
    services = set().union(*(v.keys() for v in votes))
    return {s: sorted(t for t in services if t != s and
                      all(v.get(t, 0) >= v.get(s, 0) for v in votes))
            for s in services}


def alternatives(channels):
    """Combine the same positive signals with two fixed, label-free scaling rules."""
    percentile, strongest = {}, {}
    for channel in channels:
        ordered = sorted((v for v in channel.values() if v > 0), reverse=True)
        for service, value in channel.items():
            if value <= 0:
                continue
            # Ties share one percentile, the maximum receives one vote.
            vote = 1 - ordered.index(value) / len(ordered)
            percentile[service] = percentile.get(service, 0) + vote
            strongest[service] = max(strongest.get(service, 0), value / ordered[0])
    return percentile, strongest


def calculate(catalogs, before, after):
    logs = log_scores(profiles(before, after))
    direct = [logs[k] for k in SIGNALS]
    scores = {'logs': fuse(direct)}
    signals = {}
    weights = {}
    rivals = {}
    for mode, catalog in catalogs.items():
        broad, scoped, links = graph_scores(catalog, before, after)
        scores[mode] = fuse([*direct, scoped])
        if mode == 'registered_flow':
            signals['all_registered'] = {k: [] for k in broad}
            scores['all_registered'] = fuse([*direct, broad])
            scores['percentile_sum'], scores['max_normalized'] = alternatives([*direct, scoped])
            vote = fuse([scoped])
            rivals = dominant_rivals([*direct, scoped])
            for w in (0, 0.25, 0.5, 1, 2, 4):
                weights[str(w)] = {s: scores['logs'].get(s, 0) + w * vote.get(s, 0)
                                   for s in scores['logs'].keys() | vote.keys()}
        signals[mode] = {svc: sorted({(x['symptom_service'], x['call_id']) for x in reasons})
                         for svc, reasons in links.items()}
    return scores, signals, weights, rivals


def assess(case, dataset, path, catalogs, offset):
    before, after = load_windows(path, int(case['inject_time']) + offset)
    scores, links, weights, rivals = calculate(catalogs, before, after)
    label = case['root_cause_service']
    return {'id': case['case'], 'dataset': dataset, 'offset': offset, 'gold': label,
            'sha256': sha256(path.read_bytes()).hexdigest(),
            'counts': [sum(n for _, _, n in window) for window in (before, after)],
            'rank': {k: rank_bounds(s, label) for k, s in scores.items()},
            'links': links, 'dominant_rivals': rivals.get(label), 'weights': {k: rank_bounds(s, label) for k,s in weights.items()}}


def summarize(rows):
    summary = {}
    for method in rows[0]['rank']:
        n = len(rows)
        ranks = [r['rank'][method][1] for r in rows if r['rank'][method]]
        route_key = 'registered_flow' if method in ('percentile_sum','max_normalized') else method
        active = [r for r in rows if r['links'].get(route_key)]
        def reciprocal(row, key):
            rank = row['rank'][key]
            return 1 / rank[1] if rank else 0
        delta = [reciprocal(r, method) - reciprocal(r, 'logs') for r in rows]
        summary[method] = dict(n=n, active=len(active), gold_rpc=sum(r['gold'] in r['links'][route_key] for r in active),
                               candidates_with_gold=len(ranks), first=sum(h == 1 for h in ranks),
                               top3=sum(h <= 3 for h in ranks), mrr=round(sum(1/h for h in ranks)/n,5),
                               better=sum(d>0 for d in delta), worse=sum(d<0 for d in delta))
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache', type=Path, required=True)
    p.add_argument('--dataset', choices=['RE2-OB','RE3-OB'], required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--offset', type=int, default=0)
    args = p.parse_args()
    if (args.cache / 'cases.csv').exists():
        with (args.cache / 'cases.csv').open() as f:
            cases = list(csv.DictReader(f))
    else:
        import pyarrow.parquet as pq
        cases = pq.read_table(fetch(args.cache, 'cases.parquet')).to_pylist()
    cases = [c for c in cases if c['dataset'] == args.dataset]
    if len(cases) != {'RE2-OB':90,'RE3-OB':30}[args.dataset]:
        raise ValueError('incomplete dataset')
    catalog = json.loads(Path(__file__).with_name('catalog.json').read_bytes())['variants']
    with ThreadPoolExecutor(4) as pool:
        paths = pool.map(lambda c: fetch(args.cache,c['case'] + '/logs.parquet'), cases)
        rows = [assess(c,args.dataset,path,catalog,args.offset) for c,path in zip(cases,paths)]
    summary = summarize(rows)
    missing = sum(r['dominant_rivals'] is None for r in rows)
    dominated = sum(bool(r['dominant_rivals']) for r in rows)
    print('BOUND ' + json.dumps(dict(offset=args.offset, n=len(rows), missing=missing,
          dominated=dominated, upper_unique_first=len(rows)-missing-dominated)))
    for w in rows[0]['weights']:
        ranks = [r['weights'][w][1] for r in rows if r['weights'][w]]
        print('WEIGHT ' + json.dumps(dict(offset=args.offset, weight=w, n=len(rows),
             first=sum(h==1 for h in ranks), top3=sum(h<=3 for h in ranks),
             mrr=round(sum(1/h for h in ranks)/len(rows),5))))
    args.output.write_text(json.dumps({'revision':REV, 'summary':summary, 'cases':rows}, indent=1) + '\n')
    # Keep compact per-case audit evidence available in logs after artifacts expire.
    for row in rows:
        digest_row = dict(id=row['id'], offset=row['offset'], gold=row['gold'], sha256=row['sha256'],
                          worst={k: bounds[1] if bounds else None for k,bounds in row['rank'].items()},
                          weights={k: bounds[1] if bounds else None for k,bounds in row['weights'].items()},
                          rivals=row['dominant_rivals'])
        print('CASE ' + json.dumps(digest_row, separators=(',', ':')))
    print('TRANSFER ' + json.dumps(summary))


if __name__ == '__main__':
    main()
