"""Reuse T's eleven scenarios, replacing only their shared coupled-topology helper."""
import unittest
import test_native as t


class Separated(t.NativeTests):
    def check_targets(self, g, expected):
        detector = t.EntrypointDetector(g)
        internal = detector._collect_internal_methods()
        cg = detector._build_call_graph(internal)
        declared = g.nodes["c"]["METHOD_FULL_NAME"].strip('"')
        structural = {declared} if declared in internal and declared != "Root" else set()
        self.assertEqual(set(cg.successors("Root")), structural)
        self.assertEqual(bool(detector.detect()), bool(structural))
        flow = t.EntrypointFlow(g)
        self.assertEqual(set(flow.all_entrypoints()), set(cg.nodes) - structural)
        result = flow.build("Root")
        self.assertEqual([x.method_graph.method_node_id for x in result.sequence[1:]], expected)
        unit = result.semantic_graphs["Root"].nodes["c"]
        self.assertEqual(unit.internal_callee_full_names, expected)
        self.assertTrue(set(expected) <= set(unit.callee_full_names))
        return result


if __name__ == "__main__":
    unittest.main(verbosity=2)
