"""Positive and negative controls for observer integrity and a missed receiver."""

import os
from pathlib import Path

from whole.repair77 import build, compare, run, scope


def check():
    home = Path(os.environ["RUN"]) / "controls77"
    for visitor in ("Whole", "Coverage"):
        build(home / visitor, visitor)
    prefix = "class Q { int x; class Inner { int x; } static Q outer(){return new Q();} int work(){"
    cases = {
        "receiver": ("return outer().new Inner().x;", "fromOuter"),
        "lhs": ("(outer().x)=1; return x;", "fromLhs"),
        "local": ("Q q=outer(); return q.x;", None),
        "unknown": ("return unknown().new Inner().x;", "fromOuter"),
    }
    for name, (body, branch) in cases.items():
        files = {"Q.java": (prefix + body + "}}").encode()}
        seeds = {"stack": ["Q.java:1-1 work"], "anchors": [], "lines": []}
        old, new = [run(home / v, files, seeds, "stock") for v in ("Whole", "Coverage")]
        info, ledger, before, after = compare(name, old, new, files, True)
        if branch:
            (row,) = ledger
            assert row["branch"] == branch and row["context"] == "outside"
            assert row["binding"] == ("Uncertain" if name == "unknown" else "Source")
            if name == "receiver":
                target = int(row["target"])
                assert before[target] == (-1, -1) and min(after[target]) > 0
        else:
            assert not ledger and info["digest"] == info["digestAfter"] and before == after
    assert scope("😀<#if a()>".encode(), {"start": 7, "end": 10})[0] == "directive"
    assert scope(b"Foo()", {"start": -1, "end": 5}) == ("invalid", "")


if __name__ == "__main__":
    check()
