"""Replay healthy traffic blocks as nuisance load without changing the fault label."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import random

import pyarrow.parquet as pq
from eval.rca_rank import SIGNALS, log_scores, profiles, rank_bounds
from research.fsm_transfer.replay import fetch
from research.edge_transition_ablation import (
    catalog, matcher, correlation, transitions, trace_edges, edge_votes,
    service_votes, stable_fuse, shuffled_pairs,
)

WINDOW = 300
BLOCK = 30
BLOCKS = WINDOW // BLOCK
LEVELS = (3, 10, 20)
SEEDS = range(5)
METHODS = ('logs', 'rpc', 'sequence_cpg', 'combined', 'combined_no_cpg',
           'combined_shuffled_cpg', 'matched_log_nodes')


@dataclass
class Traffic:
    logs: Counter = field(default_factory=Counter)
    edges: Counter = field(default_factory=Counter)
    nodes: Counter = field(default_factory=Counter)
    pairs: Counter = field(default_factory=Counter)

    def add(self, other):
        return Traffic(*(getattr(self, k) + getattr(other, k)
                         for k in ('logs','edges','nodes','pairs')))


def combine(blocks, indices):
    result = Traffic()
    for i in indices:
        result = result.add(blocks[i])
    return result


def score(before, after, pairs, shuffled):
    obs = [[(s,m,n) for (s,m),n in x.logs.items()] for x in (before,after)]
    feature = log_scores(profiles(*obs))
    base = [feature[k] for k in SIGNALS]
    rpc, _ = edge_votes([before.edges, after.edges])
    seq = service_votes([before.pairs, after.pairs], pairs)
    raw = service_votes([before.pairs, after.pairs])
    wrong = service_votes([before.pairs, after.pairs], shuffled)
    node = service_votes([before.nodes, after.nodes])
    channels = [[],[rpc],[seq],[rpc,seq],[rpc,raw],[rpc,wrong],[node]]
    return {m:stable_fuse([*base,*extra]) for m,extra in zip(METHODS,channels)}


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


def extract(log_path, trace_path, split, match):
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
            donor[i].edges.update(trace_edges(observed, int(donor_end*1_000_000))[0])
    eligible_spans = [r for r in spans if r['startTime'] >= (split-WINDOW)*1_000_000]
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
            target.logs[service,msg] += 1
            if marker is not None:
                target.nodes[service,marker] += 1
            if key is not None:
                groups[side][service,key][ts].append(marker)
        if not donor_start <= ts < donor_end:
            continue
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
    return clean, donor, dict(
        donor_reuses_baseline=not bool(earlier),
        donor_log_records=sum(sum(t.logs.values()) for t in donor),
        donor_edges=sum(sum(t.edges.values()) for t in donor),
        donor_complete_observed_traces=len(trace_blocks),
        donor_correlated_logs=correlated, donor_linked_logs=linked,
        clean_log_records=[sum(t.logs.values()) for t in clean],
        clean_edges=[sum(t.edges.values()) for t in clean],
        donor_nonempty_blocks=sum(bool(t.logs or t.edges) for t in donor))


def record(scores, gold):
    if gold is None:
        return {k:dict(nonempty=bool(v),top_score=max(v.values(),default=0),
                       candidates=len(v)) for k,v in scores.items()}
    return {k:rank_bounds(v,gold) for k,v in scores.items()}


def replay(clean, donor, pairs, shuffled, case):
    gold = case['root_cause_service']
    result = [{'scenario':'clean','level':0,'seed':None,
               'rank':record(score(*clean,pairs,shuffled),gold)}]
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
                    added_logs=[sum(t.logs.values()) for t in (added_a,added_b)],
                    added_edges=[sum(t.edges.values()) for t in (added_a,added_b)],
                    rank=record(score(before,after,pairs,shuffled),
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
    out=[]
    with ThreadPoolExecutor(4) as pool:
        for case,(logs,spans) in zip(cases,pool.map(download,cases)):
            clean,donor,coverage=extract(logs,spans,int(case['inject_time']),match)
            runs=replay(clean,donor,pairs,shuffled,case)
            out.append(dict(id=case['case'],gold=case['root_cause_service'],
                            coverage=coverage,runs=runs))
            print('CASE '+json.dumps(dict(id=case['case'],coverage=coverage,
                                         scenarios=len(runs))),flush=True)
    summary=summarize(out)
    a.output.write_text(json.dumps(dict(dataset=a.dataset,block_seconds=BLOCK,
                            levels=LEVELS,seeds=list(SEEDS),summary=summary,cases=out),indent=2)+'\n')
    print('SUMMARY '+json.dumps(summary),flush=True)


if __name__=='__main__':
    main()
