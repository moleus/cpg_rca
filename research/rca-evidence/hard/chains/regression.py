"""A synthetic chain, a negative control and a guard against unrelated code drift."""

import ast
import inspect
from textwrap import dedent

from ranges import RangeLocal, remap

from index_java import PARSER, analyze  # isort: skip
from slice_java import Local, at, METHODS  # isort: skip


def compare_ast():
    for method, expected in (("trace", 2), ("evidence", 3)):
        before = dedent(inspect.getsource(getattr(Local, method)))
        after = dedent(inspect.getsource(getattr(RangeLocal, method)))
        assert after.count("span(") == expected
        for sym in ("c", "n"):
            after = after.replace("span(" + sym + ")", sym + ".start_byte")
        assert ast.dump(ast.parse(before)) == ast.dump(ast.parse(after))


def run(expr, expected):
    data = (
        b"""class Example {
        Example make() { return this; }
        Example step() { return this; }
        String label() { return ""; }
        void check() { log.warn("item {}", """
        + expr
        + b"""); }
    }"""
    )
    defs, calls, sites, err = analyze(data)
    assert not err and len(sites) == 1
    mid, _, byte, *_ = sites[0]
    doc = PARSER.parse(data).root_node
    method = at(doc, defs[mid][5], METHODS)
    rows = [r for r in calls if r[0] == mid]
    original = Local(method)
    new = RangeLocal(method)
    statement = next(c for c in new.calls if c.start_byte == byte)
    lookup = {r[2]: r for r in rows}
    full, _, missing = remap(new, 0, rows)
    assert not missing and len(full) == len(rows)
    old = original.evidence(statement)["value"]["calls"]
    revised = new.evidence(statement)["value"]["calls"]
    assert len(old) == 1 and len(revised) == len(expected)
    assert sorted(full[k][4] for k in revised) == sorted(expected)
    assert lookup[next(iter(old))][4] in expected


if __name__ == "__main__":
    compare_ast()
    run(b"make().step().label()", ["make", "step", "label"])
    run(b"label()", ["label"])
    print("ok: only five key expressions differ; chain 1 to 3, control 1 to 1")
