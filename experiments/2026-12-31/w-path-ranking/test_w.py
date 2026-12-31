import inspect
import unittest
from dataclasses import replace
from math import prod

from evaluate import paired, score
from motifs import case, observe, SIZE, SIGNALS, WORLDS
from ranking import ARMS, Edge, Observation, rank


class RuleTests(unittest.TestCase):
    def fixture(self):
        # 0 -> 1 <- 2 by stored CALL, FLOW. 3 has only a mention and more text.
        return Observation(0, ((2, 1, 0), (3, 5, 1)), 0,
                           (Edge(0, 1, "CALL", 4), Edge(2, 1, "FLOW"),
                            Edge(1, 9, "CALL"), Edge(4, 2, "CALL"), Edge(0, 3, "REF")))

    def test_denominator_and_orientation(self):
        obs = self.fixture()
        p = rank(obs, "specific")
        self.assertEqual(p.order, [2, 3])
        self.assertEqual(p.best[2].denominator, 4*2*2)
        self.assertEqual(p.best[2].steps, ((0, 1, "+CALL", 1, 4), (1, 2, "-FLOW", 2, 1)))
        self.assertNotIn(3, p.best)
        self.assertEqual(rank(obs, "distance").order, [3, 2])
        self.assertEqual(rank(obs, "class").order, [2, 3])
        self.assertEqual(rank(obs, "text").order, [3, 2])
        self.assertEqual(rank(obs, "no_uncertainty").best[2].denominator, 4)

    def test_maximum_path_and_duplicates(self):
        obs = self.fixture()
        obs = replace(obs, edges=obs.edges + (Edge(0, 2, "CALL"), Edge(0, 2, "CALL", 4),
                                              Edge(0, 0, "FLOW"), Edge(0, 2, "CALL")))
        p = rank(obs, "specific")
        self.assertEqual(p.best[2].denominator, 2*3)
        self.assertEqual(len(p.best[2].steps), 1)
        self.assertEqual(p, rank(replace(obs, edges=obs.edges[::-1]), "specific"))

    def test_depth_and_ties(self):
        obs = Observation(0, ((3, 2, 1), (2, 2, 1)), 0,
                          (Edge(0, 8, "CALL"), Edge(8, 9, "CALL"), Edge(9, 3, "CALL")))
        for arm in ARMS:
            p = rank(obs, arm)
            self.assertEqual(p.order, [2, 3])
            self.assertEqual(p.best, {})

    def test_no_label_argument(self):
        self.assertEqual(tuple(inspect.signature(rank).parameters), ("obs", "arm"))
        self.assertEqual(set(Observation.__dataclass_fields__),
                         {"candidates", "class_hint", "edges", "anchor"})
        with self.assertRaises(ValueError):
            rank(replace(self.fixture(), candidates=((2, 1, 1), (2, 5, 0))), "specific")
        with self.assertRaises(ValueError):
            Edge(1, 3, "CALL", 0)

    def test_paired(self):
        p = paired([1, 0, 1, 0, 1], [1, 1, 0, 0, 0])
        self.assertEqual((p["wins"], p["losses"], p["both"], p["neither"]), (2, 1, 1, 1))
        self.assertEqual(p["delta_pp"], 20.0)
        with self.assertRaises(ValueError):
            paired([1], [])


class SimulationTests(unittest.TestCase):
    def test_paired_inputs_and_intervention(self):
        for i in range(5):
            c, gold, _ = case(i)
            self.assertEqual(case(i)[0], c)
            self.assertIn(gold, c.groups[c.route])
            a, b = [observe(i, c, world) for world in ("mixed", "wrong_edges")]
            self.assertEqual(a, observe(i, c, "null_label"))
            self.assertEqual(a.candidates, b.candidates)
            self.assertEqual(len(a.edges), len(b.edges))
            for x, y in zip(a.edges, b.edges):
                if x != y:
                    self.assertEqual(x.tail, a.anchor)
                    self.assertEqual(x.kind, "REF")
                    self.assertEqual(y, replace(x, kind="CALL"))
            self.assertEqual(rank(a, "distance").order, rank(b, "distance").order)

    def test_controls(self):
        c, gold, _ = case(42)
        for world in SIGNALS + ("positive",):
            obs = observe(42, c, world)
            self.assertEqual(set(rank(obs, "specific").order[:8]), set(c.groups[c.route]))
            if world != "positive":
                self.assertEqual(rank(obs, "no_"+world).order, rank(obs, "text").order)
        for world in ("wrong_confidence", "hub_cause"):
            obs = observe(42, c, world)
            self.assertIn(gold, rank(obs, "specific").order[-8:])
        for world in ("disconnected", "flat"):
            obs = observe(42, c, world)
            for arm in ("distance", "specific"):
                self.assertEqual(rank(obs, arm).order, rank(obs, "text").order)

    def test_pool_explanations_and_rival(self):
        c, gold, _ = case(7)
        for w in WORLDS:
            obs = observe(7, c, w)
            ps = {a: rank(obs, a) for a in ARMS}
            for p in ps.values():
                self.assertEqual(sorted(p.order), list(range(SIZE)))
            for node, path in ps["specific"].best.items():
                self.assertEqual(path.denominator, path.fanin * prod(s[3]*s[4] for s in path.steps))
                self.assertEqual(path.steps[0][0], obs.anchor)
                self.assertEqual(path.steps[-1][1], node)
            data, _, rival = score(obs, ps, gold)
            if rival is not None:
                for a, p in ps.items():
                    self.assertEqual(data[a]["beats_rival"],
                                     int(p.order.index(gold) < p.order.index(rival)))


if __name__ == "__main__":
    unittest.main()
