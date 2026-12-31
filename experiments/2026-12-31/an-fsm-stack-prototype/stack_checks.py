"""Benign regression and counterexample cases on the patched extractor and real CPG."""
import contextlib
import io
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path.cwd()))
import builder as b
from inputs import read_graph
from language import NFA
from worker import aj_flow
from model import Case
from src.offline.flow import SemanticUnitKind as K


def fixture(**program):
    return aj_flow(Case('test', 'test', program))


def extract(data, k=8, **kwargs):
    flow, templates = data
    f = b.LogFlowExtractor(templates, stack_depth=k, **kwargs).extract(flow)
    native = NFA(b.serialize_fsm(f), lambda e: e['log_call_node_id'], public=True)
    assert f.terminals == {sid for sid, state in f.states.items() if state.kind == 'RETURN_SEGMENT'}
    return f, native


class Stack(unittest.TestCase):
    def test_api_opt_in(self):
        flow, catalog = fixture(r=('ffD',), f=('X',))
        base = b.LogFlowExtractor(catalog).extract(flow)
        self.assertEqual([x.log_call_node_id for x in base.transitions], ['D'])
        self.assertIsNone(b.parse_args([]).fsm_stack_depth)
        self.assertEqual(b.parse_args(['--fsm-stack-depth', '0']).fsm_stack_depth, 0)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            b.parse_args(['--fsm-stack-depth', '-1'])
        for bad in [-1, 0.5, True]:
            with self.assertRaises(ValueError):
                b.LogFlowExtractor([], stack_depth=bad)

    def test_wrong_return_and_suffix_merge(self):
        f, m = extract(fixture(r=('AfBfD',), f=('g',), g=('h',), h=('X',)))
        self.assertFalse(f.warnings)
        self.assertTrue(m.accepts('AXBXD'))
        for wrong in ['AXD', 'AXBXBXD', 'AXBX', 'ABXD']:
            self.assertFalse(m.accepts(wrong))
        self.assertEqual({e.method_full_name for e in f.transitions if e.log_call_node_id == 'X'}, {'h'})

    def test_dangling_after_marker_keeps_prefix_only(self):
        flow, cat = fixture(r=('A',))
        graph = flow.semantic_graphs['r']
        graph.edges = {k: e for k, e in graph.edges.items() if e.source_id == 'r'}
        f, m = extract((flow, cat))
        self.assertTrue(f.warnings)
        self.assertEqual(m.enumerate(5), (set(), {(), ('A',)}))

    def test_missing_body_does_not_skip(self):
        flow, cat = fixture(r=('AfD',), f=('X',))
        del flow.semantic_graphs['f']
        f, m = extract((flow, cat))
        self.assertIn('stack: missing internal graph', f.warnings)
        self.assertFalse(m.accepts('AD'))
        self.assertFalse(m.accepts('A'))

    def test_logless_and_silent_cycle(self):
        flow, _ = fixture(r=('f',), f=('X',))
        graph = flow.semantic_graphs['f']
        x = next(u for u in graph.nodes.values() if 'X' in u.call_node_ids)
        graph.add_edge(x.node_id, 'f')
        f, m = extract((flow, []))
        self.assertTrue(m.accepts(''))
        self.assertFalse(f.transitions)
        graph.edges = {k: e for k, e in graph.edges.items() if e.target_id not in graph.return_node_ids}
        f, m = extract((flow, []))
        self.assertFalse(m.accepts(''))
        self.assertTrue(f.warnings)

    def test_cut_has_a_prefix_but_no_made_up_return(self):
        f, m = extract(fixture(r=('AfD',), f=('X',)), k=0)
        self.assertFalse(f.terminals)
        self.assertTrue(f.warnings)
        self.assertEqual(m.enumerate(3), (set(), {(), ('A',)}))

    def test_recursion_without_base(self):
        f, m = extract(fixture(r=('fD',), f=('f',)))
        self.assertFalse(m.accepts('D'))
        self.assertTrue(f.warnings)
        self.assertFalse(f.terminals)

    def test_recursion_into_root(self):
        flow, cat = fixture(r=('XfY', ''), f=('D',))
        call = next(u for u in flow.semantic_graphs['r'].nodes.values() if u.internal_callee_full_names)
        call.internal_callee_full_names = call.callee_full_names = ['r']
        f, m = extract((flow, cat), k=2)
        self.assertEqual({''.join(w) for w in m.enumerate(8)[0]}, {'', 'XY', 'XXYY'})
        self.assertTrue(f.warnings)

    def test_two_logs_in_folded_anchor(self):
        flow, cat = fixture(r=('AD',))
        x = next(u for u in flow.semantic_graphs['r'].nodes.values() if 'A' in u.call_node_ids)
        x.call_node_ids.append('D')
        f, _ = extract((flow, cat))
        self.assertIn('stack: ambiguous semantic unit', f.warnings)
        self.assertFalse(f.terminals)

    def test_call_at_return(self):
        flow, cat = fixture(r=('f',), f=('X',))
        call = next(u for u in flow.semantic_graphs['r'].nodes.values() if u.internal_callee_full_names)
        call.kind = K.RETURN
        _, m = extract((flow, cat))
        self.assertTrue(m.accepts('X'))
        self.assertFalse(m.accepts(''))

    def test_budget_discards_partial_output(self):
        f, _ = extract(fixture(r=('AfD',), f=('X',)), stack_budget=5)
        self.assertFalse(f.transitions or f.states)
        self.assertIn('budget', str(f.warnings))

    def test_multi_target_and_multi_successor(self):
        flow, cat = fixture(r=('fD', 'E'), f=('X',), g=('Y',))
        graph = flow.semantic_graphs['r']
        call = next(u for u in graph.nodes.values() if u.internal_callee_full_names)
        call.internal_callee_full_names.append('g')
        target = next(u for u in graph.nodes.values() if 'E' in u.call_node_ids)
        graph.add_edge(call.node_id, target.node_id, 'other')
        _, m = extract((flow, cat))
        self.assertEqual({''.join(w) for w in m.enumerate(3)[0]}, {'XD','YD','XE','YE','E'})

    def test_order_and_early_exit(self):
        flow, cat = fixture(r=('ffD',), f=('', 'X'))
        for g in flow.semantic_graphs.values():
            g.edges = dict(reversed(list(g.edges.items())))
        _, m = extract((flow, cat))
        self.assertEqual({''.join(w) for w in m.enumerate(5)[0]}, {'D', 'XD', 'XXD'})

    def test_exact_finds_longer_word(self):
        flow, cat = fixture(r=('A',))
        g = flow.semantic_graphs['r']
        n = next(u for u in g.nodes.values() if 'A' in u.call_node_ids)
        g.add_edge(n.node_id, 'r')
        _, m = extract((flow, cat))
        target = {tuple('A' * i) for i in range(1, 41)}
        self.assertEqual(m.enumerate(40)[0], target)
        self.assertEqual(m.exact(target)[1]['extra'], tuple('A' * 41))

    def test_flow_depth_is_independent(self):
        graph = read_graph(Path.cwd().parent, 'toys')
        tree = next(r for r in b.EntrypointDetector(graph).detect() if r.name == 'tree')
        analyzer = b.EntrypointFlow(graph, max_depth=5)
        flow = analyzer.build(tree.node_id)
        self.assertTrue(flow.max_depth_reached)
        f, _ = extract((flow, b.cpg_parser.build_templates_from_cpg(graph)), stack_flow=analyzer)
        self.assertFalse(f.terminals)
        self.assertIn('stack: missing internal graph', f.warnings)


if __name__ == '__main__':
    unittest.main()
