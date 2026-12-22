import unittest

import numpy as np

from atlas.state_links import ARMS, combine, ends, qualified
from whole.path_mass import worst


def row(i, file="A", line=1, role=0, production=1):
    return ["", str(i), f"src/p/q/{file}.java:{line}-{line} f", str(production)] + ["0"] * 11 + [str(role)] + ["0"] * 9


class State(unittest.TestCase):
    def setUp(self):
        self.rows = [row(1, role=2), row(2, line=2), row(3, "B"), row(4, "B", 2),
                     row(5, "B", 3, production=0), row("u1")]
        self.files = {"src/p/q/A.java": b'this.state.values(); cfg.get("x.y"); o.getTitle();\r\nthis.state.put(k,v);',
                      "src/p/q/B.java": b'o.setTitle(v); cfg.put("x.y", x);\nthis.state = null;\no.setTitle(x);'}
        self.depth = np.array([[-1, 4, -1, 1, 2], [-1, 3, -1, -1, -1]])
        self.rank = np.arange(1, 7)

    def test_bounds_and_paths(self):
        scores, typed, credit, pairs, missing = combine(self.rows, self.files, ["p.q.B"], self.rank, self.depth)
        self.assertEqual(list(scores), list(ARMS))
        self.assertEqual(missing, 0)
        self.assertEqual(typed.tolist(), [False, False, True, True, False, False])
        self.assertEqual(pairs.tolist(), [0, 1, 2, 0, 0, 0])
        self.assertGreater(credit[2], credit[1])
        self.assertEqual(worst(scores["state"])[2], 1)
        self.assertTrue(all(len(v) == 6 for v in scores.values()))

    def test_keys(self):
        read, write = ends(b'this.x == null; s.putIfAbsent(FLAG,a); this.x++; x.isReady();', 1)
        self.assertEqual(set(read), {(1, b"x"), ("access", b"Ready")})
        self.assertEqual(set(write), {(1, b"x"), ("key", b"FLAG")})

    def test_same_candidate(self):
        files = {"src/p/q/A.java": b'getState(); setState(s);'}
        scores, mask, credit, pairs, invalid = combine([row(1)], files, [], [1], [[-1], [-1]])
        self.assertFalse(any((mask.any(), credit.any(), pairs.any(), invalid)))
        self.assertEqual(len({int(v[0]) for v in scores.values()}), 1)

    def test_ambiguity_and_missing_span(self):
        files = dict(self.files, **{"p/q/A.java": b"", "src/p/q/B.java": b""})
        self.assertEqual(qualified(files, ["p.q.A p.q.B x.p.q.A Foo"]), {"src/p/q/B.java"})
        _, _, _, _, invalid = combine(self.rows, files, [], self.rank, self.depth)
        self.assertEqual(invalid, 2)

    def test_ties_and_failures(self):
        pos = np.full(6, 6)
        result = combine(self.rows, self.files, [], pos, self.depth)[0]
        self.assertEqual(worst(result["soft"]).tolist(), [6, 2, 2, 6, 6, 6])
        with self.assertRaises(ValueError):
            combine(self.rows, self.files, [], np.ones(6, dtype=int), self.depth)
        self.rows[0][0] = "key"
        with self.assertRaises(ValueError):
            combine(self.rows, self.files, [], pos, self.depth)
