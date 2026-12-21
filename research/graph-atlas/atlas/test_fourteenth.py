"""Run from graph-atlas with python -Bm atlas.test_fourteenth "$W" after both builds."""

import csv
import itertools
import os
import sys
import unittest

from whole.fourteenth_paths import Step, check, parse, walk


class Scenarios(unittest.TestCase):
    def test_sites(self):
        from .fourteenth_graph import Pair

        worker = Pair(heap=768)
        summaries = []
        try:
            for field in (False, True):
                body = "f=p;return f;" if field else "return p;"
                program = f"""class V {{
static int source(){{return 7;}} static void error(int p){{}}
static int f;static int id(int p){{{body}}}
static void set(){{error(id(source()));}} static void observe(){{error(id(0));}}
}}"""
                files = {"V.java": program.encode()}
                seeds = {"anchors": ["V.java:4-4 observe"], "stack": [], "lines": []}
                raw, tags, dump = [], [], []
                worker.output = tags.append
                worker.baseline = worker.reference(files, seeds, lambda _: True)
                stats = worker.run(files, seeds, lambda _: True, raw.append)
                assert stats["diagnostics"] == 0
                trees, starts, count, h, n = parse(tags, raw)
                assert count == 5 and h == worker.proof and n == 8
                worker.tagged.run(files, seeds, lambda _: True, dump.append, dump=True)
                lines = [line.decode().strip().split("\t") for line in dump]
                edges = {(int(r[1]), int(r[2]), r[3]) for r in lines if r[0] == "E"}
                nodes = {int(r[1]): r[2:] for r in lines if r[0] == "N"}
                calls = {
                    int(node[2]): i
                    for i, node in nodes.items()
                    if node[3:5] == ["call", "id"]
                }
                assert len(calls) == 2 and {nodes[n][1] for n in calls.values()} == {
                    "4"
                }
                for m, tree in enumerate(trees):
                    [(start, d)] = [
                        (n, d) for i, k, n, d in starts if i == 4 and m == k
                    ]
                    path = walk(tree, start, d)
                    enter = path[0].site
                    leave = path[-2].site
                    assert (enter, leave) == (calls[4], calls[5]) and enter != leave

                    def record(name, steps, edges=edges, m=m, enter=enter):
                        assert all(
                            (s.node, s.parent, s.relation) in edges for s in steps
                        )
                        assert all(
                            s.parent == t.node for s, t in itertools.pairwise(steps)
                        )
                        result = check(steps)
                        summaries.append(
                            [
                                name,
                                m,
                                len(steps),
                                enter,
                                steps[-2].site,
                                *result,
                                int(result.accepted),
                            ]
                        )
                        return result

                    result = record("field" if field else "mismatch", path)
                    assert result.accepted == field and result.conflicts == int(
                        not field
                    )
                    assert result.supplied == result.stored == field
                    if not field:
                        # The balanced detour exists in the complete synthetic graph.
                        # The direct operand to the same call is strictly shorter.
                        anchor = next(
                            i
                            for i, node in nodes.items()
                            if node[2:5] == ["4", "call", "error"]
                        )
                        assert (start, enter, "operand") in edges
                        matched = path[:-2] + [
                            path[-2]._replace(parent=enter, site=enter, edge=0),
                            Step(enter, anchor, "operand", 0, 0),
                        ]
                        result = record("matched_detour", matched)
                        assert result.accepted and result.matched == 1
                with self.assertRaises((KeyError, AssertionError)):
                    parse(tags[:-1], raw)
                with self.assertRaises(AssertionError):
                    parse(tags + tags[:1], raw)
        finally:
            worker.close()
        w = csv.writer(sys.stdout, lineterminator="\n")
        w.writerow(
            [
                "fixture",
                "mode",
                "length",
                "entered",
                "returned",
                *result._fields,
                "accepted",
            ]
        )
        w.writerows(summaries)

    def test_boundaries(self):
        def probe(*ops):
            return check([Step(i + 1, i + 2, r, 0, n) for i, (r, n) in enumerate(ops)])

        a, b = ("argument", 1), ("argument", 2)
        x, y = ("return", 1), ("return", 2)
        self.assertEqual(probe(a, b, y, x).matched, 2)
        self.assertEqual(probe(a, b, x, y).conflicts, 2)
        self.assertTrue(probe(x, b).accepted)
        self.assertTrue(probe(a, ("load", 0), y).accepted)
        self.assertTrue(probe(a, ("store", 0), y).accepted)
        self.assertFalse(probe(a, ("return", 0)).accepted)
        self.assertEqual(probe(("argument", 0), ("return", 0)).missing, 2)


if __name__ == "__main__":
    assert __debug__ and os.environ["ATLAS_INTAKE"] == "fourteenth"
    unittest.main(argv=[sys.argv[0]])
