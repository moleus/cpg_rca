"""Frame pair matching and exact-site diagnostics. Only exact hits may seed a walk."""

import csv
import gzip
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import alternative_run as ar
from .alternative_primary import WAVES, primary, tables

RESULT = Path("whole/results/alternatives")


def csvout(path, rows):
    with path.open("w") as f:
        writer = csv.DictWriter(f, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def tsvout(path, rows):
    with (
        path.open("wb") as stream,
        gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as f,
    ):
        f.write(("\t".join(rows[0]) + "\n").encode())
        for row in rows:
            assert list(row) == list(rows[0])
            f.write(("\t".join(map(str, row.values())) + "\n").encode())


def read(folder, k):
    x = json.loads((folder / (k + ".json")).read_bytes())
    assert k == x["issue"]
    return x


def classify(k, records, data, graph):
    bycaller = defaultdict(list)
    byname = defaultdict(list)
    names = {}
    for owner, (name, _) in data["owners"].items():
        caller = ar.key(name)
        bycaller[caller].append(int(owner))
        names[int(owner)] = caller
    for site in data["calls"]:
        _ordinal, m, c, _a, _b, _node = site
        byname[(*names[m], c)].append(site)
    matched = set()
    out = []
    for stem, method, line, callee, count in records:
        caller = (stem, method)
        owners = bycaller[caller]
        calls = byname[(*caller, callee)]
        assert line > 0 and count > 0
        starts = [z for z in calls if line == z[3]]
        selectors = [z for z in calls if line == z[4]]
        exact = [z for z in calls if line in z[3:5]]
        both = [z for z in exact if z[3] == z[4]]
        roots = {z[5] for z in exact if z[5]}
        matched.update(roots)
        if both:
            group = "both"
        elif starts and selectors:
            group = "different_sites"
        elif starts:
            group = "start_only"
        elif selectors:
            group = "selector_only"
        else:
            group = "none"
        shift = not exact and len(calls) == len(owners) == 1 and calls[0][3] > 0
        choice = calls[0] if shift else None
        out.append(
            {
                "issue": k,
                "stem": stem,
                "caller": method,
                "line": line,
                "callee": callee,
                "count": count,
                "owners": len(owners),
                "same_name": len(calls),
                "start": len(starts),
                "selector": len(selectors),
                "both": len(both),
                "exact": len(exact),
                "kind": group,
                "shift_only": int(shift),
                "start_minus_reported": choice[3] - line if shift else "",
                "selector_minus_reported": choice[4] - line
                if shift and choice[4] > 0
                else "",
                "ordinals": " ".join(str(z[0]) for z in exact),
                "nodes": " ".join(map(str, sorted(roots))) if graph else "",
                "unvisited": len(exact) - len(roots) if graph else "",
            }
        )
    if graph:
        assert len(matched) == data["stats"]["pairRoots"]
    return out, matched


def counts(w, repo, k, selected, detail, roots, graph):
    def positions(rows):
        return {(r["stem"], r["caller"], r["line"]) for r in rows}

    initial = positions(r for r in detail if r["start"])
    found = positions(r for r in detail if r["exact"])
    freq = Counter((r["stem"], r["caller"], r["line"]) for r in detail)
    return {
        "wave": w,
        "repo": repo,
        "issue": k,
        "primary": int(selected),
        "graph": int(graph),
        "pairs": len(detail),
        "occurrences": sum(r["count"] for r in detail),
        "positions": len(freq),
        "multi_callee": sum(n > 1 for n in freq.values()),
        "start_positions": len(initial),
        "exact_positions": len(found),
        "new_positions": len(found - initial),
        "with_owner": sum(r["owners"] > 0 for r in detail),
        "with_name": sum(r["same_name"] > 0 for r in detail),
        **{
            v: sum(r["kind"] == v for r in detail)
            for v in ("start_only", "selector_only", "both", "different_sites", "none")
        },
        "start": sum(r["start"] > 0 for r in detail),
        "exact": sum(r["exact"] > 0 for r in detail),
        "exact_occurrences": sum(r["count"] for r in detail if r["exact"]),
        "shift": sum(r["shift_only"] for r in detail),
        "ambiguous": sum(r["exact"] > 1 for r in detail),
        "ambiguous_owner": sum(r["owners"] > 1 for r in detail),
        "ambiguous_name": sum(r["same_name"] > 1 for r in detail),
        "roots": len(roots) if graph else "",
        "unvisited_exact": sum(r["unvisited"] for r in detail) if graph else "",
    }


def match_controls():
    sys.path.insert(0, str(Path("whole").resolve()))
    from worker import Worker

    os.environ["WHOLE_CLASSES"] = str(ar.classes)
    lines = [
        "class P {",
        "  P sink(int x) {return this;}",
        "  void test() {",
        "    this",
        "      .sink(1);",
        "    new P();",
        "  }",
        "  void repeat() {sink(1);sink(2);}",
        "  void overload() {sink(3);}",
        "  void overload(int x) {}",
        "  void together(){sink(v());}",
        "  int v(){return 2;}",
        "}",
    ]
    tests = [
        ("test", 4, "sink", "start_only", 1, 0),
        ("test", 5, "sink", "selector_only", 1, 0),
        ("test", 6, "<init>", "both", 1, 0),
        ("test", 8, "sink", "none", 0, 1),
        ("test", 6, "v", "none", 0, 0),
        ("repeat", 8, "sink", "both", 2, 0),
        ("repeat", 9, "sink", "none", 0, 0),
        ("overload", 10, "sink", "none", 0, 0),
        ("together", 11, "sink", "both", 1, 0),
        ("together", 11, "v", "both", 1, 0),
    ]
    rows = [["P", m, l, c, 1] for m, l, c, *_ in tests]
    worker = Worker(heap=256, cpus=1)
    capture = ar.Capture(rows)
    files = {"P.java": "\n".join(lines).encode()}
    try:
        stats = worker.run(
            files, ar.seeds_for({"lines": []}, rows, False), lambda _: True, capture
        )
    finally:
        worker.close()
    info = capture.finish(stats, files)
    detail, roots = classify("control", rows, info, True)
    assert len(roots) == 6
    for row, expected in zip(detail, tests, strict=True):
        assert (row["kind"], row["exact"], row["shift_only"]) == expected[3:], (
            row,
            expected,
        )
    assert detail[0]["nodes"] == detail[1]["nodes"]
    assert detail[-1]["nodes"] != detail[-2]["nodes"]
    print(
        "verified independent start and selector, constructor, shifted, wrong name, ambiguous and nested calls"
    )
    return detail


def layout():
    with Path("whole/results/original-witness/cases.csv").open() as f:
        for r in csv.DictReader(f):
            yield "original", r["repo"], r["issue"], bool(int(r["strict"])), True
    for wave in WAVES:
        cohort = set(primary(wave))
        for r in tables(wave):
            k = r["issue"]
            yield wave, r["repo"], k, k in cohort, k in cohort or k == "DRILL-1058"


def reconcile(data, syntax):
    assert (
        data["coord_sha"] == syntax["coord_sha"]
        and data["manifest"] == syntax["manifest"]
    )
    assert [z[:5] for z in data["calls"]] == [z[:5] for z in syntax["calls"]]
    assert {k: m for k, (m, v) in data["owners"].items()} == {
        k: m for k, (m, v) in syntax["owners"].items()
    }


def groups(rows):
    bygroup = defaultdict(list)
    for r in rows:
        w = r["wave"]
        bygroup[w].append(r)
        if w != "original":
            bygroup["six-intakes"].append(r)
        if r["primary"]:
            bygroup[w + ".primary"].append(r)
            if w not in ("original", "fourteenth"):
                bygroup["historical.primary"].append(r)
    results = []
    for name, b in bygroup.items():
        row = {
            "group": name,
            "reports": len(b),
            "with_pairs": sum(bool(r["pairs"]) for r in b),
        }
        for field in (
            "pairs",
            "positions",
            "occurrences",
            "multi_callee",
            "start_only",
            "selector_only",
            "both",
            "different_sites",
            "none",
            "start",
            "exact",
            "exact_occurrences",
            "shift",
            "ambiguous",
            "ambiguous_owner",
            "ambiguous_name",
            "start_positions",
            "exact_positions",
            "new_positions",
            "roots",
            "unvisited_exact",
        ):
            row[field] = (
                sum(r[field] for r in b) if all(r[field] != "" for r in b) else ""
            )
        for field in (
            "start",
            "exact",
            "selector_only",
            "shift",
            "ambiguous",
            "new_positions",
        ):
            row["reports_" + field] = sum(bool(r[field]) for r in b)
        row["reports_first_exact"] = sum(bool(r["exact"]) and not r["start"] for r in b)
        results.append(row)
    with Path("results/site-population.csv").open() as f:
        fixed = {
            r["group"].replace(".strict", ".primary"): r for r in csv.DictReader(f)
        }
    for r in results:
        if r["group"] not in fixed:
            continue
        ref = fixed[r["group"]]
        for x, y in (
            ("reports", "reports"),
            ("with_pairs", "observed"),
            ("pairs", "tuples"),
            ("positions", "positions"),
            ("occurrences", "occurrences"),
            ("multi_callee", "multiple"),
        ):
            assert r[x] == int(ref[y]), (x, y, r["group"])
    return results


def main(mode):
    original = ar.pairs(True)
    additional = ar.pairs(False)
    data_rows = []
    pair_rows = []
    site_rows = []
    for w, repo, k, selected, graph in layout():
        if mode == "syntax" and w == "original":
            continue
        if mode == "original" and w != "original":
            continue
        records = (original if w == "original" else additional)[k]
        graph = graph and mode != "syntax"
        data = read(ar.out / w if graph else ar.out / "syntax" / w, k)
        if graph and w != "original":
            reconcile(data, read(ar.out / "syntax" / w, k))
        detail, roots = classify(k, records, data, graph)
        pair_rows.extend(detail)
        data_rows.append(counts(w, repo, k, selected, detail, roots, graph))
        for p, m, c, a, b, node in data["calls"]:
            name = data["owners"][str(m)][0]
            site_rows.append(
                {
                    "issue": k,
                    "ordinal": p,
                    "caller_id": m,
                    "method": name,
                    "callee": c,
                    "start": a,
                    "selector": b,
                    "node": node if graph else "",
                    "seed": int(node in roots) if graph else "",
                }
            )
    assert len({r["issue"] for r in data_rows}) == len(data_rows)
    for k, m, c, a, b in (
        ("FLINK-15308", "main", "runSecured", 967, 968),
        ("FLINK-15308", "main", "parseParameters", 968, 968),
        ("DRILL-1058", "visitOp", "getBatch", 62, 62),
        ("DRILL-1058", "visitOp", "getChildren", 62, 62),
    ):
        if not any(r["issue"] == k for r in data_rows):
            continue
        assert any(
            r["issue"] == k
            and r["method"].endswith(" " + m)
            and r["callee"] == c
            and r["start"] == a
            and r["selector"] == b
            and r["seed"] != 0
            for r in site_rows
        ), (k, c)
    dest = RESULT if mode == "all" else ar.out / ("check-" + mode)
    dest.mkdir(exist_ok=True, parents=True)
    csvout(dest / "positions.csv", data_rows)
    csvout(dest / "position-groups.csv", groups(data_rows))
    if mode == "syntax":
        csvout(RESULT / "syntax-groups.csv", groups(data_rows))
    tsvout(dest / "pairs.tsv.gz", pair_rows)
    tsvout(dest / "calls.tsv.gz", site_rows)
    print("matched", len(data_rows), len(pair_rows), len(site_rows))


if __name__ == "__main__":
    if sys.argv[1] == "controls":
        csvout(RESULT / "controls.csv", match_controls())
    else:
        main(sys.argv[1])
