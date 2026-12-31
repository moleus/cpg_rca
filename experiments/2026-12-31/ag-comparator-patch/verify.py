"""Apply the patch to an isolated copy of the exact comparator and exercise both CLIs."""

import hashlib
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
import zipfile

HERE = Path(__file__).resolve().parent
REV = "a420a295b51645721ddcfb84da61d83941045bf5"
TARGET = "research/flow/joern/compare.py"
ORIGINAL = "53f5f4df8b770722e119b57cdaaf1e4c80c83a6406bf55e180dea3ac3f07e4ba"
SOURCE = b"""abstract class A {
    void call() { left(); unknown(); }
    void left() {}
    void right() {}
    abstract void unknown();
}
"""
BLOB = hashlib.sha256(SOURCE).hexdigest()
KEYS = [("A.java", 2, "call"), ("A.java", 3, "left"), ("A.java", 4, "right")]
TOY = dict(stack=[], trigger=["A", "call"], truth=[0], ran=[0, 1, 2], methods=KEYS,
           edges=[[0, 1], [0, 2]], files=[["A.java", BLOB]])
ROWS = "".join(f"M\tToy\t{i}\t{name}\t/src/Toy/{file}\t{line}\t{line}\tfalse\tA.{name}\n"
               for i, (file, line, name) in enumerate(KEYS)) + "C\tToy\t0\t1\t2\nC\tToy\t0\t2\t2\n"


def setUpModule():
    global root, compare
    temp = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(temp.cleanup)
    root = Path(temp.name)
    files = [TARGET, "research/scale/javafacts.py", "research/scale/snapshot.py"]
    files += [f"research/flow/{name}.py" for name in ("bench", "flowfacts", "flowgraph", "prune")]
    for rel in files:
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(subprocess.check_output(["git", "show", f"{REV}:{rel}"]))
    source = (root / TARGET).read_bytes()
    if hashlib.sha256(source).hexdigest() != ORIGINAL:
        raise RuntimeError("comparator hash mismatch")
    (root / TARGET).with_name("original.py").write_bytes(source)
    for flags in (["--check"], []):
        subprocess.run(["git", "apply", *flags, HERE / "compare.patch"], cwd=root, check=True)
    sys.path.insert(0, str((root / TARGET).parent))
    import compare


def cli(cases, graph=ROWS, *, legacy=False, cohort=None, seed=0):
    with zipfile.ZipFile(root / "in.zip", "w") as data:
        data.writestr("blobs/" + BLOB, SOURCE)
        for name, record in cases.items():
            data.writestr(f"bugs/{name}.json", json.dumps(record))
    (root / "in.tsv").write_text(graph, encoding="utf-8")
    script = (root / TARGET).with_name("original.py" if legacy else "compare.py")
    args = [sys.executable, script, "calls", "in.tsv", "in.zip"]
    if cohort is not None:
        (root / "cohort").write_text(cohort, encoding="utf-8")
        args += ["--cases-file", "cohort"]
    env = dict(os.environ, BENCH_STATE=str(root / "cache"), PYTHONHASHSEED=str(seed))
    stdout = subprocess.check_output(args, cwd=root, env=env, text=True)
    output = root / ("calls.json" if legacy else "calls.v2.json")
    return stdout, json.loads(output.read_text(encoding="utf-8"))


def producer(keys=KEYS, targets=(1, 2)):
    return dict(enumerate(keys)), lambda u: targets if u == 0 else ()


