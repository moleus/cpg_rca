"""Re-read the exact CLI artifacts. Only counts, identifiers and hashes leave the work directory."""
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import csv
import json
import re
import sys

from run import DATA, HERE, MODES, ROOT, digest, save, stable

sys.path.insert(0, str(ROOT))
from builder import load_cpg
from src.offline.flow import EntrypointFlow
from src.offline.method import MethodConstructor


def read(path):
    return json.loads(path.read_text())


def compiler(folder):
    result = {}
    for line in (folder / 'oracle.out').read_text().splitlines():
        filename, number, method, name, kind = line.split('\t')
        key = (filename, number, method)
        if key in result:
            raise ValueError(f'non-unique reference site {key}')
        result[key] = (name, kind)
    diag = re.fullmatch(r'errors=(\d+) diagnostics=(\d+)\s*', (folder / 'oracle.err').read_text())
    return result, int(diag[1])


def witness(folder, reference):
    # Oracle.java emits outer expressions first. Fixture has one array item per source line.
    outer = {}
    for key in reference:
        outer.setdefault(key[:2], key)
    markers = (folder / 'witness.out').read_text().splitlines()
    result = dict(zip(outer.values(), markers, strict=True))
    assert len(result) == 21
    for (_, _, name), value in result.items():
        assert value.split(':')[0].endswith('.' + name)
    return result


def compare(value, truth):
    if value is None:
        return 'missing'
    if value == truth:
        return 'exact'
    if not value or value == '?' or '<' in value or 'ANY' in value or '(' not in value:
        return 'unknown'
    if value.split(':')[0].rsplit('.', 1)[-1] == truth.split(':')[0].rsplit('.', 1)[-1] and (
            value.partition(':')[2] == truth.partition(':')[2]):
        return 'owner'
    return 'other'


class Probe(EntrypointFlow):
    """Observe the stock merge without changing its inputs, return value or control flow."""
    def _merge_returns(self, graph):
        def snapshot():
            return {i for unit in graph.nodes.values() for i in unit.call_node_ids}
        before = snapshot()
        super()._merge_returns(graph)
        self.trace[graph.method_full_name] = before, snapshot()


def flow_index(folder, graph):
    output = folder / 'result/sample'
    roots = read(output / 'index.json')
    index = defaultdict(list)
    for root in roots:
        assert root['status'] == 'ok'
        flow = read(output / root['flow_file'])
        probe = Probe(graph, max_depth=5, max_paths=50)
        probe.trace = {}
        replay = probe.build(flow['entrypoint_node_id'])
        assert set(replay.semantic_graphs) == set(flow['methods'])
        external = {(c['caller_full_name'], c['line'], c['callee_full_name']) for c in flow['external_calls']}
        for caller, method in flow['methods'].items():
            ids = {i for u in method['nodes'] for i in u['call_node_ids']}
            assert ids == {i for u in replay.semantic_graphs[caller].nodes.values() for i in u.call_node_ids}
            before, after = probe.trace[caller]
            index[caller].append((set(flow['methods']), ids, before, after, external))
    return index, len(roots)


def extract(folder, graph):
    def attr(n, key):
        return graph.nodes[n].get(key, '').strip('"')

    def neighbors(n, edge, reverse=False):
        if reverse:
            return [u for u, _, d in graph.in_edges(n, data=True) if d['label'].strip('"') == edge]
        return [v for _, v, d in graph.out_edges(n, data=True) if d['label'].strip('"') == edge]

    methods = [n for n in graph if attr(n, 'label') == 'METHOD' and attr(n, 'IS_EXTERNAL') != 'true']
    internal = {attr(n, 'FULL_NAME') for n in methods}
    constructor = MethodConstructor(graph)
    stock = {call.node_id: call.method_full_name for m in methods for call in constructor.build(m).call_sites}
    flows, roots = flow_index(folder, graph)
    records = defaultdict(list)
    for n in graph:
        name = attr(n, 'NAME')
        if attr(n, 'label') != 'CALL' or name.startswith('<'):
            continue
        parents = [u for u in neighbors(n, 'CONTAINS', True) if attr(u, 'label') == 'METHOD']
        assert len(parents) == 1, (name, parents)
        parent = parents[0]
        line, caller = attr(n, 'LINE_NUMBER'), attr(parent, 'FULL_NAME')
        key = attr(parent, 'FILENAME'), line, name
        target = attr(n, 'METHOD_FULL_NAME')
        callees = neighbors(n, 'CALL')
        assert all(attr(t, 'label') == 'METHOD' for t in callees)
        edges = sorted({attr(t, 'FULL_NAME') for t in callees})
        reached = flows.get(caller, [])
        records[key].append(dict(target=target, edges=edges, stock=stock.get(n), caller=bool(reached),
                                 before=any(n in r[2] for r in reached), after=any(n in r[3] for r in reached),
                                 flow=any(n in r[1] for r in reached),
                                 expanded=any(stock.get(n) in r[0] for r in reached),
                                 external=any((caller, line, stock.get(n)) in r[4] for r in reached)))
    return records, roots, internal


