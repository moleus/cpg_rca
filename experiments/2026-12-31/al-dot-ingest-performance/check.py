"""Small input differentials against independent imports of both builder files."""
from collections import Counter
import contextlib
import hashlib
import importlib.util
import io
import itertools
import json
from pathlib import Path
import tempfile
import sys
import warnings

sys.path.insert(0, str(Path("base").resolve()))
import builder as base
import pydot.dot_parser as dp
import pyparsing as pp
from fixtures import chain, grid

spec = importlib.util.spec_from_file_location("candidate", "patched/builder.py")
candidate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(candidate)

CASES = {
    "merge": 'digraph { "a" [label="old" color=red]; a [label="new"]; a -> b [label="1"];'
             ' b -> c; a -> b [label="2"]; a -> a [label="loop"]; }',
    "unicode": 'digraph { "Київ" -> "東京🧭" [label="café • e\u0301"]; }',
    "quotes": r'digraph { "a\"b" [label="a\"b \\ c \n \t # /*x*/ //"]; "a\"b" -> "c"; }',
    "continued": 'digraph { x [label="a\\\nb"]; x -> y [label="x" + "y"]; }',
    "html": 'digraph { a [label=<<B>É</B>>]; a -> b [label=<b>]; }',
    "attrs": 'digraph { node [shape=box]; edge [color=red]; graph [id=q]; "node"; x [x=1,x=2][z=-3]; }',
    "ports": 'digraph { a:w -> b:s -> c; subgraph cluster_A { a; b; } }',
    "multiple": "digraph { x -> y } graph { i -- j }",
    "empty": "digraph { }",
    "empty_file": "",
    "bad_graph": "plain { a -> b; }",
    "missing_close": 'digraph { x -> y [label="a"];',
    "bad_edge": "digraph { a -> ; }",
    "bad_quote": 'digraph { x [label="\\"]; }',
    "bad_html": "digraph { x [label=<<B>]; }",
    "bad_comment": "digraph { x; /* never ends }",
    "bad_attr": "digraph { a [label=]; }",
    "trailing": "digraph { x } extra trailing @@@",
    "bad_utf8": b'digraph { "a" [label="\xff"]; }',
    "chain": "\n".join(chain(26)),
    "grid": "\n".join(grid(8)),
}
for i, (space, marker) in enumerate(itertools.product(
        ["", " ", "\t", "\r\n", "   \n\t  "],
        ["# note\n", "// note\n", "/* note */", "/*x*/ # y\n // z\n", "/*x*/ /* y */"])):
    c = space+marker
    CASES[f"comments{i}"] = f'{c}digraph {c}{{ {c}a {c}-> {c}b {c}[label={c}"# // /* */"]; {c}}}'
source = 'digraph { a [label="β"]; /* c */ a -> b [label="x"]; }'
for n in range(1, len(source)):
    CASES[f"truncated{n}"] = source[:n]


def observe(module, path):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            g = module.load_cpg(path)
            state = ("ok", type(g), g.graph, list(g.nodes(data=True)), list(g.edges(keys=True, data=True)),
                     list(g.in_edges(keys=True, data=True)))
        except Exception as exc:
            state = ("error", type(exc), exc.args)
    return repr(state), out.getvalue(), err.getvalue(), [(w.category.__name__, str(w.message)) for w in caught]


def main():
    before = [id(t) for t in dp.GraphParser.parser.visit_all()]
    # Exercise the cloned grammar before the original parser is streamlined.
    counts = Counter()
    digest = hashlib.sha256()
    with tempfile.TemporaryDirectory(dir=".") as scratch:
        path = Path(scratch) / "export.dot"
        for name, case in CASES.items():
            path.write_bytes(case if isinstance(case, bytes) else case.encode())
            right = observe(candidate, path)
            left = observe(base, path)
            assert left == right, (name, left, right)
            counts["ok" if left[0].startswith("('ok'") else "error"] += 1
            counts["diagnostics"] += bool(left[1] or left[2])
            digest.update(repr((name, left)).replace(str(path), "export.dot").encode())
            if name == "merge":
                g = candidate.load_cpg(path)
                assert g.nodes["a"] == {"label": '"new"', "color": "red"}
                assert [v["label"] for v in g["a"]["b"].values()] == ['"1"', '"2"']
            if name in ("bad_graph", "bad_edge", "bad_quote", "bad_utf8", "missing_close"):
                assert left[0].startswith("('error'")
            if name in ("chain", "grid", "unicode", "quotes", "continued") or name.startswith("comments"):
                assert left[0].startswith("('ok'")
    assert not set(before).intersection(id(t) for t in candidate._dot_grammar().visit_all())
    assert all("_skipIgnorables" not in vars(t) for t in dp.GraphParser.parser.visit_all())
    print(json.dumps(dict(equal=len(CASES), counts=counts, digest=digest.hexdigest()), indent=2))


if __name__ == "__main__":
    main()
