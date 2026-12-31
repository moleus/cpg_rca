"""Compare complete local outcomes. Publish only counts and names of exceptions to parity."""
import contextlib
import inspect
import io
import json
from pathlib import Path
import re
import sys
import warnings
from unittest.mock import patch

from fixtures import cases
from measure import snapshot, versions


def observe(builder, path, fast):
    # Spy on the public fallback and capture every top-level pydot graph before
    # builder discards additional graphs and nested nodes.
    pydot = builder.pydot
    out, err = io.StringIO(), io.StringIO()
    original = builder._dot_graphs if fast else pydot.graph_from_dot_data
    meta = {"fallback": 0}
    captured = []
    result = {}

    def record(text):
        graphs = original(text)
        if graphs is not None:
            captured.extend(graphs)
        return graphs

    def counted(text):
        meta["fallback"] += 1
        return stock(text)

    stock = pydot.graph_from_dot_data
    with contextlib.ExitStack() as stack:
        stack.enter_context(contextlib.redirect_stdout(out))
        stack.enter_context(contextlib.redirect_stderr(err))
        caught = stack.enter_context(warnings.catch_warnings(record=True))
        warnings.simplefilter("always")
        if fast:
            stack.enter_context(patch.object(pydot, "graph_from_dot_data", counted))
            stack.enter_context(patch.object(builder, "_dot_graphs", record))
        else:
            stack.enter_context(patch.object(pydot, "graph_from_dot_data", record))
        try:
            g = builder.load_cpg(path)
        except Exception as exc:
            result["error"] = (type(exc).__module__, type(exc).__name__, repr(exc.args))
        else:
            result.update(snapshot(g))
            result.update(n=len(g), e=g.number_of_edges())
    if captured:
        result["dot"] = tuple(g.to_string() for g in captured)
    result.update(stdout=out.getvalue(), stderr=err.getvalue(),
                  warnings=[(w.category.__name__, str(w.message)) for w in caught])
    return result, meta["fallback"]


def run(mode, alt=None):
    if alt:
        # Use the already-installed distribution, no version spoofing.
        sys.path.insert(0, alt)
    sys.path.insert(0, str(Path(mode).resolve()))
    import builder
    expected = ["4.0.1", "3.1.2" if alt else "3.3.2", "3.6.1"]
    assert versions() == expected
    from pydot.dot_parser import GraphParser
    parser = GraphParser.parser
    before = [t for t in parser.visit_all() if '_skipIgnorables' in vars(t)]
    assert not before
    fast = mode == "guard"
    checks = {}
    seen = 0
    for name in cases():
        path = Path("samples", name, "export.dot")
        val, fallback = observe(builder, path, fast)
        replay, fallback2 = observe(builder, path, fast)
        assert fallback == fallback2
        if fast and alt:
            assert fallback == 1
        checks[name] = (val, replay, fallback)
        seen += fallback
    assert (not fast or not alt or builder._dot_grammar.cache_info().misses == 0)
    assert parser is GraphParser.parser
    assert not any('_skipIgnorables' in vars(t) for t in parser.visit_all())
    # Explicitly exercise the version predicate's other axis. This is a mock,
    # separate from the installed alternate pyparsing integration run.
    if fast and not alt:
        with patch.object(builder.pydot, "__version__", "unmatched"), \
                patch.object(builder, "_dot_grammar", side_effect=AssertionError):
            for name in ["table", "missing_last"]:
                val, calls = observe(builder, Path("samples", name, "export.dot"), True)
                assert val == checks[name][0] and calls == 1
    print(mode, expected, "cases", len(checks), "stock calls on first passes (guard)", seen)
    suffix = "alt" if alt else "pinned"
    Path(f"{mode}-{suffix}.local").write_text(json.dumps(checks))


def differing(a, b):
    return sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))


def sharing():
    """Observe closure state in a fresh process, without any concurrency."""
    sys.path.insert(0, str(Path("guard").resolve()))
    import builder
    from pydot.dot_parser import GraphParser
    assert versions() == ["4.0.1", "3.3.2", "3.6.1"]
    stock, clone = GraphParser.parser, builder._dot_grammar()
    assert stock is not clone

    def actions(grammar):
        return {action for t in grammar.visit_all() for action in t.parseAction}

    def state(action):
        free = inspect.getclosurevars(action).nonlocals
        return (free.get("found_arity"), free.get("limit"))

    shared = actions(stock) & actions(clone)
    observed = {fn: state(fn) for fn in shared if fn.__name__.startswith("push_")}
    builder.load_cpg(Path("samples", "quoted", "export.dot"))
    changed = {fn.__name__: [old, state(fn)] for fn, old in observed.items() if old != state(fn)}
    assert builder._dot_grammar.cache_info().misses == 1
    return {"shared_actions": len(shared), "shared_push_changed": changed}


def no_addresses(result):
    # Diagnostic only. Raw equality is always checked first and retained.
    return re.sub(r"(?<=object at )0x[0-9a-fA-F]+", "<addr>", json.dumps(result))


def summarize(suffix):
    # Only read freshly generated private work files.
    base, guard = [json.loads(Path(f"{v}-{suffix}.local").read_text())
                   for v in ("base", "guard")]
    assert base.keys() == guard.keys() == cases().keys()
    report = dict(cases=len(base), errors={}, differing={}, unstable_base={},
                  unstable_guard={}, stock_calls=0, stock_on_success=[], failed_no_stock=[],
                  address_only=[], diagnostic_matches=0, pydot_matches=0, builder_matches=0)
    for name, (a, a2, _) in base.items():
        b, b2, calls = guard[name]
        report["stock_calls"] += calls
        for key, x, y in (("differing", a, b), ("unstable_base", a, a2), ("unstable_guard", b, b2)):
            if delta := differing(x, y):
                report[key][name] = delta
        if a != b and len({no_addresses(x) for x in (a, a2, b, b2)}) == 1:
            report["address_only"].append(name)
        if "error" in a:
            report["errors"].setdefault(a["error"][1], []).append(name)
            if not calls:
                report["failed_no_stock"].append(name)
        elif calls:
            report["stock_on_success"].append(name)
        if a.get("dot") is not None and a["dot"] == b.get("dot"):
            report["pydot_matches"] += 1
        if "nodes" in a and not set(differing(a, b)) & {"graph", "nodes", "edges", "incoming", "succ", "pred"}:
            report["builder_matches"] += 1
        if not set(differing(a, b)) & {"error", "stdout", "stderr", "warnings"}:
            report["diagnostic_matches"] += 1

    report["shapes"] = {name: [a["n"], a["e"], len(a["dot"])]
                        for name in ("order", "nested4", "suffix", "multi", "picnic")
                        if "nodes" in (a := base[name][0])}
    assert base["late"][0]["error"][1] == "ValueError" and guard["late"][2] == 1
    assert base["order"][0]["e"] == 5 and base["order"][0]["n"] == 2
    assert "leaf" in base["nested4"][0]["dot"][0]
    return report


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    if sys.argv[1] == "summary":
        print(json.dumps({tag: summarize(tag) for tag in ("pinned", "alt")}, indent=2))
    elif sys.argv[1] == "sharing":
        print(json.dumps(sharing(), indent=2))
    else:
        run(*sys.argv[1:])