class Regression(unittest.TestCase):
    def test_false_tie_real_loader_and_graph(self):
        _, old = cli({"Toy": TOY}, legacy=True)
        row = old[0][1]
        self.assertEqual(row["written in the caller"], 1)
        self.assertEqual(row.get("made by a library or the language", 0), 0)
        for name in ("this graph", "joern"):
            self.assertEqual(row[str(("written in the caller", name))], 1)
        legacy_bytes = (root / "calls.json").read_bytes()
        stdout, new = cli({"Toy": TOY})
        self.assertEqual((root / "calls.json").read_bytes(), legacy_bytes)
        self.assertEqual(new["schema"], "joern.calls.v2")
        self.assertEqual(new["totals"], dict(
            observed_cases=1, empty_cases=0, missing_cases=0, observed=2, duplicates=0, common=2,
            own_hits=1, own_misses=1, own_unknown=0, own_extra=1, own_unresolved_predictions=0,
            own_common_hits=1, joern_hits=2, joern_misses=0, joern_unknown=0, joern_extra=0,
            joern_unresolved_predictions=0, joern_common_hits=2))
        first = (root / "calls.v2.json").read_bytes()
        self.assertEqual(cli({"Toy": TOY}, "".join(reversed(ROWS.splitlines(True))), seed=73), (stdout, new))
        self.assertEqual((root / "calls.v2.json").read_bytes(), first)

    def test_empty_missing_and_preset_cohort(self):
        cases = {"Empty": {"edges": []}, "Missing": {}, "Out": TOY}
        stdout, data = cli(cases, "", cohort="Empty Missing Absent Empty")
        self.assertEqual(data["cases"], {k: {"status": "empty" if k == "Empty" else "missing"}
                                         for k in ("Empty", "Missing", "Absent")})
        self.assertEqual(data["totals"]["observed"], 0)
        self.assertEqual(data["totals"]["missing_cases"], 2)
        self.assertEqual(stdout.count("n/a"), 4)

    def test_producer_does_not_select_cases(self):
        _, data = cli({"Toy": TOY, "NoRows": TOY})
        t = data["totals"]
        self.assertEqual((t["observed"], t["common"], t["joern_hits"], t["joern_unknown"]), (4, 2, 2, 2))
        self.assertEqual((t["own_hits"], t["own_common_hits"]), (2, 1))

    def test_raw_edge_survives_missing_snapshot_method(self):
        keys = KEYS[:2] + [("Other.java", 4, "right")]
        _, data = cli({"Toy": dict(TOY, methods=keys)}, ROWS.replace("A.java\t4", "Other.java\t4"))
        t = data["totals"]
        self.assertEqual((t["observed"], t["own_unknown"], t["joern_hits"]), (2, 1, 2))
        self.assertEqual((t["common"], t["joern_common_hits"]), (1, 1))

    def test_external_and_dangling_targets_never_bridge(self):
        rows = ROWS.replace("false\tA.right", "true\tA.right").replace("C\tToy\t0\t1\t2\n", "")
        rows += "C\tToy\t2\t1\t2\nC\tToy\t0\t9\t2\nC\tToy\t9\t1\t2\n"
        _, data = cli({"Toy": TOY}, rows)
        t = data["totals"]
        self.assertEqual((t["observed"], t["joern_hits"], t["joern_unknown"], t["joern_misses"]), (2, 0, 1, 1))
        self.assertEqual((t["joern_extra"], t["joern_unresolved_predictions"]), (0, 2))

    def test_distinct_dynamic_targets_duplicate_rows_and_extra(self):
        keys = [KEYS[0], ("A.java", 3, "run"), ("B.java", 3, "run"), ("A.java", 4, "run")]
        fixture = dict(TOY, methods=keys, edges=[[0, 2], [0, 1], [0, 1]])
        t = compare.score(fixture, {"a": producer(keys, [1, 1, 2, 3])})
        self.assertEqual((t["observed"], t["duplicates"], t["a_hits"], t["a_extra"]), (2, 1, 2, 1))

    def test_ambiguous_either_side_and_self_edge(self):
        repeated = [KEYS[0], KEYS[1], KEYS[1]]
        t = compare.score(dict(TOY, methods=repeated, edges=[[0, 0], [0, 1], [0, 2]]),
                          {"a": producer(KEYS, [0, 1])})
        self.assertEqual((t["observed"], t["a_hits"], t["a_unknown"], t["a_unresolved_predictions"]), (3, 1, 2, 1))
        t = compare.score(TOY, {"b": producer(KEYS + [KEYS[2]])})
        self.assertEqual((t["observed"], t["b_hits"], t["b_unknown"]), (2, 1, 1))

    def test_invalid_oracle_index_and_conflicting_method_id(self):
        for bad in (-1, 3, True, "1"):
            with self.assertRaises(ValueError):
                compare.score(dict(TOY, edges=[[0, bad]]), {"a": producer()})
        bad_graph = root / "bad.tsv"
        bad_graph.write_text(ROWS + ROWS.splitlines(True)[0].replace("call", "other"))
        with self.assertRaises(ValueError):
            compare.read_joern(bad_graph)

    def test_pinned_can_call_cache_including_groups_and_inner_methods(self):
        from flowgraph import FlowGraph
        graph = FlowGraph.__new__(FlowGraph)
        graph.s = SimpleNamespace(targets_of={0: [[1]], 2: [[3]]})
        graph.reach_memo, graph.implicit, graph.hidden = {}, {0: [2]}, {0: [0]}
        graph.groups, graph.member_of = [(4,), (5,)], {4: [0], 5: [1]}
        graph.lib, graph.enters, graph.inner = {(2, 0): [1]}, {(0, 0): 10}, {10: [6]}
        actual = compare.own_targets(graph, 0)
        self.assertEqual(actual, {i for i in range(8) if graph.can_call(0, i)})
        self.assertEqual(actual, set(range(1, 7)))

    def test_both_producers_missing_a_target(self):
        t = compare.score(TOY, {"a": producer(KEYS[:2]), "b": producer(KEYS[:2])})
        self.assertEqual((t["observed"], t["common"], t["a_hits"], t["b_hits"]), (2, 1, 1, 1))
        self.assertEqual((t["a_unknown"], t["b_unknown"]), (1, 1))

    def test_textless_cycle_four_hop_bound(self):
        methods = {i: ("A.java", -1, "dummy") for i in range(1, 5)}
        methods.update({0: KEYS[0], 5: KEYS[1], 6: KEYS[2]})
        edges = {0: [1], 1: [2], 2: [1, 3], 3: [5, 4], 4: [6]}
        self.assertEqual(compare.joern_targets(methods, edges, 0), {5})

    def test_independent_denominator_for_all_two_edge_hit_patterns(self):
        for a, b in itertools.product(((), (1,), (2,), (1, 2)), repeat=2):
            t = compare.score(TOY, {"a": producer(targets=a), "b": producer(targets=b)})
            self.assertEqual((t["observed"], t["a_hits"], t["b_hits"]), (2, len(a), len(b)))
            for p in ("a", "b"):
                self.assertEqual(sum(t[p + key] for key in ("_hits", "_misses", "_unknown")), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
