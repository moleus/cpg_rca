import unittest

from .source_roots import Projection, compare, partition


class SourceRoots(unittest.TestCase):
    def test_equal_and_changed_versions(self):
        files = {
            "java/pkg/X.java": b"v1",
            "scratch/A/pkg/X.java": b"v1",
            "scratch/asankha/V/pkg/X.java": b"v2",
            "scratch/asankha/W/pkg/X.java": b"v3",
            "scratch/Z.java": b"",
        }
        groups = partition(files)
        self.assertEqual(
            list(groups),
            ["main", "scratch", "scratch/A", "scratch/asankha/V", "scratch/asankha/W"],
        )
        self.assertEqual([len(g) for g in groups.values()], [1] * 5)

    def test_unique_keys_and_opposite_flows(self):
        joined, split = Projection(), Projection()
        for graph, keys in [(joined, "abcd"), (split, "cdba")]:
            graph.write(b"F\tX.java\t5\t5\t2\t3\n")
            for number, name in enumerate(keys + "d", 1):
                hit = name == keys[0] or name in "bd"
                prefix = f"R\t{number}\tX.java:1-1 {name}\t3\t2\t1\t0\t0\t1\t0"
                graph.write(
                    (
                        prefix + "\t-1\t0" + f"\t{int(hit)}\t2" + "\t-1\t0" * 6 + "\n"
                    ).encode()
                )
            graph.totals.update(methods=5, sourceInvocations=2)
            graph.verify({"X.java": b""})
        changes = compare(joined, split, {"X.java:1-1 a", "X.java:1-1 d"})
        self.assertEqual(changes["all_unique"], 3)
        self.assertEqual(changes["all_receiver_gained"], 1)
        self.assertEqual(changes["all_receiver_lost"], 1)
        self.assertEqual(changes["all_receiver_kept"], 1)
        self.assertEqual(changes["edit_unique"], 1)
        self.assertEqual(changes["edit_receiver_lost"], 1)
        split.methods["X.java:1-1 d"].pop()
        with self.assertRaises(AssertionError):
            compare(joined, split, set())

    def test_file_redistribution_fails(self):
        joined, split = Projection(), Projection()
        joined.files = {"A": (0, 1), "B": (0, 0)}
        split.files = {"A": (0, 0), "B": (0, 1)}
        with self.assertRaises(AssertionError):
            compare(joined, split, set())
