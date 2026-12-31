"""One isolated process per source snapshot. Run from the snapshot root."""
from collections import defaultdict
import gc
import json
from pathlib import Path
from statistics import median
import sys
import time
import tracemalloc

TREE = Path.cwd()
WORK = TREE.parent
NAME = TREE.name
sys.path.insert(0, str(TREE))
sys.path.insert(1, str(WORK / 'refs-aj'))

import builder as b
from inputs import read_graph, digest
from src.offline.flow import EntrypointFlowResult, SemanticFlowGraph, SemanticUnit, SemanticUnitKind
from src.offline.log import LogTemplateWithMethod
from model import cases, language, reference
from pinned import fixture_for


def write(path, x):
    path.write_text(json.dumps(x, sort_keys=True, indent=2) + '\n')


def aj_flow(case):
    plain, catalog = fixture_for(case.program)
    flow = EntrypointFlowResult('r', 'r', 'r')
    for owner, g in plain['methods'].items():
        graph = SemanticFlowGraph(owner, owner, owner)
        flow.semantic_graphs[owner] = graph
        for data in g['nodes']:
            unit = SemanticUnit(**{**data, 'kind': SemanticUnitKind(data['kind'])}, line='1')
            graph.nodes[unit.node_id] = unit
        graph.return_node_ids = set(g['return_node_ids'])
        for e in g['edges']:
            graph.add_edge(**e)
    templates = [LogTemplateWithMethod(k, owner, owner, 'same', ['same'], 1)
                 for k, owner in catalog.items()]
    return flow, templates


def aj():
    # Only the pinned fixture translator and independent fixed point are reused.
    variants = [None] if NAME != 'an' else [1, 2, 4, 8]
    results = {}
    for k in variants:
        group = defaultdict(list)
        for c in cases():
            flow, templates = aj_flow(c)
            fsm = b.LogFlowExtractor(templates, **({} if k is None else {'stack_depth': k})).extract(flow)
            arcs = defaultdict(list)
            for e in fsm.transitions:
                arcs[e.source].append((e.log_call_node_id, e.target))
            expected = reference(c)
            returned = {i for i, s in fsm.states.items() if s.kind == 'RETURN_SEGMENT'}
            for mode, final in [('normal', returned), ('public', fsm.terminals)]:
                if mode == 'public' and NAME != 'up':
                    assert final == returned
                    continue
                actual, _ = language(fsm.start_states, arcs, final, c.limit)
                if k is not None:
                    assert actual <= expected
                group[c.group + '_' + mode].append(dict(case=c.name, expected=len(expected),
                    extra=len(actual - expected), missing=len(expected - actual), exact=int(actual == expected),
                    states=len(fsm.states), edges=len(fsm.transitions), warnings=int(bool(fsm.warnings)),
                    sha256=digest(json.dumps(sorted(actual)).encode())))
        results[str(k) if k is not None else NAME] = {
            key: {**{field: sum(r[field] for r in rows) for field in
                     ['expected', 'exact', 'extra', 'missing', 'states', 'edges', 'warnings']},
                  'cases': len(rows), 'sha256': digest(json.dumps(rows, sort_keys=True).encode()),
                  **({'series': rows} if key.startswith('scale') else {})} for key, rows in group.items()}
    write(WORK / (NAME + '.aj'), results)


def roots(g):
    detector = b.EntrypointDetector(g)
    graph = detector._build_call_graph(detector._collect_internal_methods())
    return dict(detector=[(r.node_id, r.full_name) for r in detector.detect()],
                edges=sorted(graph.edges()), alternate=b.EntrypointFlow(g).all_entrypoints())


def build(service, depths):
    g = read_graph(WORK, service)
    identity = roots(g)
    write(WORK / (NAME + '.' + service + '.roots'), identity)
    for k in depths:
        label = NAME if k is None else NAME + str(k)
        out = WORK / 'built' / label / service
        out.mkdir(parents=True, exist_ok=True)
        tpl, _ = b.build_log_trie(g, out)
        opts = {} if k is None else dict(fsm_stack_depth=k)
        index = b.build_entrypoint_artifacts(g, tpl, out, flow_max_depth=10 if service == 'toys' else 5, **opts)
        assert all(r['status'] == 'ok' for r in index)
        pairs = []
        for r in index:
            f = json.loads((out / r['fsm_file']).read_text())
            pairs.append((f['entrypoint_node_id'], f['entrypoint_full_name']))
            if k is not None:
                assert set(f['terminal_states']) == {s['id'] for s in f['states'] if s['kind'] == 'RETURN_SEGMENT'}
        assert identity['detector'] == pairs
        print(label, service, len(index), sum(r['fsm_states'] for r in index), flush=True)


def bench():
    g = read_graph(WORK, 'toys')
    templates = b.cpg_parser.build_templates_from_cpg(g)
    analyzer = b.EntrypointFlow(g, max_depth=10)
    flows = {r.name: analyzer.build(r.node_id) for r in b.EntrypointDetector(g).detect()}
    names = ['tree', 'recurse', 'silentPush', 'loop']
    variants = {NAME: b.LogFlowExtractor(templates)}
    if NAME == 'an':
        variants = {'k' + str(d): b.LogFlowExtractor(templates, stack_depth=d, stack_flow=analyzer)
                    for d in [1, 2, 4, 6, 8, 12]}
        variants['semantic8'] = b.LogFlowExtractor(templates, stack_depth=8)
        out = WORK / 'built/semantic8/toys'
        out.mkdir(parents=True, exist_ok=True)
        for name, flow in flows.items():
            f = variants['semantic8'].extract(flow)
            write(out / (name + '.fsm.json'), b.serialize_fsm(f))

    def measure(x, flow):
        return x.extract(flow)

    stats = {}
    jobs = []
    for mode, extractor in variants.items():
        stats[mode] = {}
        for name in names:
            flow = flows[name]
            f = measure(extractor, flow)
            row = dict(states=len(f.states), transitions=len(f.transitions), us=[], peak_bytes=[])
            stats[mode][name] = row
            jobs.append((extractor, flow, row))
    # Time per extraction in batches, with allocation tracing disabled. Memory
    # runs have a fresh tracemalloc window and keep the result alive through sampling.
    for i in range(11):
        for x, flow, row in jobs[i:] + jobs[:i]:
            gc.collect()
            start = time.perf_counter_ns()
            for _ in range(5):
                measure(x, flow)
            row['us'].append(round((time.perf_counter_ns() - start) / 5000, 2))
    for i in range(5):
        for x, flow, row in jobs[i:] + jobs[:i]:
            gc.collect()
            tracemalloc.start()
            result = measure(x, flow)
            row['peak_bytes'].append(tracemalloc.get_traced_memory()[1])
            tracemalloc.stop()
            assert (len(result.states), len(result.transitions)) == (row['states'], row['transitions'])
            del result
    for _, _, row in jobs:
        for key in ['us', 'peak_bytes']:
            values = row[key]
            row[key] = dict(min=min(values), median=median(values), max=max(values))
    write(WORK / (NAME + '.bench'), stats)


if __name__ == '__main__':
    if sys.argv[1] == 'measure':
        bench()
    else:
        if NAME in ['base', 'up', 'an']:
            aj()
        for service in ['toys', 'parcel', 'relay']:
            depths = [None]
            if NAME == 'an':
                depths += [0, 1, 2, 4, 6, 8, 12] if service == 'toys' else [8]
            if NAME == 'acan':
                depths += [8]
            build(service, depths)
