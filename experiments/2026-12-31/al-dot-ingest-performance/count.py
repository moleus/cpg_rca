"""Count actual calls to the original pyparsing routine, outside the timed runs."""
import hashlib
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

from check import base, candidate, pp
from fixtures import grid, chain


def counts(module, path):
    skip = pp.ParserElement._skipIgnorables
    called = consumed = 0

    def track(self, text, pos):
        nonlocal called, consumed
        called += 1
        end = skip(self, text, pos)
        consumed += (end != pos)
        return end

    with patch.object(pp.ParserElement, "_skipIgnorables", track):
        candidate._dot_grammar.cache_clear()
        g = module.load_cpg(path)
        candidate._dot_grammar.cache_clear()
    graph = repr((list(g.nodes(data=True)), list(g.edges(keys=True, data=True))))
    return dict(called=called, advanced=consumed, graph_sha256=hashlib.sha256(graph.encode()).hexdigest())


results = {}
with tempfile.TemporaryDirectory(dir=".") as scratch:
    for name, lines in {"chain": chain(100), "grid": grid(8)}.items():
        dot = Path(scratch) / "export.dot"
        dot.write_text("\n".join(lines)+"\n")
        b, p = counts(base, dot), counts(candidate, dot)
        assert b["graph_sha256"] == p["graph_sha256"] and b["advanced"] == p["advanced"]
        assert p["called"] < b["called"]
        results[name] = dict(base=b, patched=p)
print(json.dumps(results, indent=2))
