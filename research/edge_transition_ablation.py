"""Compare runtime RPC edges and CPG-supported log transitions on identical incidents."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import json
import math
from pathlib import Path
import random
import re

import pyarrow.parquet as pq
from eval.rca_rank import SIGNALS, log_scores, profiles, rank_bounds
from eval.rca_rank_benchmark import load_windows
from research.fsm_transfer.replay import fetch
from src.online.trie_matcher import normalize_text

WINDOW = 300
MIN_PREFIX = 3
TRACE_ID = re.compile(r'(?i)\b(?:trace[_-]?id|trace\.id)\b["\s]*[:=]\s*["\s]*([0-9a-f]{16,32})\b')
SPAN_ID = re.compile(r'(?i)\b(?:span[_-]?id|span\.id)\b["\s]*[:=]\s*["\s]*([0-9a-f]{16})\b')


def stable_fuse(channels):
    contributions = defaultdict(list)
    for channel in channels:
        ordered = sorted((v for v in channel.values() if v > 0), reverse=True)
        for name, value in channel.items():
            if value > 0:
                contributions[name].append(1 / (61 + ordered.index(value)))
    return {name: math.fsum(values) for name, values in contributions.items()}


def changes(before, after):
    return {key: abs(after[key] - before[key]) / math.sqrt(after[key] + before[key])
            for key in before.keys() | after.keys() if before[key] != after[key]}


def trace_edges(rows, split):
    spans, conflicts = {}, set()
    for row in rows:
        key = (row['traceID'], row['spanID'])
        if not all(key) or not row['serviceName']:
            continue
        value = (row['parentSpanID'], row['serviceName'], row['startTime'])
        if key in spans and spans[key] != value:
            conflicts.add(key)
        spans[key] = value
    for key in conflicts:
        del spans[key]
    windows = [Counter(), Counter()]
    for (trace, _), (parent, service, ts) in spans.items():
        ancestor = spans.get((trace, parent))
        if ancestor and ancestor[1] != service:
            windows[ts >= split][ancestor[1], service] += 1
    return windows


def edge_votes(windows):
    before, after = windows
    if not before or not after:
        return {}, {}
    outgoing = [Counter(), Counter()]
    for total, counts in zip(outgoing, windows):
        for (caller, _), n in counts.items():
            total[caller] += n
    destination, source = defaultdict(float), defaultdict(float)
    for (caller, target), delta in changes(before, after).items():
        # Relative call mix suppresses a uniform workload change. A completely
        # missing caller has no defined mix, so retain only its volume change.
        a, b = outgoing[0][caller], outgoing[1][caller]
        mix = abs(before[caller, target] / a - after[caller, target] / b) if a and b else 1
        destination[target] += delta * mix
        source[caller] += delta * mix
    return dict(destination), dict(source)


def catalog(root):
    prefixes, pairs, nodes = {}, defaultdict(set), defaultdict(set)
    for trie in sorted(root.glob('*/trie.json')):
        service = trie.parent.name
        index = defaultdict(set)
        for t in json.loads(trie.read_text())['templates']:
            prefix = normalize_text(t['raw_template'].split('<*>')[0])
            if len(prefix.split()) >= MIN_PREFIX:
                index[prefix].add(str(t['call_node_id']))
        prefixes[service] = dict(index)
        for path in sorted(trie.parent.glob('*.fsm.json')):
            transitions = json.loads(path.read_text())['transitions']
            by_source = defaultdict(set)
            for t in transitions:
                by_source[t['source_segment_id']].add(str(t['log_call_node_id']))
            for t in transitions:
                node = str(t['log_call_node_id'])
                nodes[service].add(node)
                for nxt in by_source[t['target_segment_id']]:
                    nodes[service].add(nxt)
                    pairs[service].add((node, nxt))
    return prefixes, dict(pairs), dict(nodes)


def matcher(prefixes):
    by_first = defaultdict(list)
    for service, index in prefixes.items():
        for prefix, ids in index.items():
            by_first[service, prefix.split()[0]].append((prefix, ids))

    @lru_cache(maxsize=16384)
    def match(service, message):
        text = normalize_text(message.partition('\n')[0])
        if not text:
            return None
        options = [(p, ids) for p, ids in by_first[service, text.split()[0]]
                   if text == p or text.startswith(p + ' ')]
        if not options:
            return None
        longest = max(len(p) for p, _ in options)
        ids = set().union(*(ids for p, ids in options if len(p) == longest))
        return next(iter(ids)) if len(ids) == 1 else None
    return match


def correlation(row, trace_col, span_col):
    message = row['message'] or ''
    trace = row.get(trace_col) if trace_col else None
    span = row.get(span_col) if span_col else None
    if not trace:
        m = TRACE_ID.search(message)
        trace = m.group(1) if m else None
    if not span:
        m = SPAN_ID.search(message)
        span = m.group(1) if m else None
    if not trace or str(trace).strip('0') == '':
        return None
    # A trace can contain parallel spans; distinguish spans when present.
    return str(trace), str(span or '')


def transitions(groups):
    result = Counter()
    for (service, _), events in groups.items():
        previous = None
        for _, markers in sorted(events.items()):
            # Equal timestamps have no established order. Unmatched log events
            # also break the chain rather than manufacturing adjacency.
            if len(markers) != 1 or markers[0] is None:
                previous = None
                continue
            marker = markers[0]
            if previous is not None:
                result[service, previous, marker] += 1
            previous = marker
    return result


def log_sequences(path, split, match):
    schema = pq.ParquetFile(path).schema_arrow.names
    trace_col = next((c for c in schema if c.lower().replace('_','') == 'traceid'), None)
    span_col = next((c for c in schema if c.lower().replace('_','') == 'spanid'), None)
    cols = ['timestamp', 'container_name', 'message'] + [c for c in (trace_col, span_col) if c]
    table = pq.read_table(path, columns=cols,
                          filters=[('timestamp', '>=', split-WINDOW),
                                   ('timestamp', '<', split+WINDOW)])
    correlated = [defaultdict(lambda: defaultdict(list)) for _ in range(2)]
    proxy = [defaultdict(lambda: defaultdict(list)) for _ in range(2)]
    nodes = [Counter(), Counter()]
    coverage = Counter()
    for row in table.to_pylist():
        service, ts, msg = row['container_name'], row['timestamp'], row['message'] or ''
        if not service:
            continue
        side = int(ts >= split)
        coverage['logs'] += 1
        marker = match(service, msg)
        if marker is not None:
            nodes[side][service, marker] += 1
            coverage['matched'] += 1
        key = correlation(row, trace_col, span_col)
        if key is not None:
            correlated[side][service, key][ts].append(marker)
            coverage['correlated'] += 1
            if marker is not None:
                coverage['correlated_matched'] += 1
        proxy[side][service, None][ts].append(marker)
    strict = [transitions(g) for g in correlated]
    temporal = [transitions(g) for g in proxy]
    return nodes, strict, temporal, dict(coverage)


def service_votes(windows, allowed=None):
    before, after = windows
    if not before or not after:
        return {}
    totals = defaultdict(float)
    for key, delta in changes(before, after).items():
        service, *tail = key
        if allowed is None or tuple(tail) in allowed.get(service, ()):
            totals[service] += delta
    return dict(totals)


def shuffled_pairs(pairs, nodes):
    output = {}
    for service, edges in pairs.items():
        original = sorted(nodes[service])
        shuffled = original.copy()
        random.Random('edge-control-v1:' + service).shuffle(shuffled)
        mapping = dict(zip(original, shuffled))
        output[service] = {(mapping[a], mapping[b]) for a,b in edges}
    return output


def wrong_targets(votes, service_names):
    names = sorted(set(service_names) | set(votes))
    if len(names) < 2:
        return {}
    # Fixed cyclic relabeling, no incident labels.
    mapping = dict(zip(names, names[1:] + names[:1]))
    return {mapping[s]: v for s,v in votes.items()}


def compare(log_channels, rpc, strict, temporal, nodes, pairs, shuffled, names):
    seq = service_votes(strict, pairs)
    proxy = service_votes(temporal, pairs)
    arms = {
        'logs': [],
        'rpc': [rpc],
        'rpc_wrong_targets': [wrong_targets(rpc, names)],
        'matched_log_nodes': [service_votes(nodes)],
        'sequence_unrestricted': [service_votes(strict)],
        'sequence_cpg': [seq],
        'sequence_shuffled_cpg': [service_votes(strict, shuffled)],
        'combined': [rpc, seq],
        'combined_no_cpg': [rpc, service_votes(strict)],
        'temporal_proxy_unrestricted': [service_votes(temporal)],
        'temporal_proxy_cpg': [proxy],
        'temporal_proxy_shuffled_cpg': [service_votes(temporal, shuffled)],
        'combined_temporal_proxy': [rpc, proxy],
        'combined_matched_log_nodes': [rpc, service_votes(nodes)],
    }
    return {name: stable_fuse([*log_channels, *extra]) for name, extra in arms.items()}, {
        'rpc': bool(rpc), 'sequence_cpg': bool(seq), 'temporal_proxy_cpg': bool(proxy),
        'strict_pairs': [sum(c.values()) for c in strict],
        'proxy_pairs': [sum(c.values()) for c in temporal],
        'strict_cpg_pairs': [sum(n for (s,a,b),n in c.items() if (a,b) in pairs.get(s,()))
                             for c in strict],
    }


def self_test():
    rows = [dict(traceID='t', spanID='a', parentSpanID='', serviceName='A', startTime=1),
            dict(traceID='t', spanID='b', parentSpanID='a', serviceName='B', startTime=2),
            dict(traceID='t2', spanID='a', parentSpanID='', serviceName='A', startTime=5),
            dict(traceID='t2', spanID='b', parentSpanID='a', serviceName='C', startTime=6)]
    edge = trace_edges(rows, 4)
    assert edge == [Counter({('A','B'):1}), Counter({('A','C'):1})]
    assert set(edge_votes(edge)[0]) == {'B','C'}
    assert transitions({('A','t'):{1:['x'], 2:['y','z'], 3:['q'], 4:['r']}}) == Counter({('A','q','r'):1})
    pair_windows = [Counter({('A','x','y'):4}),Counter({('A','x','z'):4})]
    assert service_votes(pair_windows, {'A':{('x','y')}})['A'] == 2
    assert service_votes(pair_windows, {'A':{('z','y')}}) == {}
    assert stable_fuse([{'a':2,'b':1},{'b':2,'a':1}])['a'] == stable_fuse([{'a':2,'b':1},{'b':2,'a':1}])['b']


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--artifacts', type=Path)
    p.add_argument('--cache', type=Path)
    p.add_argument('--dataset', choices=['RE3-OB','RE2-OB'])
    p.add_argument('--output', type=Path)
    p.add_argument('--self-test', action='store_true')
    a = p.parse_args()
    self_test()
    if a.self_test:
        print('Synthetic checks passed')
        return
    prefixes, pairs, nodes = catalog(a.artifacts)
    if not prefixes or not any(pairs.values()):
        raise ValueError('empty FSM pair catalog')
    shuffled = shuffled_pairs(pairs, nodes)
    match = matcher(prefixes)
    cases = [r for r in pq.read_table(fetch(a.cache,'cases.parquet')).to_pylist()
             if r['dataset'] == a.dataset]
    assert len(cases) == {'RE3-OB':30,'RE2-OB':90}[a.dataset]
    def download(case):
        name = case['case']
        return (fetch(a.cache, name+'/logs.parquet'),
                fetch(a.cache, name+'/traces.parquet') if case.get('has_traces') else None)
    results = []
    with ThreadPoolExecutor(4) as pool:
        for case, (log_path, trace_path) in zip(cases, pool.map(download,cases)):
            split = int(case['inject_time'])
            before, after = load_windows(log_path, split)
            log_features = log_scores(profiles(before, after))
            rpc, source = {}, {}
            edge_counts = [0,0]
            if trace_path:
                cut = split * 1_000_000
                spans = pq.read_table(trace_path, columns=['traceID','spanID','parentSpanID','serviceName','startTime'],
                                      filters=[('startTime','>=',cut-WINDOW*1_000_000),
                                               ('startTime','<',cut+WINDOW*1_000_000)]).to_pylist()
                edge = trace_edges(spans, cut)
                rpc, source = edge_votes(edge)
                edge_counts = [sum(c.values()) for c in edge]
            node_counts, strict, temporal, coverage = log_sequences(log_path,split,match)
            scores, support = compare([log_features[k] for k in SIGNALS],rpc,strict,temporal,
                                      node_counts,pairs,shuffled,prefixes)
            scores['rpc_source'] = stable_fuse([*(log_features[k] for k in SIGNALS),source])
            gold = case['root_cause_service']
            row = {'id':case['case'], 'gold':gold, 'coverage':coverage, 'support':support,
                   'edge_counts':edge_counts, 'trace_available':trace_path is not None,
                   'rank':{k:rank_bounds(v,gold) for k,v in scores.items()}}
            results.append(row)
            print('CASE '+json.dumps(row),flush=True)
    summary = {}
    for method in results[0]['rank']:
        def rr(row,key):
            rank = row['rank'][key]
            return 1/rank[1] if rank else 0
        ranks = [r['rank'][method][1] for r in results if r['rank'][method]]
        delta = [rr(r,method)-rr(r,'logs') for r in results]
        summary[method] = dict(n=len(results),first=sum(x==1 for x in ranks),
                               top3=sum(x<=3 for x in ranks),mrr=math.fsum(rr(r,method) for r in results)/len(results),
                               improved=sum(x>0 for x in delta),worsened=sum(x<0 for x in delta))
    report = {'dataset':a.dataset,'catalog_pairs':{s:len(v) for s,v in pairs.items()},
              'summary':summary,'cases':results}
    a.output.write_text(json.dumps(report,indent=2)+'\n')
    print('SUMMARY '+json.dumps(summary),flush=True)


if __name__ == '__main__':
    main()