def analyze(args):
    work, rep, ds, mode = args
    folder = work / f'{rep}-{ds}-{mode}'
    truth_dir = work / f'{rep}-{ds}-full'
    truth, errors = compiler(truth_dir)
    assert not errors and all(s != '?' for s, _ in truth.values())
    java, errors = compiler(folder)
    assert set(java) == set(truth)
    markers = witness(truth_dir, truth) if ds != 'release' else {}
    scan = read(folder / 'scan.json')
    assert scan['joernVersion'] == '4.0.722' and scan['status'] == 'Completed'
    run = read(folder / 'run.json')
    dot = folder / 'services/sample/export.dot'
    assert digest(dot) == run['dot']
    graph = load_cpg(dot)
    summary = read(folder / 'result/sample/summary.json')
    assert (len(graph), graph.number_of_edges()) == (summary['nodes'], summary['edges'])
    records, roots, internal = extract(folder, graph)
    src = HERE / 'fixture/app' if ds == 'fixture' else work / ds
    source_files = {str(f.relative_to(src)) for f in src.rglob('*.java')}
    file_nodes = {d['NAME'].strip('"') for _, d in graph.nodes(data=True) if d.get('label') == '"FILE"'}
    stats = dict(dataset=ds, mode=mode, repeat=rep, order=run['order'], inputs=len(source_files),
                 parsed=scan['summary']['parsed'], generated=scan['summary']['cpgGenerated'],
                 file_nodes=len(file_nodes & source_files), warnings=scan['summary']['warnings'],
                 scan_errors=scan['summary']['errors'], javac_errors=errors, nodes=len(graph),
                 edges=graph.number_of_edges(), bytes=run['bytes'], roots=roots,
                 reachable=len({name for path in (folder / 'result/sample').glob('*.flow.json')
                                for name in read(path)['methods']}), sites=len(truth),
                 extras=sum(len(v) for k, v in records.items() if k not in truth),
                 ambiguous=sum(len(records.get(k, [])) > 1 for k in truth))
    assert source_files == {f['path'] for f in scan['files']}
    zeros = {f'{stage}_{verdict}': 0 for stage in ['javac', 'joern', 'own']
             for verdict in ['exact', 'owner', 'other', 'unknown', 'missing']}
    groups = defaultdict(lambda: Counter(zeros))
    details = []
    statuses = {}
    fixture_lines = (src / 'demo/Entry.java').read_text().splitlines() if ds != 'release' else None
    for key, (ref, kind) in sorted(truth.items()):
        entries = records.get(key, [])
        r = entries[0] if len(entries) == 1 else {}
        model = compare(r.get('target'), ref)
        stock = compare(r.get('stock'), ref)
        javac = compare(java[key][0], ref)
        impl = markers.get(key)
        edges = r.get('edges', [])
        bucket = ('source' if ref.startswith(('demo.', 'retrofit2.converter.gson.')) else
                  'jdk' if ref.startswith('java.') else 'dependency')
        tag = fixture_lines[int(key[1]) - 1].split('//')[-1].strip() if fixture_lines else None
        values = Counter({'sites': 1, 'matched': int(bool(r)), f'joern_{model}': 1, f'own_{stock}': 1,
                          f'javac_{javac}': 1, 'own_changed': int(r.get('target') != r.get('stock')),
                          'edge_decl': int(ref in edges), 'edge_multi': int(len(edges) > 1),
                          'edge_empty': int(not edges), 'decl_internal': int(ref in internal),
                          'edge_decl_external': int(ref in edges and ref not in internal),
                          'edge_named': int(r.get('target') in edges),
                          'exact_expanded': int(stock == 'exact' and r.get('expanded', False)),
                          'flow_exact': int(stock == 'exact' and r.get('flow', False))})
        for metric in ['caller', 'before', 'after', 'flow', 'expanded', 'external']:
            values[metric] = int(r.get(metric, False))
        if impl:
            values.update({'witnesses': 1, 'decl_impl_differ': int(ref != impl),
                           'edge_impl': int(impl in edges), 'edge_impl_only': int(edges == [impl]),
                           'named_impl': int(impl == r.get('target')),
                           'own_impl_expanded': int(impl == r.get('stock') and r.get('expanded', False))})
        for group in ['all', 'scope/' + bucket, 'declaration/' + kind] + (['case/' + tag] if tag else []):
            groups[group].update(values)
        details.append((key, ref, java[key], impl, r))
        statuses[key] = (model, stock, values['flow'], values['edge_decl'])
    # Per-site data stays private in the run folder, including all public release symbols.
    save(folder / 'local-details.json', details)
    stats.update(dot_sha256=run['dot'], oracle_sha256=digest(truth_dir / 'oracle.out'),
                 witness_sha256=digest(truth_dir / 'witness.out') if markers else '',
                 semantic_sha256=stable(details))
    for stage in ['javac', 'parse', 'export', 'builder', 'witness']:
        for metric in ['wall_s', 'cpu_s', 'rss_kib']:
            stats[stage + '_' + metric] = run['cost'].get(stage, {}).get(metric, '')
    return stats, dict(groups), statuses


