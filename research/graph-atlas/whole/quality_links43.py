"""Separate losing a starting observation from losing a path beyond it.

All comparisons refer to the same pinned Java graph and the same set of edits.
Do not score a masked view with a ranking that already saw other observations.
"""
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from fit_audit import ROOT, indexed, sign, table

VIEWS = ("both", "log", "stack_only", "error", "error_stack", "first_line",
         "first_line_stack", "last_line", "last_line_stack", "bracket", "bracket_stack")
PAIRS = (("both", "log"), ("both", "stack_only"), ("both", "error"),
         ("both", "error_stack"), ("both", "first_line_stack"), ("both", "last_line_stack"),
         ("log", "error"), ("log", "first_line"), ("log", "last_line"),
         ("bracket_stack", "both"), ("bracket", "log"))


def inputs():
    results = []
    for w, expected, labels in (("twentieth", 39, 111), ("twentyfirst", 178, 549)):
        p = ROOT / w
        cases, raw, methods, base, graph = (
            indexed(table(p / f)) for f in ("context/cases.csv", "quality.csv", "line-quality.csv",
                                             "evaluation/cases.csv", "context/checks.csv"))
        assert len(cases) == expected
        assert cases.keys() == raw.keys() == methods.keys() == base.keys() == graph.keys()
        ids = {(r["issue"], r["id"]): r for r in table(p / "evaluation/edits.csv")}
        assert len(ids) == labels
        edits = defaultdict(list)
        for e in table(p / "context/edits.csv"):
            r = ids.pop((e["issue"], e["id"]))
            d = int(r["deep_receiver"])
            assert int(e["both"]) == (d if 0 < d <= 24 else -1)
            assert all(-1 == int(e[v]) or 1 <= int(e[v]) <= 24 for v in VIEWS)
            edits[e["issue"]].append((int(r["role"]), e))
        assert not ids
        for k, c in sorted(cases.items()):
            q, m, b = raw[k], methods[k], base[k]
            assert c["repo"] == m["repo"] == q["repo"] == b["repo"]
            assert q["accepted"] == c["lines"] == m["lines"] and m["errors"] == c["errors"]
            assert c["both_path"] == b["full_path"] and c["both_root"] == b["full_root"]
            assert len(edits[k]) == int(c["gold"])
            count = int(graph[k]["methods"])
            row = dict(wave=w, issue=k, repo=c["repo"], methods=count, labels=len(edits[k]),
                       hit=int(b["registered_hit"]), panel=int(c["panel"]),
                       multi=int(c["lines"]) > 1, any_error=int(c["errors"]) > 0,
                       has_frame=int(q["frame_records"]) > 0, timed=int(q["distinct_ticks"]) >= 3)
            for f in ("accepted", "accepted_time", "clipped", "chars_lost", "frame_records",
                      "elided_frames", "frame_elisions", "format_rejected", "embedded_frame",
                      "late_level", "severity_any", "distinct_ticks", "distinct_time"):
                row[f] = int(q[f])
            for f in ("errors", "matched", "ambiguous", "unmatched", "added_no_clip", "added_bracket"):
                row[f] = int(m[f])
            assert row["matched"] + row["unmatched"] == row["accepted"]
            for v in VIEWS:
                covered = [role for role, e in edits[k] if int(e[v]) > 0]
                root = int(c[v + "_root"])
                pool = int(c[v + "_reachable"])
                assert len(covered) == int(c[v + "_labels"]) <= pool <= count
                assert int(c[v + "_path"]) == bool(covered) <= root
                row[v] = (root, int(bool(covered)), int(0 in covered), pool, len(covered))
            for a, z in PAIRS:
                assert all(x >= y for x, y in zip(row[a], row[z], strict=True)), (k, a, z)
                assert all(int(e[z]) == -1 or 0 < int(e[a]) <= int(e[z]) for _, e in edits[k])
            results.append(row)
    assert len({r["issue"] for r in results}) == len(results) == 217
    return results


def groups(rows):
    yield "all", rows
    for v in ("twentieth", "twentyfirst"):
        yield v, [r for r in rows if r["wave"] == v]
    for name in ("multi", "any_error", "has_frame", "timed", "hit"):
        for present in (True, False):
            yield ("" if present else "no_") + name, [r for r in rows if bool(r[name]) == present]


def comparisons(rows):
    for group, items in groups(rows):
        for a, b in PAIRS:
            for column, endpoint in enumerate(("root", "path", "outside")):
                base = sum(r[a][column] for r in items)
                reduced = sum(r[b][column] for r in items)
                lost = [r for r in items if r[a][column] and not r[b][column]]
                assert len(lost) == base - reduced
                blocks = Counter(r["repo"] for r in items)
                changes = Counter(r["repo"] for r in lost)
                leave = [(len(lost) - changes[k]) / (len(items) - n) for k, n in blocks.items() if n < len(items)]
                yield dict(group=group, before=a, after=b, endpoint=endpoint, n=len(items),
                           projects=len(blocks), full=base, retained=reduced, lost=len(lost),
                           lost_no_root=sum(not r[b][0] for r in lost),
                           lost_with_root=sum(r[b][0] for r in lost),
                           lost_projects=len(changes), p_sign=sign(changes),
                           omit_one_min=min(leave), omit_one_max=max(leave))


def loads(rows):
    for group, items in groups(rows):
        for v in VIEWS:
            sizes = [r[v][3] for r in items if r[v][1]]
            yield dict(group=group, view=v, n=len(items), methods=sum(r["methods"] for r in items),
                       labels=sum(r["labels"] for r in items), reached=sum(r[v][3] for r in items),
                       edits_reached=sum(r[v][4] for r in items), reports_reached=len(sizes),
                       median_reached_on_path=median(sizes) if sizes else "",
                       paths_up_to_ten=sum(s <= 10 for s in sizes),
                       outside=sum(r[v][2] for r in items))


def inventory(rows):
    for group, items in groups(rows):
        for key in ("accepted", "accepted_time", "distinct_ticks", "distinct_time", "errors",
                    "severity_any", "late_level", "format_rejected", "embedded_frame", "clipped",
                    "chars_lost", "added_no_clip", "added_bracket", "matched", "ambiguous",
                    "unmatched", "frame_records", "frame_elisions", "elided_frames"):
            counts = [r[key] for r in items]
            yield dict(group=group, measure=key, n=len(items), total=sum(counts),
                       any=sum(v > 0 for v in counts), at_least_three=sum(v >= 3 for v in counts),
                       median=median(counts), maximum=max(counts))


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) == 2
    data = list({"comparison": comparisons, "load": loads, "inventory": inventory}[sys.argv[1]](inputs()))
    writer = csv.DictWriter(sys.stdout, fieldnames=data[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
