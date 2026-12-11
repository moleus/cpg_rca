"""Replay healthy traffic blocks as nuisance load without changing the fault label."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from hashlib import file_digest
import json
import math
from pathlib import Path
import random

import pyarrow.parquet as pq
from eval.rca_rank import SIGNALS, log_scores, profiles, rank_bounds
from research.fsm_transfer.replay import fetch, REV as DATA_REVISION
from research.edge_transition_ablation import (
    catalog, matcher, correlation, transitions, trace_edges, edge_votes,
    service_votes, stable_fuse, shuffled_pairs, TRACE_ID, SPAN_ID,
)
from research.graph_controls import (
    marginal_votes, normalized_marginal_votes, normalized_edge_votes,
    relabel_votes, target_mapping,
)

WINDOW = 300
BLOCK = 30
BLOCKS = WINDOW // BLOCK
LEVELS = (3, 10, 20)
SEEDS = range(5)
LEGACY_METHODS = ('logs', 'rpc', 'sequence_cpg', 'combined', 'combined_no_cpg',
                  'combined_shuffled_cpg', 'matched_log_nodes')
METHODS = (*LEGACY_METHODS, 'logs_rpc_marginals',
           'logs_rpc_marginals_normalized', 'logs_rpc_normalized')
PERMUTATION_SEEDS = tuple(range(20))
PERMUTATION_METHODS = tuple(f'rpc_relabel_{seed:02}' for seed in PERMUTATION_SEEDS)
BOOTSTRAP_RESAMPLES = 2000


@dataclass
class Traffic:
    logs: Counter = field(default_factory=Counter)
    edges: Counter = field(default_factory=Counter)
    nodes: Counter = field(default_factory=Counter)
    pairs: Counter = field(default_factory=Counter)
    span_records: int = 0

    def add(self, other):
        return Traffic(*(getattr(self, k) + getattr(other, k)
                         for k in ('logs','edges','nodes','pairs')),
                       span_records=self.span_records + other.span_records)


def combine(blocks, indices):
    result = Traffic()
    for i in indices:
        result = result.add(blocks[i])
    return result


def service_universe(traffic, pairs):
    """Use observed services and catalog services. Do not use the fault label."""
    names = set(pairs)
    for window in traffic:
        names.update(s for s, _ in window.logs)
        names.update(s for edge in window.edges for s in edge)
    return tuple(sorted(names))


def score(before, after, pairs, shuffled, names=None):
    obs = [[(s,m,n) for (s,m),n in x.logs.items()] for x in (before,after)]
    feature = log_scores(profiles(*obs))
    base = [feature[k] for k in SIGNALS]
    rpc, _ = edge_votes([before.edges, after.edges])
    seq = service_votes([before.pairs, after.pairs], pairs)
    raw = service_votes([before.pairs, after.pairs])
    wrong = service_votes([before.pairs, after.pairs], shuffled)
    node = service_votes([before.nodes, after.nodes])
    channels = [[],[rpc],[seq],[rpc,seq],[rpc,raw],[rpc,wrong],[node]]
    scores = {m:stable_fuse([*base,*extra])
              for m,extra in zip(LEGACY_METHODS,channels)}
    windows = [before.edges, after.edges]
    observed = tuple(bool(t.span_records or t.edges) for t in (before, after))
    added = {
        'logs_rpc_marginals': marginal_votes(windows, observed=observed),
        'logs_rpc_marginals_normalized': normalized_marginal_votes(windows, observed=observed),
        'logs_rpc_normalized': normalized_edge_votes(windows, observed=observed),
    }
    for name, votes in added.items():
        scores[name] = stable_fuse([*base, votes])
    names = service_universe((before, after), pairs) if names is None else names
    for seed, method in zip(PERMUTATION_SEEDS, PERMUTATION_METHODS):
        scores[method] = stable_fuse([*base, relabel_votes(rpc, names, seed)])
    return scores


def load_logs(path, split):
    schema = pq.ParquetFile(path).schema_arrow.names
    trace_col = next((c for c in schema if c.lower().replace('_','') == 'traceid'), None)
    span_col = next((c for c in schema if c.lower().replace('_','') == 'spanid'), None)
    cols = ['timestamp','container_name','message'] + [c for c in (trace_col,span_col) if c]
    rows = pq.read_table(path, columns=cols,
                         filters=[('timestamp','>=',split-WINDOW*2),
                                  ('timestamp','<',split+WINDOW)]).to_pylist()
    return rows, trace_col, span_col


def load_spans(path, split):
    if not path:
        return []
    unit = 1_000_000
    return pq.read_table(path, columns=['traceID','spanID','parentSpanID','serviceName','startTime'],
                         filters=[('startTime','>=',(split-WINDOW*2)*unit),
                                  ('startTime','<',(split+WINDOW)*unit)]).to_pylist()


def block_index(ts, start):
    idx = int((ts-start)//BLOCK)
    return idx if 0 <= idx < BLOCKS else None


def correlation_diagnostics(row, trace_col, span_col, key, marker, counts):
    counts['logs'] += 1
    counts['matched_logs'] += int(marker is not None)
    counts['trace_column_nonempty'] += int(bool(row.get(trace_col)) if trace_col else False)
    counts['span_column_nonempty'] += int(bool(row.get(span_col)) if span_col else False)
    message = row['message'] or ''
    counts['trace_pattern_matches'] += int(TRACE_ID.search(message) is not None)
    counts['span_pattern_matches'] += int(SPAN_ID.search(message) is not None)
    if key is not None:
        counts['correlated_logs'] += 1
        counts['correlated_matched_logs'] += int(marker is not None)
        counts['trace_only_logs'] += int(not key[1])
        counts['trace_and_span_logs'] += int(bool(key[1]))


def sequence_evidence(windows, pairs, paired=True):
    strict = [sum(t.pairs.values()) for t in windows]
    supported = [sum(n for (s,a,b),n in t.pairs.items()
                     if (a,b) in pairs.get(s, ())) for t in windows]
    available = all(strict) if paired else any(strict)
    reason = None
    if not any(strict):
        reason = 'No correlated adjacent matched log pair was extracted.'
    elif not available:
        reason = 'A comparison window has no correlated pair. The legacy sequence channel abstains.'
    return dict(status='EVALUATED' if available else 'NOT_EVALUABLE',
                reason=reason, extracted_pairs_available=any(strict),
                channel_evaluable=available if paired else None,
                strict_pairs=strict, cpg_supported_pairs=supported)


def extract(log_path, trace_path, split, match, pairs=None):
    rows, trace_col, span_col = load_logs(log_path,split)
    spans = load_spans(trace_path,split)
    # Prefer the earlier healthy window. If absent, explicitly mark reuse of
    # the experiment's original baseline as the donor.
    earlier = sum(bool(r['container_name']) and r['timestamp'] < split-WINDOW for r in rows)
    donor_start = split-2*WINDOW if earlier else split-WINDOW
    donor_end = donor_start+WINDOW
    donor = [Traffic() for _ in range(BLOCKS)]
    clean = [Traffic(),Traffic()]
    groups = [defaultdict(lambda:defaultdict(list)) for _ in clean]
    dg = [defaultdict(lambda:defaultdict(list)) for _ in donor]
    diagnostics = [Counter() for _ in clean]
    donor_diagnostics = Counter()
    timestamp_buckets = [Counter() for _ in clean]
    donor_timestamp_buckets = Counter()
    # Keep a trace's donor spans together even if they cross block boundaries.
    # Exclude traces observed outside the healthy donor interval.
    by_trace = defaultdict(list)
    for r in spans:
        if r['traceID']:
            by_trace[str(r['traceID'])].append(r)
    trace_blocks = {}
    for trace, observed in by_trace.items():
        times = [r['startTime']/1_000_000 for r in observed]
        if not all(donor_start <= t < donor_end for t in times):
            continue
        # Require an observed root; partial traces are not replayed as requests.
        if not any(not r['parentSpanID'] or set(str(r['parentSpanID'])) <= {'0'} for r in observed):
            continue
        i = block_index(min(times), donor_start)
        if i is not None:
            trace_blocks[trace] = i
            donor[i].span_records += len(observed)
            donor[i].edges.update(trace_edges(observed, int(donor_end*1_000_000))[0])
    eligible_spans = [r for r in spans if r['startTime'] >= (split-WINDOW)*1_000_000]
    for row in eligible_spans:
        clean[int(row['startTime'] >= split*1_000_000)].span_records += 1
    for dest, counts in zip(clean, trace_edges(eligible_spans,split*1_000_000)):
        dest.edges.update(counts)
    correlated = linked = 0
    for row in rows:
        service, ts, msg = row['container_name'], row['timestamp'], row['message'] or ''
        if not service:
            continue
        marker = match(service,msg)
        key = correlation(row,trace_col,span_col)
        if ts >= split-WINDOW:
            side = int(ts>=split)
            target = clean[side]
            correlation_diagnostics(row, trace_col, span_col, key, marker, diagnostics[side])
            timestamp_buckets[side][service, ts] += 1
            target.logs[service,msg] += 1
            if marker is not None:
                target.nodes[service,marker] += 1
            if key is not None:
                groups[side][service,key][ts].append(marker)
        if not donor_start <= ts < donor_end:
            continue
        correlation_diagnostics(row, trace_col, span_col, key, marker, donor_diagnostics)
        donor_timestamp_buckets[service, ts] += 1
        if key is not None:
            correlated += 1
        i = trace_blocks.get(key[0]) if key is not None else None
        if i is not None:
            linked += 1
        else:
            # Real unlinked log records remain nuisance traffic, not evidence
            # that they belong to one of the replayed spans.
            i = block_index(ts,donor_start)
        if i is None:
            continue
        donor[i].logs[service,msg] += 1
        if marker is not None:
            donor[i].nodes[service,marker] += 1
        if key is not None:
            dg[i][service,key][ts].append(marker)
    for target,g in zip(clean,groups):
        target.pairs.update(transitions(g))
    for target,g in zip(donor,dg):
        target.pairs.update(transitions(g))
    for counts, buckets in zip([*diagnostics, donor_diagnostics],
                               [*timestamp_buckets, donor_timestamp_buckets]):
        counts['same_service_timestamp_tied_buckets'] = sum(n > 1 for n in buckets.values())
        counts['logs_in_same_service_timestamp_ties'] = sum(n for n in buckets.values() if n > 1)
    return clean, donor, dict(
        donor_reuses_baseline=not bool(earlier),
        donor_log_records=sum(sum(t.logs.values()) for t in donor),
        donor_edges=sum(sum(t.edges.values()) for t in donor),
        donor_complete_observed_traces=len(trace_blocks),
        donor_correlated_logs=correlated, donor_linked_logs=linked,
        clean_log_records=[sum(t.logs.values()) for t in clean],
        clean_edges=[sum(t.edges.values()) for t in clean],
        clean_span_records=[t.span_records for t in clean],
        donor_span_records=sum(t.span_records for t in donor),
        trace_file_available=trace_path is not None,
        clean_sequence_evidence=sequence_evidence(clean, pairs or {}),
        donor_sequence_evidence=sequence_evidence(donor, pairs or {}, paired=False),
        correlation_diagnostics=dict(
            log_schema_columns=pq.ParquetFile(log_path).schema_arrow.names,
            timestamp_type=str(pq.ParquetFile(log_path).schema_arrow.field('timestamp').type),
            trace_column=trace_col, span_column=span_col,
            clean=[dict(x) for x in diagnostics], donor=dict(donor_diagnostics),
            rule='Structured trace/span IDs, then message regex fallback. No inferred IDs.'),
        donor_nonempty_blocks=sum(bool(t.logs or t.edges) for t in donor))


def record(scores, gold):
    if gold is None:
        return {k:dict(nonempty=bool(v),top_score=max(v.values(),default=0),
                       candidates=len(v)) for k,v in scores.items()}
    return {k:rank_bounds(v,gold) for k,v in scores.items()}


def load_metrics(clean, windows, added):
    result = {}
    for kind in ('logs', 'edges'):
        reference = [sum(getattr(t, kind).values()) for t in clean]
        actual = [sum(getattr(t, kind).values()) for t in windows]
        injected = [sum(getattr(t, kind).values()) for t in added]
        result['added_' + kind] = injected
        result['observed_' + kind] = actual
        result['added_' + kind + '_ratio_to_clean'] = [
            value / base if base else None for value, base in zip(injected, reference)]
    result['observed_span_records'] = [t.span_records for t in windows]
    return result


def permutation_coverage(names):
    mappings = [tuple(sorted(target_mapping(names, seed).items())) for seed in PERMUTATION_SEEDS]
    return dict(status='EVALUATED' if len(names) >= 2 else 'NOT_EVALUABLE',
                services=list(names), permutations=len(mappings),
                distinct_mappings=len(set(mappings)),
                identity_mappings=sum(all(a == b for a,b in mapping) for mapping in mappings))


def replay(clean, donor, pairs, shuffled, case, names=None):
    gold = case['root_cause_service']
    names = service_universe([*clean, *donor], pairs) if names is None else names
    result = [{'scenario':'clean','level':0,'seed':None,
               **load_metrics(clean, clean, (Traffic(), Traffic())),
               'rank':record(score(*clean,pairs,shuffled,names),gold)}]
    usable = [i for i,t in enumerate(donor) if t.logs or t.edges]
    if not usable:
        return result
    for seed in SEEDS:
        rng = random.Random('workload-v1:'+case['case']+':'+str(seed))
        left = rng.choices(usable,k=max(LEVELS))
        right = rng.choices(usable,k=max(LEVELS))
        for count in LEVELS:
            a,b = combine(donor,left[:count]),combine(donor,right[:count])
            # Identical extra traffic on both sides controls for dilution.
            # Independent samples change the workload mix at equal nominal time.
            scenarios = {
                'matched_noise': (clean[0].add(a),clean[1].add(a),a,a),
                'random_mix': (clean[0].add(a),clean[1].add(b),a,b),
                'incident_burst': (clean[0],clean[1].add(b),Traffic(),b),
                'healthy_only': (a,b,a,b),
            }
            for name,(before,after,added_a,added_b) in scenarios.items():
                result.append(dict(scenario=name,level=count,seed=seed,
                    **load_metrics(clean, (before,after), (added_a,added_b)),
                    rank=record(score(before,after,pairs,shuffled,names),
                                None if name=='healthy_only' else gold)))
    return result


def summarize(cases):
    # Do not treat repeated random seeds as independent incidents. First
    # average within the case, then average across cases, including misses.
    def rr(rank):
        return 1/rank[1] if rank else 0
    def top(rank,k):
        return int(bool(rank) and rank[1]<=k)
    def mean(xs):
        return math.fsum(xs)/len(xs) if xs else None
    output = {}
    for scenario in ('clean','matched_noise','random_mix','incident_burst','healthy_only'):
        for level in ((0,) if scenario=='clean' else LEVELS):
            methods = {}
            for method in METHODS:
                per_case = []
                for case in cases:
                    rows = [r['rank'][method] for r in case['runs']
                            if r['scenario']==scenario and r['level']==level]
                    if not rows:
                        continue
                    if scenario=='healthy_only':
                        per_case.append(dict(nonempty=mean([r['nonempty'] for r in rows]),
                                             top_score=mean([r['top_score'] for r in rows])))
                    else:
                        base = case['runs'][0]['rank'][method]
                        per_case.append(dict(top1=mean([top(r,1) for r in rows]),
                            top3=mean([top(r,3) for r in rows]),mrr=mean([rr(r) for r in rows]),
                            delta_top1=mean([top(r,1)-top(base,1) for r in rows]),
                            delta_mrr=mean([rr(r)-rr(base) for r in rows]),
                            worse=mean([rr(r)<rr(base) for r in rows])))
                methods[method] = dict(cases=len(per_case), **{
                    key:mean([r[key] for r in per_case]) for key in per_case[0]
                }) if per_case else dict(cases=0)
            output[scenario+':'+str(level)] = methods
    return output


def rank_metrics(rank):
    return (int(bool(rank) and rank[1] <= 1),
            int(bool(rank) and rank[1] <= 3), 1 / rank[1] if rank else 0)


def average_metrics(rows, method):
    values = [rank_metrics(row['rank'][method]) for row in rows]
    return tuple(math.fsum(v[i] for v in values) / len(values) for i in range(3))


def percentile(values, fraction):
    values = sorted(values)
    position = (len(values)-1) * fraction
    low, high = math.floor(position), math.ceil(position)
    return values[low] + (values[high]-values[low]) * (position-low)


def bootstrap_effect(deltas, key, samples=BOOTSTRAP_RESAMPLES):
    """Resample incidents. Each vector already averages that incident's seeds."""
    if not deltas:
        return {name:dict(delta=None, ci95=None) for name in ('top1','top3','mrr')}
    n = len(deltas)
    rng = random.Random('paired-case-bootstrap-v1:' + key)
    draws = [[], [], []]
    for _ in range(samples):
        chosen = rng.choices(deltas, k=n)
        for i in range(3):
            draws[i].append(math.fsum(row[i] for row in chosen) / n)
    return {name:dict(delta=math.fsum(row[i] for row in deltas)/n,
                      ci95=[percentile(draws[i], .025), percentile(draws[i], .975)])
            for i,name in enumerate(('top1','top3','mrr'))}


