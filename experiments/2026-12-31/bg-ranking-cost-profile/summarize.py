"""Summarize only complete paired trials. All wall/CPU units are milliseconds."""
import argparse
import csv
from io import StringIO
import json
from pathlib import Path
from statistics import median

from bench import BATCHES, MODES, TRIALS

N = 16
REPS = range(1, TRIALS+1)
VARIANTS = ('flat', 'full')
FIELDS = ('load_ns', 'model_ns', 'warm_ns', 'feature_ns', 'rank_ns', 'total_ns', 'cpu_ns',
          'feature_yes_ns', 'feature_no_ns', 'rank_yes_ns', 'rank_no_ns', 'entry_kib',
          'baseline_kib', 'ready_kib', 'final_kib', 'peak_kib')
DESIGN = [(m, v, b) for m in (*MODES, 'rank') for v in VARIANTS for b in BATCHES]
DESIGN += [(m, 'features', N) for m in MODES]


def require(value):
    if not value:
        raise ValueError('Incomplete or inconsistent measurements')


def read(path):
    with path.open() as h:
        return [{k: v if k in ('mode', 'variant') else int(v) for k, v in row.items()}
                for row in csv.DictReader(h)]


def validate(builds, runs):
    require([r['rep'] for r in builds] == list(REPS))
    for r in builds:
        require(r['total_ns'] == sum(r[x+'_ns'] for x in ('read', 'parse', 'graph')))
        require(r['peak_kib'] >= r['baseline_kib'] > 0)
    index, pairs = {}, {}
    for r in runs:
        k = r['rep'], r['mode'], r['variant'], r['batch']
        require(k not in index and all(r[x] >= 0 for x in FIELDS))
        require(r['total_ns'] == r['feature_ns'] + r['rank_ns'] > 0)
        require(r['cpu_ns'] > 0 and r['load_ns'] > 0)
        require((r['mode'] == 'rank') == (r['feature_ns'] == 0))
        require((r['variant'] == 'features') == (r['rank_ns'] == 0))
        require((r['warm_ns'] > 0) == r['mode'].endswith('hot'))
        require(r['feature_yes_ns'] + r['feature_no_ns'] <= r['feature_ns'])
        require(r['rank_yes_ns'] + r['rank_no_ns'] == (r['rank_ns'] if r['batch'] == 1 else 0))
        require(r['peak_kib'] >= max(r[x] for x in ('baseline_kib','entry_kib','ready_kib','final_kib')) > 0)
        index[k] = r
        pairs.setdefault((k[0], r['pair']), []).append(r)
    require(set(index) == {(i, *key) for i in REPS for key in DESIGN})
    for a, b in pairs.values():
        require({a['side'], b['side']} == {0, 1} and a['batch'] == b['batch'])
        if a['variant'] == 'features':
            require(b['variant'] == 'features' and a['mode'].replace('stock', 'cache') == b['mode'])
        else:
            require((a['variant'], b['variant']) == VARIANTS and a['mode'] == b['mode'])
    return index


def label(key):
    return '/'.join(map(str, key))


def contrasts():
    for m in (*MODES, 'rank'):
        for b in BATCHES:
            yield 'full-flat', (m, 'flat', b), (m, 'full', b)
    for v in (*VARIANTS, 'features'):
        for b in (BATCHES if v != 'features' else [N]):
            for state in ('cold', 'hot'):
                yield 'cache-stock', ('stock-'+state, v, b), ('cache-'+state, v, b)
            for scheme in ('stock', 'cache'):
                yield 'hot-cold', (scheme+'-cold', v, b), (scheme+'-hot', v, b)
    for m in (*MODES, 'rank'):
        for v in VARIANTS:
            for b in BATCHES[1:]:
                yield 'batch-1', (m, v, 1), (m, v, b)


def summarize(builds, runs):
    ix = validate(builds, runs)
    summary, deltas, amort = [], [], []
    for m, v, b in DESIGN:
        rs = [ix[i, m, v, b] for i in REPS]
        def med(field, divisor=N*1e6):
            return median(r[field] for r in rs) / divisor
        total = [r['total_ns'] / (N*1e6) for r in rs]
        row = dict(mode=m, variant=v, batch=b, reps=len(rs), min_ms=min(total),
                   total_ms=median(total), max_ms=max(total), cpu_ms=med('cpu_ns'),
                   feature_ms=med('feature_ns'), rank_ms=med('rank_ns'),
                   load_ms=med('load_ns', 1e6), model_ms=med('model_ns', 1e6) if v != 'features' else '',
                   warm_trace_ms=med('warm_ns', 1e6), baseline_mib=med('baseline_kib', 1024),
                   ready_mib=med('ready_kib', 1024), peak_mib=med('peak_kib', 1024),
                   max_peak_mib=max(r['peak_kib'] for r in rs)/1024)
        for phase in ('feature', 'rank'):
            for tag in ('yes', 'no'):
                f = phase+'_'+tag
                value = med(f+'_ns', N*0.5e6)
                row[f+'_ms'] = value if value else ''
        summary.append(row)
        if v != 'features' and m != 'rank':
            # Paired estimate for one resident snapshot reused for Q requests.
            for q in (16, 160, 1600):
                charges = [(builds[i-1]['total_ns'] + r['model_ns'] + r['warm_ns']) / q
                           for i, r in enumerate(rs, 1)]
                all_in = [(r['total_ns']/N + charge)/1e6 for r, charge in zip(rs, charges)]
                amort.append(dict(mode=m, variant=v, batch=b, requests=q,
                                  setup_ms_each=median(charges)/1e6,
                                  resident_ms_each=median(all_in)))
    for kind, a, b in contrasts():
        def diff(field, div=N*1e6):
            return [(ix[i, *b][field] - ix[i, *a][field])/div for i in REPS]
        dt = diff('total_ns')
        deltas.append(dict(contrast=kind, first=label(a), second=label(b), lower=sum(x<0 for x in dt),
                           min_ms=min(dt), total_ms=median(dt), max_ms=max(dt),
                           feature_ms=median(diff('feature_ns')), rank_ms=median(diff('rank_ns')),
                           cpu_ms=median(diff('cpu_ns')), peak_mib=median(diff('peak_kib', 1024)),
                           rank_yes_ms=median(diff('rank_yes_ns', N*0.5e6)) if a[2]==b[2]==1 else '',
                           rank_no_ms=median(diff('rank_no_ns', N*0.5e6)) if a[2]==b[2]==1 else ''))
    return {'summary.csv': summary, 'delta.csv': deltas, 'amortization.csv': amort}


def render(rows):
    buf = StringIO()
    w = csv.DictWriter(buf, list(rows[0]), lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow({k: f'{v:.4f}' if isinstance(v, float) else v for k, v in r.items()})
    return buf.getvalue().encode()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--check', action='store_true')
    a = p.parse_args()
    require(json.loads((a.folder / 'identity.json').read_text()) ==
            json.loads((Path(__file__).parent / 'identity.json').read_text()))
    outputs = summarize(read(a.folder / 'build.csv'), read(a.folder / 'runs.csv'))
    for filename, rows in outputs.items():
        dest = a.folder / filename
        if a.check:
            require(dest.read_bytes() == render(rows))
        else:
            dest.write_bytes(render(rows))
        print(filename, len(rows))
