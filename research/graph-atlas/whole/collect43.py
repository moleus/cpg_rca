"""Reconcile single-process graph replays with the locked per-method evaluation."""

import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PANELS = {"nineteenth": 70, "twentieth": 39, "twentyfirst": 178}
CUTS = ("local", "parameter", "instance", "static", "localsAndParams", "fields", "variables")
GROUPS = ("production_conflict", "production_ordinary", "other_conflict", "other_ordinary")
SCOPE = ("issue", "path", "position", "line", "parent", "syntax", "symbol", "kind")
MISSING = ("issue", "id", "group", "expressions", "role")
EDITS = ("issue", "id", "role", "registered", "bound", "full", *CUTS)


def read(path):
    with path.open(newline="") as src:
        return list(csv.DictReader(src))


def index(rows, *fields):
    result = {tuple(r[k] for k in fields): r for r in rows}
    assert len(result) == len(rows)
    return result


def write(folder, name, rows, columns):
    folder.mkdir(exist_ok=True, parents=True)
    with (folder / (name + ".csv")).open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=columns, lineterminator="\n", restval=0)
        writer.writeheader()
        writer.writerows(rows)


def integer(r, column):
    return int(r.get(column) or 0)


def verify(graph, totals, missing, scope):
    assert re.fullmatch("[0-9a-f]{64}", totals["signature"])
    assert totals["graph"] == graph["digest"] and totals["methods"] == graph["methods"]
    n = int(graph["methods"])
    reach = int(totals["reached"])
    assert 0 <= reach <= n
    assert all(1 <= int(r["id"]) <= n and r["group"] in GROUPS for r in missing)
    assert len(index(missing, "id")) == len(missing) == n - int(graph["boundMethods"])
    counts = Counter(r["group"] for r in missing)
    assert all(counts[g] == integer(totals, f"cut_bind_{g}_missing") for g in GROUPS)
    assert sum(integer(totals, f"cut_bind_{g}_bound") for g in GROUPS) == n - len(missing)
    assert integer(totals, "cut_duplicate_files") <= int(graph["parsed"])
    for field in ("siteSource", "siteOther", "siteUncertain", "unvisitedSites"):
        assert sum(integer(totals, f"cut_{field}_{g}") for g in GROUPS) == integer(graph, field)
    matrix = Counter()
    for col, value in totals.items():
        if col.startswith("cut_syntax_"):
            a, b = col.split("_")[2:]
            matrix[a, b] += int(value)
    for a in ("local", "parameter", "field"):
        assert sum(v for (s, k), v in matrix.items() if s == a) == integer(graph, f"var_{a}_mapped")
    for b in CUTS[:4]:
        assert sum(v for (s, k), v in matrix.items() if k == b) + integer(graph, "varExtra_" + b) == int(graph["decl_" + b])
        for op in ("read", "write"):
            assert integer(totals, f"cut_{b}_{op}s") == integer(graph, f"varAccess_{b}_{op}")
    assert Counter((r["syntax"], r["symbol"]) for r in scope) == Counter({
        (s, k): v for (s, k), v in matrix.items() if s != ("field" if k in ("instance", "static") else k)})
    for name in CUTS:
        lost = integer(totals, "cut_" + name + "_lost")
        longer = integer(totals, "cut_" + name + "_longer")
        assert 0 <= lost <= integer(totals, "cut_variables_lost") <= reach
        assert 0 <= longer <= reach - lost


def check_edit(r, original, missing):
    assert (r["id"], r["role"], r["registered"], r["full"]) == (
        original["id"], original["role"], original["registered"], original["deep_receiver"])
    assert int(r["bound"]) == (int(r["id"] not in missing) if r["id"].isdigit() else -1)
    for parent, children in (("full", CUTS), ("localsAndParams", CUTS[:2]), ("fields", CUTS[2:4])):
        for child in children:
            a, b = (parent, child) if parent == "full" else (child, parent)
            assert int(r[b]) == -1 or 0 < int(r[a]) <= int(r[b])
    assert int(r["variables"]) == -1 or all(0 < int(r[k]) <= int(r["variables"]) for k in CUTS)