def paired_report(cases, bootstrap_samples=BOOTSTRAP_RESAMPLES):
    comparisons = (
        ('rpc_vs_logs', 'rpc', 'logs'),
        ('marginals_vs_logs', 'logs_rpc_marginals', 'logs'),
        ('normalized_marginals_vs_logs', 'logs_rpc_marginals_normalized', 'logs'),
        ('normalized_graph_vs_logs', 'logs_rpc_normalized', 'logs'),
        ('rpc_vs_marginals', 'rpc', 'logs_rpc_marginals'),
        ('normalized_graph_vs_normalized_marginals', 'logs_rpc_normalized',
         'logs_rpc_marginals_normalized'),
        ('rpc_vs_mean_relabels', 'rpc', None),
    )
    output = {}
    for scenario in ('clean','matched_noise','random_mix','incident_burst'):
        for level in ((0,) if scenario == 'clean' else LEVELS):
            key = scenario + ':' + str(level)
            case_metrics = []
            for case in cases:
                rows = [r for r in case['runs'] if r['scenario'] == scenario and r['level'] == level]
                if rows:
                    case_metrics.append((case.get('id'), {
                        method:average_metrics(rows, method)
                        for method in (*METHODS, *PERMUTATION_METHODS)}))
            effects = {}
            for comparison, method, reference in comparisons:
                rows = []
                for case_id, values in case_metrics:
                    ref = values[reference] if reference else tuple(
                        math.fsum(values[m][i] for m in PERMUTATION_METHODS) / len(PERMUTATION_METHODS)
                        for i in range(3))
                    delta = tuple(values[method][i] - ref[i] for i in range(3))
                    rows.append(dict(id=case_id, delta=delta))
                effects[comparison] = dict(cases=len(rows),
                    method=method, reference=reference or 'mean_of_20_target_relabels',
                    metrics=bootstrap_effect([r['delta'] for r in rows], key + ':' + comparison,
                                             bootstrap_samples),
                    per_case=rows)
            permutation = {}
            if case_metrics:
                n = len(case_metrics)
                for i, metric in enumerate(('top1','top3','mrr')):
                    observed = math.fsum(v['rpc'][i] for _,v in case_metrics) / n
                    shuffled = [math.fsum(v[m][i] for _,v in case_metrics) / n
                                for m in PERMUTATION_METHODS]
                    permutation[metric] = dict(observed=observed,
                        controls=shuffled, control_mean=math.fsum(shuffled)/len(shuffled),
                        control_min=min(shuffled), control_max=max(shuffled),
                        fraction_at_least_observed=sum(v >= observed for v in shuffled)/len(shuffled))
            output[key] = dict(comparisons=effects, target_relabel_controls=permutation)
    return dict(bootstrap=dict(resamples=bootstrap_samples, unit='incident',
                    interval='percentile 95%', seed_average='within incident',
                    metric_order=['top1','top3','mrr'],
                    scope='Conditional on this case collection; fault families can be dependent.',
                    multiple_comparisons='Exploratory intervals; no selection or multiplicity correction.'),
                permutation_semantics='Control tail fractions are descriptive, not calibrated p-values.',
                scenarios=output)


