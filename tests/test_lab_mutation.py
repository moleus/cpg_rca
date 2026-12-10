"""Fast tests of the e21 mutation lab: mutation engine, runner, scorer."""

import ast
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from research.lab.mutation.localize import first_divergence, mask  # noqa: E402
from research.lab.mutation.mutate import Program, generate, is_log_call  # noqa: E402
from research.lab.mutation.score import mutant_metrics, tie_rank, top_k  # noqa: E402

SOURCE = '''import logging
log = logging.getLogger("t")
LIMIT_ATTEMPTS = 3


class Worker:
    def run(self, n, plan):
        log.info("run started")
        total = 0
        for i in range(n):
            if i % 2 == 0 and plan:
                total = total + i
            else:
                log.warning("odd step {}".format(i))
        try:
            self.check(total)
        except ValueError:
            log.error("check failed")
            return -1
        log.info("run finished")
        return total

    def check(self, total):
        if total > 10:
            raise ValueError(total)


def helper():
    return 1
'''


def program():
    return Program(SOURCE, ["Worker"])


def log_lines(source):
    tree = ast.parse(source)
    return sorted(ast.get_source_segment(source, node) for node in ast.walk(tree) if is_log_call(node))


def test_mutants_change_one_statement_and_keep_line_numbers():
    p = program()
    mutants = generate(p, "t")
    assert mutants, "no mutants"
    original = SOURCE.splitlines()
    for m in mutants:
        lines = m.source.splitlines()
        assert len(lines) == len(original), m.label()
        compile(m.source, "<m>", "exec")
        changed = [i + 1 for i, (a, b) in enumerate(zip(original, lines)) if a != b]
        assert changed and changed[0] >= m.node_line, m.label()
        assert m.line in p.universe and m.function in p.function_names
        assert all(p.stmt_line.get(line, m.line) == m.line or line > m.line for line in changed), m.label()


def test_main_cohort_never_touches_a_log_statement():
    original_logs = log_lines(SOURCE)
    for m in generate(program(), "t"):
        if m.cohort == "main":
            assert log_lines(m.source) == original_logs, m.label()
    removed = [m for m in generate(program(), "t") if m.operator == "LOG_REMOVE"]
    assert removed and all(m.cohort == "log" for m in removed)


def test_targets_operators_and_determinism():
    first = generate(program(), "t")
    second = generate(program(), "t")
    assert [m.label() for m in first] == [m.label() for m in second]
    functions = {m.function for m in first}
    assert functions <= {"Worker.run", "Worker.check", "<module>"}
    operators = {m.operator for m in first}
    for expected in ("NEG_COND", "CMP_OP", "CONST_OFF1", "RETRY_LIMIT", "ARITH", "BOOL_OP",
                     "REMOVE_RAISE", "SWALLOW_EXC", "REMOVE_CALL", "EARLY_RETURN", "VAR_REPLACE"):
        assert expected in operators, expected
    limit = [m for m in first if m.function == "<module>"]
    assert limit and all(m.operator == "RETRY_LIMIT" and m.import_time for m in limit)
    raise_line = SOURCE.splitlines().index("            raise ValueError(total)") + 1
    assert any(m.operator == "REMOVE_RAISE" and m.line == raise_line for m in first)


def test_max_per_operator_is_deterministic():
    capped = generate(program(), "t", max_per_operator=2)
    counts = {}
    for m in capped:
        counts[m.operator] = counts.get(m.operator, 0) + 1
    assert max(counts.values()) <= 2
    assert [m.label() for m in capped] == [m.label() for m in generate(program(), "t", max_per_operator=2)]


def test_runner_stops_a_hanging_request(tmp_path):
    source = tmp_path / "loop.py"
    source.write_text(
        "import logging\nlogger = logging.getLogger('retry_service')\n"
        "class RetryService:\n"
        "    def execute(self, failures, max_attempts=3):\n"
        "        logger.info('operation started')\n"
        "        while failures >= 0:\n"
        "            pass\n"
        "        return {'outcome': 'success'}\n"
    )
    out = tmp_path / "out.json"
    subprocess.run([sys.executable, "-I", str(ROOT / "research/lab/mutation/runner.py"), "--source", str(source),
                    "--filename", str(source), "--workload", "retry", "--out", str(out)], check=True, timeout=60)
    payload = json.loads(out.read_text())
    assert payload["status"] == "ok"
    assert len(payload["aborted"]) == 20  # every request hits the step budget
    assert payload["coverage"]["f0-m1"] == [5, 6, 7]
    messages = [r["message"] for r in payload["records"] if r["rid"] == "f0-m1"]
    assert messages == ["operation started", "request aborted aborted: step budget"]