def table(path, rows):
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, restval=0, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def main(work, output):
    output.mkdir()
    datasets = [*DATA, 'assigned']
    cases = [(work, rep, ds, mode) for ds in datasets for mode in MODES for rep in [1, 2]]
    with ProcessPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(analyze, cases))
    runs, metrics, transitions, seen = [], [], [], {}
    for stats, groups, statuses in results:
        ds, mode, rep = stats['dataset'], stats['mode'], stats['repeat']
        runs.append(stats)
        if rep == 2:
            for field in ['semantic_sha256', 'oracle_sha256', 'witness_sha256']:
                assert seen[ds, mode][0][field] == stats[field], (ds, mode, field)
            assert seen[ds, mode][1] == groups
            continue
        seen[ds, mode] = stats, groups, statuses
        for group, values in sorted(groups.items()):
            metrics.append(dict(dataset=ds, mode=mode, group=group, **values))
        print(ds, mode, dict(groups['all']))
    for ds in datasets:
        for comparison in ['decoy', 'full']:
            before, after = (seen[ds, mode][2] for mode in ['none', comparison])
            assert before.keys() == after.keys()
            for index, metric in enumerate(['joern', 'own', 'flow', 'edge_decl']):
                pairs = Counter((before[k][index], after[k][index]) for k in before)
                transitions.extend(dict(dataset=ds, comparison=comparison, metric=metric,
                                        baseline=a, result=b, sites=n) for (a, b), n in sorted(pairs.items()))
    for ds in datasets:
        for mode in MODES:
            assert seen[ds, mode][0]['oracle_sha256'] == seen[ds, 'full'][0]['oracle_sha256']
    for mode in MODES:
        for column in ['oracle_sha256', 'witness_sha256']:
            assert seen['fixture', mode][0][column] == seen['assigned', mode][0][column]
    save(output / 'metadata.json', read(work / 'metadata.json'))
    table(output / 'runs.csv', runs)
    table(output / 'metrics.csv', metrics)
    table(output / 'pairs.csv', transitions)


if __name__ == '__main__':
    main(*[Path(p).resolve() for p in sys.argv[1:]])