def metrics(rows):
    result = {}
    base = [r for r in rows if int(r["full"]) > 0]
    hit = any(0 < int(r["registered"]) <= 10 for r in rows)
    result.update(reports=1, edits=len(rows), unmapped=sum(int(r["bound"]) < 0 for r in rows),
                  unbound=sum(r["bound"] == "0" for r in rows), hit=int(hit),
                  path=int(bool(base)), pathMiss=int(bool(base) and not hit), reached=len(base))
    for k in CUTS:
        lost = [r for r in base if int(r[k]) == -1]
        result[k + "Lost"] = len(lost)
        result[k + "Longer"] = sum(int(r[k]) > int(r["full"]) for r in base)
        result[k + "Necessary"] = int(bool(base) and len(lost) == len(base))
        result[k + "AnyLost"] = int(bool(lost))
        result[k + "LostOnMiss"] = int(bool(lost) and not hit)
    return result


def collect(wave, directory):
    p = ROOT / "whole/results" / wave
    inputs = directory.resolve(strict=True) / wave
    graphs = index([g for g in read(p / "graphs.csv") if g["view"] == "all"], "issue")
    cases = index(read(p / "evaluation/cases.csv"), "issue")
    targets = index(read(p / "evaluation/edits.csv"), "issue", "id")
    assert len(cases) == PANELS[wave] and set(cases) == set(graphs)
    difficult = ({k for k, r in cases.items() if int(r["panel"])} if wave == "twentyfirst" else
                 {(r["issue"],) for r in read(ROOT / "results/panel-routes.csv")
                  if r["wave"] == wave and int(r["difficult"])})
    assert difficult <= set(cases)
    sets = {}
    for part in ("graphs", "scope", "unbound", "edits", "conflicts"):
        data = defaultdict(list)
        for file in sorted((inputs / part).glob("*.csv")):
            assert (file.stem,) in cases
            for row in read(file):
                assert row["issue"] == file.stem
                data[file.stem].append(row)
        sets[part] = data
    final, missing, scope, edits, comparison = [], [], [], [], []
    conflicts = []
    for key in sorted(cases):
        case, g = cases[key], graphs[key]
        issue, = key
        totals, = sets["graphs"][issue]
        unbound, diff, rows = (sets[x][issue] for x in ("unbound", "scope", "edits"))
        verify(g, totals, unbound, diff)
        groups = sets["conflicts"][issue]
        assert len({r["path"] for r in groups}) == integer(totals, "cut_duplicate_files")
        repeated = Counter(r["name"] for r in groups)
        assert min(repeated.values(), default=2) >= 2
        assert integer(totals, "cut_identical_types") <= len(repeated) == integer(totals, "cut_duplicate_types")
        conflicts.extend(groups)
        failed = {r["id"] for r in unbound}
        assert len(rows) == int(case["mapped"])
        for r in rows:
            check_edit(r, targets.pop((issue, r["id"])), failed)
        row = dict(issue=issue, repo=g["repo"], difficult=int(key in difficult), gold=int(case["gold"]), **metrics(rows))
        assert row["hit"] == int(0 < int(case["registered"]) <= 10)
        assert row["edits"] - row["unmapped"] == int(case["declared_targets"])
        comparison.append(row)
        final.append(totals)
        missing.extend(unbound)
        scope.extend(diff)
        edits.extend(rows)
    assert not targets
    dest = p.parent / "cuts43" / wave
    names = ["issue", "graph", "methods", "reached", "signature"]
    columns = sorted(set().union(*(r.keys() for r in final)) - set(names))
    assert all(c.startswith("cut_") for c in columns)
    write(dest, "graphs", final, names + columns)
    write(dest, "scope", scope, SCOPE)
    write(dest, "conflicts", conflicts, ("issue", "name", "path"))
    write(dest, "unbound", missing, MISSING)
    write(dest, "edits", edits, EDITS)
    write(dest, "cases", comparison, list(comparison[0]))
    summary = []
    for name in ("intake", "difficult"):
        selected = [r for r in comparison if name == "intake" or r["difficult"]]
        summary.append(dict(group=name, **{c: sum(r[c] for r in selected) for c in list(comparison[0])[3:]}))
    write(dest, "summary", summary, list(summary[0]))
    print(wave, len(final), len(missing), len(scope), len(edits), len(difficult))


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) == 3
    collect(sys.argv[1], Path(sys.argv[2]))
