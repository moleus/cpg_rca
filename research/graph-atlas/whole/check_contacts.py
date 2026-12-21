"""Reconcile the published contact tables using only Python and earlier CSVs, offline."""
import csv
import gzip
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "results"
BASE = ROOT / "fifteenth"
OUT = ROOT / "fifteenth-contacts"
KEY = ("issue", "view", "mode", "method")
POINT = re.compile(r"(\d+)@(.+?\.java):(-?\d+)/([^/]+)/(.*)")


def read(path):
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8", newline="") as src:
            return list(csv.DictReader(src, delimiter="\t"))
    with path.open(encoding="utf-8", newline="") as src:
        return list(csv.DictReader(src))


def key(row, names=KEY):
    return tuple(row[k] for k in names)


def index(path, names=KEY):
    rows = read(path)
    out = {key(r, names): r for r in rows}
    assert len(rows) == len(out)
    return out


def check_graphs():
    original = index(BASE / "graphs.csv", KEY[:2])
    graphs = index(OUT / "graphs.csv", KEY[:3])
    assert len(original) == 182 and len(graphs) == 364
    for k, g in original.items():
        for mode in ("values", "receiver"):
            a = graphs[k + (mode,)]
            assert key(g, ("methods", "sha256", "digest")) == key(a, ("methods", "sha256", "digest"))
            assert a["visited"] == g["visited_" + mode]
            assert int(a["visited"]) == int(a["positive"]) + int(a["roots"])
            assert 0 <= int(a["positive_witnesses"]) <= int(a["positive_expr"]) <= int(a["positive"])
            assert -1 <= int(a["max_depth"]) <= 24
        assert graphs[k + ("values",)]["roots"] == graphs[k + ("receiver",)]["roots"]
    print(len(graphs), "views with mode,", sum(int(g["visited"]) for g in graphs.values()), "P rows")
    return graphs


def check_chain(row, links):
    points = [POINT.fullmatch(p) for p in row["points"].split(" | ")]
    edges = row["transfers"].split()
    ids = [p[1] for p in points]
    assert 1 <= len(edges) == int(row["steps"]) <= 24 and len(set(ids)) == len(ids) == len(edges)+1
    assert (ids[0], ids[-1]) == (row["node"], row["root"])
    assert points[0].groups()[2:] == key(row, ("line", "kind", "value"))
    loc = re.fullmatch(r"(.+\.java):(\d+)-(\d+) (.+)", row["method"])
    assert loc[1] == points[0][2] and int(loc[2]) <= int(row["line"]) <= int(loc[3])
    assert row["kind"] in {"op", "write", "read", "local", "call", "literal"}
    assert row["chosen"] == str(int(row["selected"] == ids[0]))
    if row["ownership"] == "eligible":
        assert row["owners"] == row["declaration"] != "0"
    if row["ownership"] == "multiple_ranges":
        assert len(row["owners"].split()) > 1
    if row["mode"] == "values":
        assert not {"receiver", "unresolvedReceiver"}.intersection(edges)
    # A P node has only one successor in a fixed tree, even across different edits.
    for i, ident in enumerate(ids):
        a = points[i][0], (edges[i], ids[i+1]) if i < len(edges) else None
        assert links.setdefault(ident, a) == a
    # Pair edges in forward order independently of the extractor's reverse scan.
    stack, pairs = [], set()
    for i, edge in enumerate(edges):
        if edge in ("load", "store"):
            stack.clear()
        if edge == "argument":
            stack.append(i)
        if edge == "return" and stack:
            pairs.add((ids[stack.pop()], ids[i+1]))
    assert len(pairs) == int(row["pairs"])
    flags = defaultdict(int)
    for detail in filter(None, row["pair_details"].split(" | ")):
        pair, status, spans = detail.split(" ", 2)
        a, b = pair.split(">")
        pairs.remove((a, b))
        arg, call = points[ids.index(a)], points[ids.index(b)]
        if status == "different_file":
            assert arg[2] != call[2] and call[4] == "call"
        elif status in ("outside_arguments", "compatible"):
            assert arg[2] == call[2] and call[4] == "call" and spans
            within = any(int(x) <= int(arg[3]) <= int(y)
                         for x, y in (s.split("-") for s in spans.split(",")))
            assert within == (status == "compatible")
        else:
            assert status == "unknown"
        flags[status] += 1
    assert not pairs and int(row["conflict"]) == flags["different_file"] + flags["outside_arguments"]
    assert all(int(row[k]) == flags[k] for k in ("compatible", "unknown"))


