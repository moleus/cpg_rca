"""Run one real checkout snapshot, before reading any runtime witnesses."""
import csv
import json
from collections import Counter
from pathlib import Path
import re
import sys
import tempfile
from time import perf_counter

import builder
from eval.coverage import service_metrics
from src.offline.entrypoint import EntrypointDetector
from src.offline.flow import EntrypointFlow
from src.offline.method import _attr, _edge_label, _label


def graph_audit(g, native):
    with native.open() as f:
        expected = Counter((r['call'], r['method']) for r in csv.DictReader(f, delimiter='\t'))
    actual = Counter((u, v) for u, v, e in g.edges(data=True) if _edge_label(e) == 'CALL')
    assert expected == actual and expected
    assert all(_label(g, u) == 'CALL' and _label(g, v) == 'METHOD' for u, v in actual)
    meta, = (i for i in g if _label(g, i) == 'META_DATA')
    return dict(nodes=len(g), edges=g.number_of_edges(), native_count=actual.total(),
                distinct=len(actual), version=_attr(g, meta, 'VERSION'),
                overlays=_attr(g, meta, 'OVERLAYS'))


def markers(src):
    marks = {}
    for i, line in enumerate(src.read_text().splitlines(), 1):
        m = re.search(r'// (?:site |@)(\w+)\s*$', line)
        if m and not m[1].startswith('ref_'):
            marks[i] = m[1]
    assert len(set(marks.values())) == len(marks)
    assert len(marks) == {'Calls.java': 20, 'Parcel.java': 12}[src.name]
    return marks


def by_site(g, src, patched):
    detector = EntrypointDetector(g)
    internal = detector._collect_internal_methods()
    cg = detector._build_call_graph(internal)
    flow = EntrypointFlow(g, max_depth=1)
    idx = flow._fn_index
    rows = {}
    for line, site in markers(src).items():
        cid, = (n for n in g if _label(g, n) == 'CALL' and _attr(g, n, 'LINE_NUMBER') == str(line)
                and not _attr(g, n, 'NAME').startswith('<'))
        owner, = {u for u, _, d in g.in_edges(cid, data=True)
                  if u in internal and _edge_label(d) == 'CONTAINS'}
        caller = _attr(g, owner, 'FULL_NAME')
        declared = _attr(g, cid, 'METHOD_FULL_NAME')
        raw = {v for _, v, d in g.out_edges(cid, data=True) if _edge_label(d) == 'CALL'}
        # Reference policy from DOT attributes, independent of CallTargets.
        concrete = set()
        for v in raw & internal.keys():
            name = _attr(g, v, 'FULL_NAME')
            flags = {_attr(g, mod, 'MODIFIER_TYPE') for _, mod, edge in g.out_edges(v, data=True)
                     if _edge_label(edge) == 'AST' and _label(g, mod) == 'MODIFIER'}
            if 'ABSTRACT' not in flags and v != owner and idx.get(name) == v:
                concrete.add(name)
        ordered = sorted(concrete, key=lambda x: (x != declared, x))
        fallback = [declared] if declared in idx and declared != caller else []
        expected = ordered[:2] if patched and raw else fallback
        result = flow.build(owner)
        mg = result.sequence[0].method_graph
        call, = (c for c in mg.call_sites if c.node_id == cid)
        assert call.method_full_name == declared
        if patched:
            assert set(call.native_method_ids) == raw and len(call.native_method_ids) == len(raw)
        selected = [x.method_graph.full_name for x in result.sequence if x.via_call_node_id == cid]
        assert selected == expected, (site, selected, expected)
        assert all(cg.has_edge(owner, idx[x]) for x in selected)
        assert len(selected) <= 2 and len(set(selected)) == len(selected)
        assert max(x.depth for x in result.sequence) <= 1
        units = [u for u in builder.serialize_flow(result)['methods'][caller]['nodes']
                 if cid in u['call_node_ids']]
        # The original return merger can discard the call-bearing semantic unit.
        if src.name == 'Parcel.java':
            unit, = units
            body_names = [x for x in unit['internal_callee_full_names'] if x != caller]
            assert body_names == selected and set(selected) <= set(unit['callee_full_names'])
        rows[site] = dict(line=line, caller=caller, declared=declared,
                          raw=sorted(_attr(g, n, 'FULL_NAME') for n in raw),
                          pool=ordered, selected=selected, serialized=bool(units))
    return dict(sites=rows, method_edges=cg.number_of_edges(),
                roots=sorted(ep.full_name for ep in detector.detect()))


def pipeline(g):
    # Same stages as builder.process_service, reusing the already parsed graph.
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        templates, _ = builder.build_log_trie(g, root)
        rows = builder.build_entrypoint_artifacts(g, templates, root)
        assert rows and all(row['status'] == 'ok' for row in rows)
        row, = (r for r in rows if r['entrypoint_full_name'].startswith('parcel.Parcel.send:'))
        flow = json.loads((root / row['flow_file']).read_text())
        fsm = json.loads((root / row['fsm_file']).read_text())
        methods = {v['method_node_id'] for v in flow['methods'].values()}
        reachable = {t.call_node_id for t in templates if t.method_node_id in methods}
        visible = {t['log_call_node_id'] for t in fsm['transitions']} & reachable
        return dict(coverage=service_metrics(root), successful=len(rows),
                    send=dict(methods=sorted(flow['methods']), reachable=len(reachable),
                              visible=len(visible), direct=sorted({n for s in fsm['states']
                                                                 for n in s['direct_methods']})))


def main():
    directory, source, out, mode = sys.argv[1:]
    directory = Path(directory)
    source = Path(source)
    t = perf_counter()
    g = builder.load_cpg(directory / 'export.dot')
    print(mode, source.name, 'single DOT parse seconds', round(perf_counter()-t, 3), flush=True)
    stats = graph_audit(g, directory / 'native.tsv')
    if mode == 'fallback':
        edges = [(u, v, k) for u, v, k, d in g.edges(data=True, keys=True)
                 if _edge_label(d) == 'CALL']
        g.remove_edges_from(edges)
    data = by_site(g, source, mode != 'base')
    data['stats'] = stats
    if source.name == 'Parcel.java':
        data['pipeline'] = pipeline(g)
    Path(out).write_text(json.dumps(data, sort_keys=True, indent=2) + '\n')


if __name__ == '__main__':
    assert __debug__
    main()
