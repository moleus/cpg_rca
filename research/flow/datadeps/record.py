"""Read what Instrument, Driver and RunMain write."""

from pathlib import Path


def table(path):
    """(place number -> [kind, class, method, descriptor, line or lines, field]), {class: [source file, T or P]}, classes that could not be instrumented fully."""
    rows, source, weak = {}, {}, []
    for line in Path(path).read_text(encoding="utf8", errors="replace").split("\n"):
        p = line.split("\t")
        if p[0] == "K":
            source[p[1]] = [p[2], p[3]]
        elif p[0] == "W":
            weak.append(p[1:])
        elif p[0]:
            rows[int(p[0])] = p[1:]
    return rows, source, weak


def output(path):
    """Record of one run, None when the run did not write it to the end."""
    path = Path(path)
    if not path.exists():
        return None
    r = {"outcome": "", "error": "", "message": "", "stack": [], "covered": [], "calls": [], "data": [], "via": [], "whole": False}
    for line in path.read_text(encoding="utf8", errors="replace").split("\n"):
        p = line.split("\t")
        if p[0] == "O":
            r["outcome"], r["error"], r["message"] = p[1], p[2] if len(p) > 2 else "", p[3] if len(p) > 3 else ""
        elif p[0] == "B":
            r["stack"].append([])
        elif p[0] == "F":
            r["stack"][-1].append([p[1], p[2], int(p[3])])
        elif p[0] == "X":
            r["covered"].append(int(p[1]))
        elif p[0] == "C":
            r["calls"].append([int(p[1]), int(p[2])])
        elif p[0] == "D":
            r["data"].append([int(p[1]), int(p[2])])
        elif p[0] == "V":
            r["via"].append([int(x) for x in p[1:]])
        elif p[0] == "END":
            r["whole"] = True
    return r if r["whole"] else None


def used(rows, run):
    """Only the rows that the run mentions, and the M rows of their methods."""
    ids = {x for pair in run["calls"] + run["data"] for x in pair} | {x for v in run["via"] for x in v[1:]}
    ids |= {i for v, k, f in run["via"] for i in (k, f)}
    methods = {tuple(rows[i][1:4]) for i in ids if i in rows}
    return {i: x for i, x in rows.items() if i in ids or x[0] == "M" and tuple(x[1:4]) in methods}