def check_rows(graphs):
    targets = index(OUT / "targets.csv")
    ledger = index(ROOT / "fifteenth-lines/locations.csv")
    paths = index(BASE / "variable-census/paths.csv")
    original = {(r["issue"], r["method"]) for r in read(BASE / "targets.tsv.gz")}
    assert len(original) == 403 and len(targets) == 1612
    assert targets.keys() == ledger.keys() == paths.keys()
    assert set(targets) == {(i, v, m, method) for i, method in original
                            for v in ("prior", "all") for m in ("values", "receiver")}
    counts = defaultdict(int)
    for k in targets:
        counts[k[:3]] += 1
    assert all(int(g["edited_keys"]) == counts[k] for k, g in graphs.items())
    chains = read(OUT / "chains.tsv.gz")
    assert [r for r in chains if r["issue"] == "OODT-7"] == read(OUT / "oodt.csv")
    by_key, links = defaultdict(list), defaultdict(dict)
    for row in chains:
        k = key(row)
        t = targets[k]
        for col in ("primary", "selected", "declaration"):
            assert t[col] == row[col]
        check_chain(row, links[k[:3]])
        by_key[k].append(row)
    for k, t in targets.items():
        prev, path, group = ledger[k], paths[k], by_key[k]
        assert len({r["node"] for r in group}) == len(group)
        assert all(t[c] == prev[c] for c in ("primary", "steps", "old_lines", "insertion_sites"))
        assert t["steps"] == path["steps"]
        picked = [r for r in group if r["chosen"] == "1"]
        assert len(picked) == int(t["selected"] != "0") == int(int(t["steps"]) > 0)
        if picked:
            assert all(picked[0][c] == path[c] for c in ("steps", "transfers", "points"))
            assert picked[0]["line"] == prev["start"]
        assert int(t["selected_conflict"]) == any(int(r["conflict"]) for r in picked)
        assert int(t["selected_eligible"]) == any(r["ownership"] == "eligible" for r in picked)
        for tag, flag, prior in (("old", "changed", "intersects"), ("gap", "beside", "by_insertion")):
            matches = [r for r in group if int(r[flag])]
            usable = [r for r in matches if r["ownership"] == "eligible"]
            retained = sum(int(r["chosen"]) for r in usable)
            assert int(prev[prior]) == int(t["historical_"+tag]) == sum(int(r["chosen"]) for r in matches)
            assert int(t["selected_"+tag]) == retained
            assert int(t["excluded_"+tag]) == len(matches)-len(usable)
            assert int(t[tag+"_starts"]) == len(usable)
            assert int(t["other_"+tag]) == len(usable)-retained
            assert int(t["unrefuted_"+tag]) == sum(not int(r["conflict"]) for r in usable)
            assert int(t["any_"+tag]) == bool(usable)
            assert int(t["gained_"+tag]) == bool(usable)-retained
    print(len(targets), "target rows,", len(chains), "chains,", sum(int(r["pairs"]) for r in chains),
          "paired transfers,", sum(bool(int(r["conflict"])) for r in chains), "flagged chains")
    return targets


def check_totals(graphs, targets):
    reports = {k[0] for k in graphs}
    primary = {r["issue"] for r in read(ROOT / "transfer/cases.csv")}
    assert len(reports) == 91 and len(primary) == 8
    assert all(int(r["primary"]) == (k[0] in primary) for k, r in targets.items())
    summary = index(OUT / "summary.csv", ("view", "mode", "group"))
    assert len(summary) == 8
    for v, m in {k[1:] for k in graphs}:
        for name, issues in (("primary", primary), ("intake", reports)):
            s = summary[v, m, name]
            rows = [r for k, r in targets.items() if k[0] in issues and k[1:3] == (v, m)]
            assert int(s["reports"]) == len(issues) and int(s["edits"]) == len(rows)
            sets = {}
            for c in (field[:-8] for field in s if field.endswith("_reports")):
                hits = [r["issue"] for r in rows if int(r[c])]
                sets[c] = set(hits)
                assert int(s[c]) == len(hits) and int(s[c+"_reports"]) == len(sets[c])
            for tag in ("old", "gap"):
                new = sets["any_"+tag]-sets["selected_"+tag]
                assert int(s["new_reports_"+tag]) == len(new)
                if name == "primary":
                    assert new == ({"HOP-4059", "HOP-4489"} if tag == "old" else set())
                    assert not sets["unrefuted_"+tag]
    print(len(summary), "summaries verified")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    graphs = check_graphs()
    check_totals(graphs, check_rows(graphs))
