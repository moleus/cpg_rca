"""Real DOT -> builder artifacts -> root-indexed FSM comparisons and Java witnesses."""
import copy
import csv
import gc
import json
from collections import Counter
from pathlib import Path
from statistics import median
import sys
import tempfile
from time import perf_counter_ns

import networkx as nx

from language import Machine, catalog, literal


def write(path, data):
    path.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")


def read(path):
    return json.loads(path.read_text())


def audit(g, native):
    with native.open() as f:
        raw = Counter((r['call'], r['method']) for r in csv.DictReader(f, delimiter='\t'))
    pairs = Counter((u, v) for u, v, e in g.edges(data=True) if e.get('label') == '"CALL"')
    assert pairs and pairs == raw
    return dict(nodes=len(g), edges=g.number_of_edges(), calls=pairs.total())


def roots_and_choices(b, g):
    d = b.EntrypointDetector(g)
    internal = d._collect_internal_methods()
    cg = d._build_call_graph(internal)
    flow = b.EntrypointFlow(g, max_depth=1)
    idx = flow._fn_index
    assert set(idx.values()) == set(internal)
    choices = {}
    # Check every internal site prior to first-visit suppression in the DFS.
    for owner, node in idx.items():
        for c in flow._mc.build(node).call_sites:
            targets = (flow._targets.for_site(owner, c) if hasattr(flow, '_targets')
                       else [c.method_full_name])
            picked = [n for n in targets if n in idx and n != owner]
            assert len(set(picked)) == len(picked) <= 2
            if picked:
                choices[owner + '#' + c.node_id] = picked
    return dict(roots=[(e.node_id, e.full_name) for e in d.detect()],
                alternate_roots=sorted(flow.all_entrypoints()),
                structural_edges=sorted(cg.edges()), candidates=choices)


def build(b, g, out):
    out.mkdir()
    templates, _ = b.build_log_trie(g, out)
    index = b.build_entrypoint_artifacts(g, templates, out)
    assert all(i['status'] == 'ok' for i in index)
    fsms, facts = {}, {}
    for row in index:
        flow = read(out / row['flow_file'])
        fsm = read(out / row['fsm_file'])
        root = row['entrypoint_full_name']
        assert flow['entrypoint_full_name'] == fsm['entrypoint_full_name'] == root
        assert root not in fsms
        fsms[root] = fsm
        facts[root] = dict(methods=sorted(flow['methods']), cycles=sorted(flow['cycle_warnings']),
                           truncated=flow['max_depth_reached'])
    return fsms, facts


def observe(fsms, trace):
    roots = {root.split(':')[0]: m for root, m in fsms.items()}
    assert len(roots) == len(fsms)
    rows = []
    for line in trace.read_text().splitlines():
        if line.startswith('@@'):
            rows.append(dict(root=line[2:], word=[]))
        else:
            rows[-1]['word'].append(line)
    for r in rows:
        m = roots.get(r['root'])
        r['status'] = ('no_root' if m is None else 'accepted' if
                       Machine(m, literal).accepts(r['word']) else 'rejected')
    return rows


def metrics(b, g, root, info, coverage, trace):
    fsms, facts = build(b, g, root)
    assert [(m['entrypoint_node_id'], k) for k, m in fsms.items()] == info['roots']
    for m in fsms.values():
        for edge in m['transitions']:
            # Check that each raw template is the exact Java literal plus the project marker.
            code = json.loads(g.nodes[edge['log_call_node_id']]['CODE'])
            assert code == 'System.err.println("' + literal(edge) + '")'
    totals = dict(roots=len(fsms), flow_methods=sum(len(f['methods']) for f in facts.values()),
                  fsm_states=sum(len(m['states']) for m in fsms.values()),
                  transitions=sum(len(m['transitions']) for m in fsms.values()),
                  flow_bytes=sum(p.stat().st_size for p in root.glob('*.flow.json')),
                  fsm_bytes=sum(p.stat().st_size for p in root.glob('*.fsm.json')))
    summary = dict(**info, totals=totals, coverage=coverage(root), flows=facts,
                   observed=observe(fsms, trace))
    return fsms, summary