def test_tie_aware_rank_and_top_k():
    items = [1, 2, 3, 4, 5]
    scores = {1: 3.0, 2: 2.0, 3: 2.0, 4: 2.0}  # 5 unscored
    rank, greater, equal = tie_rank(scores, items, 3)
    assert (rank, greater, equal) == (3.0, 1, 3)
    assert top_k(greater, equal, 1) == 0.0
    assert top_k(greater, equal, 2) == pytest.approx(1 / 3)
    assert top_k(greater, equal, 4) == 1.0
    assert tie_rank(scores, items, 5)[0] == 5.0
    assert tie_rank({}, items, 2)[0] == 3.0  # all tied: the middle


def test_mutant_metrics_function_and_line_level():
    universe = [10, 11, 12, 20, 21]
    function_of = {10: "A.f", 11: "A.f", 12: "A.f", 20: "B.g", 21: "B.g"}
    ranking = {"lines": {"21": 5.0, "11": 4.0, "12": 4.0}, "detected": True}
    label = {"function": "A.f", "line": 12}
    m = mutant_metrics(label, ranking, universe, function_of)
    assert m["fn_top1"] == 0.0 and m["fn_top3"] == 1.0 and m["fn_rank"] == 2.0
    assert m["wasted"] == pytest.approx(1.5)  # one line above, one tie
    assert m["exam"] == pytest.approx(2.5 / 5)
    m0 = mutant_metrics(label, {"lines": {}, "detected": False}, universe, function_of)
    assert m0["detected"] == 0.0 and m0["fn_rank"] == 1.5 and m0["exam"] == pytest.approx(3 / 5)
    assert not math.isnan(m0["line_top5"])


def test_divergence_and_masking():
    assert mask("cart total 1200, id 0x1f") == "cart total <*>, id <*>x<*>f"
    assert first_divergence(["a", "b"], ["a", "b"]) is None
    assert first_divergence(["a", "b", "c"], ["a", "x"]) == 1
    assert first_divergence(["a", "b"], ["a"]) == 1
    assert first_divergence([], ["a"]) == 0


def test_transplant_keeps_the_mutation_and_the_other_probes():
    from research.lab.mutation.placement import apply_insertions, insertions, probe_candidates, transplant
    p = program()
    probes = probe_candidates(p)
    assert probes and all(pr.line in p.universe for pr in probes)
    inserts = insertions(SOURCE, probes)
    probed = apply_insertions(SOURCE, inserts)
    assert len(probed.splitlines()) == len(SOURCE.splitlines())
    assert Program(probed, ["Worker"]).universe == p.universe
    for m in generate(p, "t"):
        moved = transplant(SOURCE, m.source, inserts)
        assert moved is not None, m.label()
        stripped = moved
        for _, text in inserts:
            stripped = stripped.replace(text, "")
        assert stripped == m.source, m.label()


def test_greedy_splits_the_largest_blind_block():
    from research.lab.mutation.placement import Probe, greedy

    class Model:  # a straight line: log at unit 1, statements 2..9
        succ = {("m", str(i)): {("m", str(i + 1))} for i in range(1, 9)}
        succ[("m", "9")] = set()
        unit_of_call = {"log": ("m", "1"), **{f"c{i}": ("m", str(i)) for i in range(2, 10)}}
        unit_line = {("m", str(i)): 10 + i for i in range(1, 10)}

    probes = [Probe(f"p{i}", 10 + i, 0, "f", False) for i in range(2, 10)]
    calls = {f"p{i}": f"c{i}" for i in range(2, 10)}
    picked = greedy(Model(), probes, calls, lambda line: 1, 2, {"log"})
    assert [p.line for p in picked] == [15, 17]  # middle of 12..19, then of the larger rest 16..19
