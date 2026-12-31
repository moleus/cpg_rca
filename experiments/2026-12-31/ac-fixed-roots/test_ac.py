import copy
import unittest

from language import Machine, catalog, compare, literal


def fsm(edges, ends, starts=("a",)):
    states = set(ends) | set(starts) | {s for u, _, v, _ in edges for s in (u, v)}
    return dict(states=[dict(id=s) for s in states], start_states=starts, terminal_states=ends,
                transitions=[dict(source_segment_id=u, target_segment_id=v, template=t,
                                  log_call_node_id=i, method_node_id="root") for u, t, v, i in edges])


class LanguageTests(unittest.TestCase):
    def setUp(self):
        self.ab = fsm([("a", "A", "b", "1"), ("b", "B", "c", "2")], ["c"])

    def test_same_alphabet_and_counts_wrong_order(self):
        ba = fsm([("a", "B", "b", "2"), ("b", "A", "c", "1")], ["c"])
        diff = compare(Machine(self.ab, literal), Machine(ba, literal))
        self.assertFalse(diff["equal"])
        self.assertEqual(diff["witness"], ["A"])

    def test_missing_second_occurrence(self):
        twice = fsm([("a", "A", "x", "1"), ("x", "A", "b", "1"), ("b", "B", "c", "2")], ["c"])
        self.assertFalse(compare(Machine(twice), Machine(self.ab))["equal"])

    def test_same_text_different_site(self):
        other = copy.deepcopy(self.ab)
        other["transitions"][1]["log_call_node_id"] = "3"
        d = catalog({"r": self.ab}, {"r": other})
        self.assertTrue(d["text"]["r"]["equal"])
        self.assertFalse(d["physical"]["r"]["equal"])

    def test_changed_terminal(self):
        other = dict(self.ab, terminal_states=["b", "c"])
        d = compare(Machine(self.ab, literal), Machine(other, literal))
        self.assertEqual(d["witness"], ["A"])
        self.assertTrue(d["right_accepts"])

    def test_nondeterministic_split_and_renumber(self):
        split = fsm([("x", "A", "y", "1"), ("x", "A", "z", "1"),
                     ("y", "B", "w", "2"), ("z", "B", "w", "2")], ["w"], ["x"])
        self.assertTrue(catalog({"r": self.ab}, {"r": split})["equal"])

    def test_lost_loop_after_long_prefix(self):
        edges = [(str(i), "A", str(i+1), str(i)) for i in range(40)]
        no_loop = fsm(edges, ["40"], ["0"])
        loop = fsm(edges + [("40", "A", "40", "repeat")], ["40"], ["0"])
        diff = compare(Machine(loop, literal), Machine(no_loop, literal))
        self.assertEqual(len(diff["witness"]), 41)
        self.assertTrue(compare(Machine(loop), Machine(loop))["equal"])

    def test_distinct_roots_are_not_pooled(self):
        self.assertFalse(catalog({"r": self.ab}, {"s": self.ab})["equal"])

    def test_incorrect_branch_join(self):
        # Both have A, B, C and D. Merging branch points admits AD and BC.
        one = fsm([("a", "A", "b", "1"), ("a", "B", "c", "2"),
                   ("b", "C", "d", "3"), ("c", "D", "d", "4")], ["d"])
        two = fsm([("a", "A", "b", "1"), ("a", "B", "b", "2"),
                   ("b", "C", "d", "3"), ("b", "D", "d", "4")], ["d"])
        self.assertFalse(compare(Machine(one), Machine(two))["equal"])

    def test_empty_catalog_and_empty_word(self):
        self.assertTrue(catalog({}, {})["equal"])
        self.assertFalse(compare(Machine(fsm([], ["a"])), Machine(fsm([], [])))["equal"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
