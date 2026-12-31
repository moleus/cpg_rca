"""Small adversarial graph controls for the patched snapshot only."""
from types import SimpleNamespace
import unittest

import networkx as nx

from src.offline.entrypoint import EntrypointDetector
from src.offline.flow import EntrypointFlow
from src.offline.method import CallSite, CallTargets, MethodConstructor, native_method_ids


def method(g, name, external=False, full=None):
    g.add_node(name, label='"METHOD"', NAME=f'"{name}"', FULL_NAME=f'"{full or name}"',
               IS_EXTERNAL=f'"{str(external).lower()}"')


def site(g, caller, call, declared, edges):
    g.add_node(call, label='"CALL"', NAME='"work"', CODE='"work()"',
               METHOD_FULL_NAME=f'"{declared}"', LINE_NUMBER='"2"')
    for edge in ['AST', 'CONTAINS', 'CFG']:
        g.add_edge(caller, call, label=f'"{edge}"')
    for target in edges:
        g.add_edge(call, target, label='"CALL"')


def fixture(declared, *edges):
    g = nx.MultiDiGraph()
    for name in ['Root', 'Zulu', 'Beta', 'Alpha', '<init>', 'Abstract', 'Other']:
        method(g, name)
    method(g, 'Outside', external=True)
    g.add_node('mod', label='"MODIFIER"', MODIFIER_TYPE='"ABSTRACT"')
    g.add_edge('Abstract', 'mod', label='"AST"')
    site(g, 'Root', 'c', declared, edges)
    return g


class NativeTests(unittest.TestCase):
    def check_targets(self, g, expected):
        detector = EntrypointDetector(g)
        cg = detector._build_call_graph(detector._collect_internal_methods())
        self.assertEqual(set(cg.successors('Root')), set(expected))
        self.assertEqual(bool(detector.detect()), bool(expected))
        flow = EntrypointFlow(g)
        self.assertEqual(set(flow.all_entrypoints()), set(cg.nodes) - set(expected))
        result = flow.build('Root')
        expanded = [x.method_graph.method_node_id for x in result.sequence[1:]]
        self.assertEqual(expanded, expected)
        unit = result.semantic_graphs['Root'].nodes['c']
        self.assertEqual(unit.internal_callee_full_names, expected)
        self.assertTrue(set(expected) <= set(unit.callee_full_names))
        return result

    def test_exact_before_lexical_and_no_fill_with_unrelated_names(self):
        for edges in [('Beta', 'Alpha', 'Zulu'), ('Zulu', 'Alpha', 'Beta')]:
            self.check_targets(fixture('Zulu', *edges), ['Zulu', 'Alpha'])
        self.check_targets(fixture('Zulu', 'Beta'), ['Beta'])

    def test_duplicate_edges_and_reversed_edge(self):
        g = fixture('Alpha', 'Beta', 'Beta', 'Alpha', 'Alpha')
        g.add_edge('Other', 'c', label='"CALL"')
        self.assertEqual(len(native_method_ids(g, 'c')), 2)
        self.check_targets(g, ['Alpha', 'Beta'])

    def test_no_graph_and_legacy_callsite(self):
        self.assertEqual(native_method_ids(None, 'c'), ())
        old = CallSite('c', 'work', 'Beta', 'work()', '2', '1')
        index = CallTargets(None, {'Beta': 'b'})
        self.assertEqual(index.for_site('Root', old), ('Beta',))
        self.assertEqual(index.for_site('Root', SimpleNamespace(method_full_name='Beta')), ('Beta',))
        self.assertEqual(index.resolve('Root', 'Beta', ('stale',)), ('Beta',))

    def test_missing_edges_and_unresolved_field(self):
        self.check_targets(fixture('Alpha'), ['Alpha'])
        self.check_targets(fixture(''), [])
        self.check_targets(fixture('', 'Beta'), ['Beta'])
        self.check_targets(fixture('<unresolvedNamespace>.work', 'Beta'), ['Beta'])

    def test_non_call_evidence_is_never_native(self):
        g = fixture('Outside')
        g.add_node('ref', label='"METHOD_REF"')
        g.add_node('bind', label='"BINDING"')
        g.add_edge('c', 'ref', label='"ARGUMENT"')
        g.add_edge('ref', 'Beta', label='"REF"')
        g.add_edge('c', 'bind', label='"CALL"')
        g.add_edge('bind', 'Alpha', label='"REF"')
        g.add_edge('c', 'Other', label='"REF"')
        self.assertEqual(native_method_ids(g, 'c'), ())
        self.check_targets(g, [])

    def test_external_only_no_name_based_internal_substitution(self):
        r = self.check_targets(fixture('Outside', 'Outside'), [])
        self.assertEqual([x.callee_full_name for x in r.external_calls], ['Outside'])
        self.check_targets(fixture('Alpha', 'Outside'), [])
        r = self.check_targets(fixture('Outside', 'Beta', 'Outside'), ['Beta'])
        self.assertEqual(r.external_calls, [])

    def test_abstract_generated_and_self_do_not_spend_slots(self):
        self.check_targets(fixture('Abstract', 'Abstract', 'Root', '<init>', 'Beta', 'Alpha'),
                           ['Alpha', 'Beta'])
        self.check_targets(fixture('Abstract', 'Abstract'), [])
        self.check_targets(fixture('Root', 'Root'), [])

    def test_mutual_recursion_and_depth(self):
        g = fixture('wrong', 'Alpha')
        site(g, 'Alpha', 'c2', '', ['Root'])
        result = EntrypointFlow(g).build('Root')
        self.assertEqual(result.total_invocations, 2)
        self.assertEqual(result.cycle_warnings, ['Root'])
        limited = EntrypointFlow(g, max_depth=0).build('Root')
        self.assertTrue(limited.max_depth_reached)
        self.assertEqual(limited.total_invocations, 1)

    def test_captured_evidence_survives_graph_detachment(self):
        g = fixture('Zulu', 'Beta')
        flow = EntrypointFlow(g)
        call, = MethodConstructor(g).build('Root').call_sites
        self.assertEqual(call.method_full_name, 'Zulu')
        g.clear()
        self.assertEqual(flow._targets.for_site('Root', call), ('Beta',))

    def test_different_node_with_same_full_name_cannot_replace_target(self):
        g = fixture('Alpha', 'Alpha')
        method(g, 'copy', full='Alpha')
        # The original index is last-wins. The edge to Alpha must not expand copy.
        self.assertEqual(EntrypointFlow(g).build('Root').total_invocations, 1)

    def test_budget_is_per_site_and_shared_callee_expands_once(self):
        g = fixture('Zulu', 'Zulu', 'Beta')
        site(g, 'Root', 'd', 'Alpha', ['Alpha', 'Beta'])
        # One sequential CFG. The builder starts at the first reachable anchor.
        for key, data in list(g['Root']['d'].items()):
            if data['label'] == '"CFG"':
                g.remove_edge('Root', 'd', key)
        g.add_edge('c', 'd', label='"CFG"')
        result = EntrypointFlow(g).build('Root')
        self.assertEqual(result.total_invocations, 4)
        units = result.semantic_graphs['Root'].nodes
        self.assertEqual(units['c'].internal_callee_full_names, ['Zulu', 'Beta'])
        self.assertEqual(units['d'].internal_callee_full_names, ['Alpha', 'Beta'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