def dataset_service_universe(cases, paths, catalog_names):
    """Freeze one mapping universe for every case and scenario in a dataset."""
    names = set(catalog_names)
    for case, (logs, spans) in zip(cases, paths):
        split = int(case['inject_time'])
        table = pq.read_table(logs, columns=['container_name'],
            filters=[('timestamp','>=',split-2*WINDOW), ('timestamp','<',split+WINDOW)])
        names.update(s for s in table.column(0).unique().to_pylist() if s)
        if spans:
            table = pq.read_table(spans, columns=['serviceName'],
                filters=[('startTime','>=',(split-2*WINDOW)*1_000_000),
                         ('startTime','<',(split+WINDOW)*1_000_000)])
            names.update(s for s in table.column(0).unique().to_pylist() if s)
    return tuple(sorted(names))


def input_digest(path):
    if path is None:
        return None
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def self_test():
    a=Traffic(logs=Counter({('A','ok'):4}),edges=Counter({('A','B'):4}))
    b=Traffic(logs=Counter({('A','error'):2}),edges=Counter({('A','C'):2}))
    assert combine([a,b],[0,0,1]).logs == Counter({('A','ok'):8,('A','error'):2})
    assert a.logs == Counter({('A','ok'):4})
    assert block_index(29,0)==0 and block_index(30,0)==1
    assert block_index(300,0) is None
    x=replay([a,b],[a,b],{}, {}, {'case':'toy','root_cause_service':'C'})
    assert len(x)==1+len(LEVELS)*len(SEEDS)*4
    assert x==replay([a,b],[a,b],{}, {}, {'case':'toy','root_cause_service':'C'})
    assert summarize([{'runs':x}])['clean:0']['logs']['cases']==1
    assert all(not votes for votes in score(Traffic(), Traffic(), {}, {}).values())
    no_trace = score(Traffic(logs=a.logs), Traffic(logs=b.logs), {}, {})
    assert all(votes == no_trace['logs'] for votes in no_trace.values())
    assert sequence_evidence([a,b], {})['status'] == 'NOT_EVALUABLE'
    assert permutation_coverage(('A',))['distinct_mappings'] == 1
    assert permutation_coverage(('A',))['status'] == 'NOT_EVALUABLE'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--artifacts',type=Path)
    p.add_argument('--cache',type=Path)
    p.add_argument('--dataset',choices=['RE3-OB','RE2-OB'])
    p.add_argument('--output',type=Path)
    p.add_argument('--self-test',action='store_true')
    a=p.parse_args()
    self_test()
    if a.self_test:
        print('Workload controls passed')
        return
    prefixes,pairs,nodes=catalog(a.artifacts)
    if not prefixes or not any(pairs.values()):
        raise ValueError('empty FSM catalog')
    shuffled=shuffled_pairs(pairs,nodes)
    match=matcher(prefixes)
    cases=[r for r in pq.read_table(fetch(a.cache,'cases.parquet')).to_pylist()
           if r['dataset']==a.dataset]
    assert len(cases)=={'RE3-OB':30,'RE2-OB':90}[a.dataset]
    def download(c):
        name=c['case']
        return fetch(a.cache,name+'/logs.parquet'), (
            fetch(a.cache,name+'/traces.parquet') if c.get('has_traces') else None)
    with ThreadPoolExecutor(4) as pool:
        paths = list(pool.map(download,cases))
    names = dataset_service_universe(cases, paths, prefixes)
    out=[]
    for case,(logs,spans) in zip(cases,paths):
        clean,donor,coverage=extract(logs,spans,int(case['inject_time']),match,pairs)
        runs=replay(clean,donor,pairs,shuffled,case,names)
        out.append(dict(id=case['case'],gold=case['root_cause_service'],
                        input_sha256=dict(logs=input_digest(logs),traces=input_digest(spans)),
                        coverage=coverage,runs=runs))
        print('CASE '+json.dumps(dict(id=case['case'],coverage=coverage,
                                     scenarios=len(runs))),flush=True)
    summary=summarize(out)
    paired=paired_report(out)
    a.output.write_text(json.dumps(dict(dataset=a.dataset,block_seconds=BLOCK,
        data_revision=DATA_REVISION,
        levels=LEVELS,level_unit='sampled 30-second blocks, not equal request counts',
        seeds=list(SEEDS),summary=summary,cases=out,paired=paired,
        permutation_controls=permutation_coverage(names),
        healthy_only_semantics='Ranker activation on healthy replay. Not a calibrated false-positive rate.',
        sequence_status_scope='clean_windows; donor coverage is reported per case',
        sequence_status=('NOT_EVALUABLE' if not any(
            c['coverage']['clean_sequence_evidence']['channel_evaluable'] for c in out)
            else 'PARTIALLY_EVALUABLE' if not all(
            c['coverage']['clean_sequence_evidence']['channel_evaluable'] for c in out)
            else 'EVALUATED')),indent=2)+'\n')
    print('SUMMARY '+json.dumps(summary),flush=True)
    print('PAIRED '+json.dumps({key:{name:value['metrics'] for name,value in row['comparisons'].items()}
                              for key,row in paired['scenarios'].items()}),flush=True)


if __name__=='__main__':
    main()