def relay_checks(modules, g, machines, snapshots):
    result = {}
    for variant, b in modules.items():
        detector = b.EntrypointDetector(g)
        cg = detector._build_call_graph(detector._collect_internal_methods())
        flow = b.EntrypointFlow(g, max_depth=5)
        nodes = {n.split(':')[0]: i for n, i in flow._fn_index.items()}
        components = list(nx.weakly_connected_components(cg))
        island = {nodes['relay.Island.ping'], nodes['relay.Island.pong']}
        assert island in components and nx.is_strongly_connected(cg.subgraph(island))
        assert {nodes['relay.Alone.pulse']} in components
        assert {nodes['relay.Disk.batch'], nodes['relay.Disk.size']} in components
        subset = island | {nodes['relay.Alone.pulse']}
        ast = set().union(*(flow._mc.build(i).ast_node_ids for i in subset))
        isolated = g.subgraph(ast).copy()
        assert not b.EntrypointDetector(isolated).detect()
        with tempfile.TemporaryDirectory() as work:
            assert build(b, isolated, Path(work) / 'only')[0] == {}
        probe = flow.build(nodes['relay.Island.ping'])
        assert probe.total_invocations == 2 and len(probe.cycle_warnings) == 1
        run = next(f for n, f in snapshots[variant]['flows'].items() if n.startswith('relay.Relay.run:'))
        assert not run['truncated']
        if variant != 'base':
            assert len(run['cycles']) == 1 and any('Counter.down:' in x for x in run['methods'])
        result[variant] = dict(no_root_catalog=0, island_explicit_visits=probe.total_invocations,
                               cycle_warnings=probe.cycle_warnings)
    # A real artifact corruption that keeps root, event multiset and state/edge counts.
    fixed = machines['ac']
    key = next(x for x in fixed if x.startswith('relay.Disk.batch:'))
    changed = copy.deepcopy(fixed[key])
    first = next(e for e in changed['transitions'] if literal(e) == 'copy')
    last = next(e for e in changed['transitions'] if literal(e) == 'sync')
    for k in ('template', 'log_call_node_id'):
        first[k], last[k] = last[k], first[k]
    diff = catalog({key: fixed[key]}, {key: changed})
    assert not diff['physical'][key]['equal'] and not diff['text'][key]['equal']
    result['swapped_copy_sync'] = diff
    return result


def benchmark(modules, g, roots):
    # In-memory detector + FLOW + FSM. Measure a second pass with the same fixed roots.
    # Exclude DOT parsing, template discovery, disk I/O and instrumentation.
    templates = modules['base'].cpg_parser.build_templates_from_cpg(g, max_ddg_depth=5)

    def run(b, fixed):
        selected = roots if fixed else [e.node_id for e in b.EntrypointDetector(g).detect()]
        flow = b.EntrypointFlow(g, max_depth=5, max_paths=50)
        extractor = b.LogFlowExtractor(templates)
        builds = [flow.build(n) for n in selected]
        return [len(builds), sum(r.total_invocations for r in builds),
                sum(len(extractor.extract(r).transitions) for r in builds)]

    reports = {}
    for fixed in [False, True]:
        counts = {k: run(b, fixed) for k, b in modules.items()}
        samples = {k: [] for k in modules}
        names = list(modules)
        for i in range(12):
            for name in names[i % 3:] + names[:i % 3]:
                gc.collect()
                start = perf_counter_ns()
                result = run(modules[name], fixed)
                samples[name].append(round((perf_counter_ns() - start) / 1e6, 4))
                assert result == counts[name]
        reports['same_roots' if fixed else 'own_detector'] = {
            k: dict(samples_ms=v, median_ms=median(v), roots_methods_transitions=counts[k])
            for k, v in samples.items()}
    return reports


def main():
    base, coupled, ac, t, relay, out = [Path(x).resolve() for x in sys.argv[1:]]
    sys.path.insert(0, str(t))
    from bench import snapshot
    modules = {k: snapshot(p) for k, p in [('base', base), ('t', coupled), ('ac', ac)]}
    sys.path.insert(0, str(base))
    from eval.coverage import service_metrics
    timers = {}
    for fixture, data in [('parcel', t / 'results'), ('relay', relay)]:
        g = modules['base'].load_cpg(data / 'export.dot')
        stats = audit(g, data / 'native.tsv')
        machines, snapshots = {}, {}
        with tempfile.TemporaryDirectory(dir=out) as work:
            for k, b in modules.items():
                info = roots_and_choices(b, g)
                machines[k], snapshots[k] = metrics(
                    b, g, Path(work) / k, info, service_metrics, relay / (fixture + '.stderr'))
        a, b, c = [snapshots[k] for k in ('base', 't', 'ac')]
        comparisons = {k: catalog(machines['base'], machines[k]) for k in ('t', 'ac')}
        result = dict(graph=stats, variants=snapshots, comparisons=comparisons)
        write(out / (fixture + '.json'), result)
        write(out / (fixture + '-fsms.json'), machines)
        if not comparisons['ac']['equal'] or a['observed'] != c['observed']:
            raise SystemExit(f'{fixture} lost equivalence. Inspect {out} before further experiments.')
        assert all(a[field] == c[field] for field in ('roots', 'alternate_roots', 'structural_edges'))
        assert b['candidates'] == c['candidates'] != a['candidates']
        assert all(c['flows'][n] == b['flows'][n] for n in c['flows'].keys() & b['flows'].keys())
        if fixture == 'parcel':
            assert [s['coverage']['visible'] for s in (a, b, c)] == [3, 1, 3]
            assert [x['word'] for x in c['observed'] if x['status'] == 'accepted'] == [
                ['air'], ['rail'], ['van']]
            assert not comparisons['t']['equal']
        else:
            result['controls'] = relay_checks(modules, g, machines, snapshots)
            write(out / 'relay.json', result)
        print(fixture, stats, 'equal', comparisons['ac']['equal'], flush=True)
        for k, s in snapshots.items():
            print(k, s['totals'], Counter(x['status'] for x in s['observed']), flush=True)
        timers[fixture] = benchmark(modules, g, [i for i, _ in a['roots']])
        write(out / 'timing.json', timers)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Use Python with assertions enabled')
    main()
