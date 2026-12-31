"""Independent loader checks, including a barrier on the first parse in this process."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from itertools import product
import json
import logging
from pathlib import Path
import sys
import tempfile
from threading import Barrier, Lock
import time
from unittest.mock import patch
import warnings

import pydot
import pyparsing as pp
from smoke import GOOD, BAD
from release import sha

sys.path.insert(0, str(Path("ba").resolve()))
import builder
from src.offline import dot


class ParseProbe:
    """Observe actual parse_string calls, without replacing any parser function."""

    def __init__(self):
        self.mutex = Lock()
        self.active = self.peak = 0
        self.counts = Counter()

    def __call__(self, frame, event, arg):
        if frame.f_code is not pp.ParserElement.parse_string.__code__:
            return
        if event == "call":
            from pydot.dot_parser import GraphParser
            backend = "stock" if frame.f_locals["self"] is GraphParser.parser else "guard"
            with self.mutex:
                self.counts[backend] += 1
                self.active += 1
                self.peak = max(self.peak, self.active)
            time.sleep(0.002)  # Give another reader a chance to enter.
        elif event == "return":
            with self.mutex:
                self.active -= 1


def snapshot(g):
    return repr((type(g), g.graph, list(g.nodes(data=True)), list(g.edges(keys=True, data=True)),
                 list(g.in_edges(keys=True, data=True)), g._succ, g._pred))


def concurrent(root, pinned):
    probe = ParseProbe()
    barrier = Barrier(6, timeout=30)
    paths = []
    for i in range(6):
        path = root / f"thread-{i}.dot"
        path.write_text(f'digraph {{ x -> y{i} [label="// #{i}"]; /* next */ x -> y{i}; }}')
        paths.append(path)

    def reader(worker):
        sys.setprofile(probe)
        try:
            seen = []
            for n in range(8):
                idx = (worker + n) % len(paths)
                barrier.wait()
                graph = builder.load_cpg(paths[idx], fast_dot=bool(idx % 2))
                assert list(graph) == ["x", f"y{idx}"] and graph.number_of_edges() == 2
                seen.append((idx, snapshot(graph)))
            return seen
        finally:
            sys.setprofile(None)

    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(reader, range(6)))
    expected = [snapshot(builder.load_cpg(path)) for path in paths]
    assert all(value == expected[idx] for block in results for idx, value in block)
    assert probe.peak == 1 and probe.active == 0
    assert probe.counts == ({"stock": 24, "guard": 24} if pinned else {"stock": 48})
    assert dot._prepare.cache_info().misses == int(pinned)
    return dict(threads=6, rounds=8, peak_simultaneous=probe.peak, calls=probe.counts,
                graph_sha256=sha(repr(expected).encode()))


def cases():
    yield GOOD
    yield BAD
    yield ""
    yield "strict digraph {}"
    yield 'graph example { subgraph rankA { x -- y } a -- b }'
    yield 'digraph { a -> b; } digraph { d -> e; }'
    yield 'digraph { a [shape=box]; a [shape=ellipse]; a -> a; a -> a; }'
    yield 'digraph { x:n -> y:port:s [label=<<B>sale #7</B>>]; }'
    yield 'digraph { a [label="Май" + " — 月"]; a -> b; }'
    yield 'digraph { x [label="a\\"b \\\\ // /* #"]; }'
    for n in (1, 16, 32, 64):
        yield "digraph {\n" + "".join(f"a -> n{i};\n" for i in range(n)) + "}"
    for gap, comment, ending in product(
            ["", "  ", "\t", "\r\n"],
            ["/*...*/", "// ok\n", "# ok\n", "/*a*/ #b\n //c\n", "/*a\nb*/\t/*c*/"],
            ["b;", ";"]):
        yield f'digraph {{ a [label="# // /* */"]; a{gap}{comment} -> {ending} }}'
    sample = 'digraph { a /*ok*/ -> b [label="茶"]; }'
    for stop in range(1, len(sample)):
        yield sample[:stop]


def read(path, fast):
    out, err = StringIO(), StringIO()
    with redirect_stdout(out), redirect_stderr(err), warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            value = "ok", snapshot(builder.load_cpg(path, fast_dot=fast))
        except ValueError as exc:
            value = "error", str(exc).replace(str(path), "fixture.dot")
    return value, out.getvalue(), err.getvalue(), [str(w.message) for w in caught]


def serialize(path, fast):
    # Also inspect additional graphs and nested subgraphs before builder's projection.
    with redirect_stdout(StringIO()):
        parsed = dot.parse_graphs(path.read_text(encoding="utf-8"), fast_dot=fast)
    return [g.to_string() for g in parsed] if parsed else None


def compare(path):
    results = []
    raw = []
    counts = Counter()
    for i, text in enumerate(cases()):
        path.write_text(text, encoding="utf-8")
        baseline = read(path, False)
        for _ in range(2):
            assert read(path, True) == baseline, i
        reference = serialize(path, False)
        assert serialize(path, True) == reference, i
        raw.append(reference)
        counts[baseline[0][0]] += 1
        results.append(baseline)
    return dict(outcomes=counts, repetitions=2, sha256=sha(repr(results).encode()),
                all_pydot_graphs_sha256=sha(repr(raw).encode()))


def single_pass(path, pinned):
    probe = ParseProbe()
    for text, outcome in ((GOOD, "ok"), (BAD, "error")):
        path.write_text(text, encoding="utf-8")
        sys.setprofile(probe)
        try:
            assert read(path, True)[0][0] == outcome
        finally:
            sys.setprofile(None)
    assert probe.counts == ({"guard": 2} if pinned else {"stock": 2})
    return probe.counts


def faults():
    # Test doubles for exceptional branches only. No overrides in CLI or thread runs.
    stream = StringIO()
    handler = logging.StreamHandler(stream)
    dot._LOG.addHandler(handler)
    dot._LOG.setLevel(logging.INFO)
    probe = ParseProbe()
    with patch.object(dot, "_prepare", side_effect=TypeError("setup")):
        sys.setprofile(probe)
        try:
            assert dot.parse_graphs(GOOD, fast_dot=True)
        finally:
            sys.setprofile(None)
    assert probe.counts == {"stock": 1}
    with patch.object(pp.ParserElement, "DEFAULT_WHITE_CHARS", " \t\r\n\f"):
        assert dot.parse_graphs(GOOD, fast_dot=True)
    with patch.object(dot, "_guarded_parse", side_effect=RuntimeError("test")):
        try:
            dot.parse_graphs(GOOD, fast_dot=True)
        except RuntimeError as exc:
            assert str(exc) == "test"
        else:
            raise AssertionError("a runtime failure was silently retried")
    events = stream.getvalue().splitlines()
    assert events == [
        "dot_parse backend=pydot reason=setup_TypeError status=ok",
        "dot_parse backend=pydot reason=whitespace status=ok",
        "dot_parse backend=guard reason=pinned status=error exception=RuntimeError",
    ]
    return events


def main():
    assert not sys.flags.optimize
    pair = f"{pydot.__version__}/{pp.__version__}"
    assert pair == sys.argv[1]
    pinned = pair == "4.0.1/3.3.2"
    assert not builder.parse_args([]).fast_dot and builder.parse_args(["--fast-dot"]).fast_dot
    dot._LOG.addHandler(logging.NullHandler())
    dot._LOG.propagate = False
    with tempfile.TemporaryDirectory(dir=".") as name:
        root = Path(name)
        path = root / "case.dot"
        report = dict(versions=pair, concurrent=concurrent(root, pinned),
                      good_and_late_error=single_pass(path, pinned))
        if pinned:
            report.update(differential=compare(path), injected_events=faults())
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
