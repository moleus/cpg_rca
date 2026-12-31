"""Separate configuration control. This is not the stock grammar benchmark."""
import importlib.util
import json
from pathlib import Path
import sys

from checks import differing, observe
from fixtures import write
from measure import versions


def compare():
    sys.path.insert(0, str(Path("guard").resolve()))
    import builder
    import pyparsing as pp
    assert versions() == ["4.0.1", "3.3.2", "3.6.1"]
    assert "pydot.dot_parser" not in sys.modules
    pp.ParserElement.set_default_whitespace_chars(pp.ParserElement.DEFAULT_WHITE_CHARS + "\f")
    import pydot.dot_parser

    samples = {
        "start": "@digraph { oak -> fir; }",
        "name": "digraph @Wood { oak -> fir; }",
        "open": "digraph Wood@{ oak -> fir; }",
        "statement": "digraph { oak; @fir; }",
        "edge": "digraph { oak@->fir; }",
        "target": "digraph { oak ->@fir; }",
        "literal": "digraph { oak [label=@green]; }",
        "close": "digraph { oak; @}",
        "two": "digraph { oak; } @digraph { fir; }",
    }
    spec = importlib.util.spec_from_file_location("stock_builder", "base/builder.py")
    stock = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stock)

    report = {"tested": 0, "fallback": [], "differences": {}, "stock_errors": []}
    for name, body in samples.items():
        for i, comment in enumerate(("# tree\n", "// tree\n", "/* tree */")):
            key = f"{name}_{i}"
            write("custom", key, body.replace("@", "\f" + comment))
            path = Path("custom", key, "export.dot")
            b, calls = observe(builder, path, True)
            a, _ = observe(stock, path, False)
            report["tested"] += 1
            if calls:
                report["fallback"].append(key)
            if "error" in a:
                report["stock_errors"].append(key)
            if a != b:
                report["differences"][key] = differing(a, b)
    return report


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
