"""Offline cross-checks of the published aggregates. No CPG or live service needed."""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import statistics
import sys

folder = Path(sys.argv[1])
here = Path(__file__).resolve().parent
metrics = json.loads((folder/"metrics.json").read_text())
costs = json.loads((folder/"costs.json").read_text())
assert len(costs) == 14
assert metrics["tests"] == dict(base=38, off=38, typed=38, on=38)
for key, path in (("patch","edges.patch"), ("fixture","fixture/Cases.java")):
    assert metrics["pins"][key] == hashlib.sha256((here/path).read_bytes()).hexdigest()
for service, roots, count, changed, methods in (("cases",17,37,14,14), ("cli",43,89,7,8)):
    comp = metrics[service]["comparison"]
    assert comp["base"] == comp["off"]
    assert comp["off"]["identical_files"] == count
    assert comp["on"]["identical_files"] == count - changed - 1
    assert len(comp["on"]["changed_roots"]) == changed
    assert comp["on"]["changed_method_count"] == methods
    assert {v["roots"] for v in comp.values()} == {roots}
    assert len({v["ordered_roots_and_methods_sha256"] for v in comp.values()}) == 1
    by_mode = defaultdict(list)
    for row in costs:
        if row["service"] == service:
            assert row["seconds"] > 0 and row["rss_KiB"] > 0 and row["files"] == count
            by_mode[row["mode"]].append(row)
    assert set(by_mode) == set(comp)
    for pair in by_mode.values():
        assert sorted(x["trial"] for x in pair) == [1,2]
        assert len({x["output_sha256"] for x in pair}) == 1
    assert by_mode["base"][0]["output_sha256"] == by_mode["off"][0]["output_sha256"]
for batch in ("first_normalization", "normalization"):
    for mode, row in metrics[batch].items():
        assert len(row["cpu_ms"]) == 21 and statistics.median(row["cpu_ms"]) == row["median_ms"]
        assert row["sha256"] == metrics["normalization"][mode]["sha256"]

for mode, expected, bound in [
        ("base", (12,19,8,4,15), (1,6,1,0,1)),
        ("typed",(23,8,17,6,32), (4,3,18,0,4)),
        ("on",   (29,2,5,10,38), (7,0,0,1,15))]:
    scores = metrics["scores"][mode]
    for name, row in scores["details"].items():
        observed = set(row["observed"])
        assert observed == set(metrics["scores"]["base"]["details"][name]["observed"])
        assert observed == set(row["accepted"]) | set(row["missing"])
        assert not observed.intersection(row["extra"])
        assert not set(row["accepted"]).intersection(row["missing"])
        assert len(row["accepted"]) + len(row["extra"]) <= row["paths"]
    for group, target in (("finite",expected), ("bounded",bound)):
        rows = [r for k,r in scores["details"].items() if (k == "bounded") == (group == "bounded")]
        totals = scores[group]
        assert len(rows) == totals["roots"]
        for key in ("observed","accepted","missing","extra"):
            assert sum(len(row[key]) for row in rows) == totals[key]
        for key in ("matched_runs","paths","runs"):
            assert sum(row[key] for row in rows) == totals[key]
        assert totals["exact"] == sum(not row["missing"] and not row["extra"] for row in rows)
        assert tuple(totals[k] for k in ("accepted","missing","extra","exact","matched_runs")) == target

checks = metrics["audit"]["checks"]
counts = metrics["audit"]["counts"]
assert checks["default_equal_roots"] == 17 and checks["identical_raw_edge_invariant"]
assert checks["collapsed_copies_equal_graphs"] == checks["removed_shortcuts_equal_graphs"] == 51
assert not checks["cut_direct_catch_reachable"]
assert checks["bare"] == [["catch","","174"],["normal","",""]]
assert checks["twins"] == [["catch","","183"],["catch","","185"],["normal","",""]]
assert counts["base"]["reachable_nonreturn_lost"] == 19
assert counts["on"]["reachable_nonreturn_lost"] == counts["typed"]["reachable_nonreturn_lost"] == 0
assert counts["on"]["parallel_if_untyped"] == 3
assert (counts["base"]["removed_terminal"],counts["base"]["removed_catch"],
        counts["base"]["removed_finally"]) == (37,13,8)
assert counts["base"]["raw_repeat_pairs"] == 9
assert counts["base"]["same_anchor_to_RET"] == 6
site = metrics["commons_owner"]
assert site["base"] == site["off"] and site["base"]["accepted"] == 2
assert site["on"]["accepted"] == site["on"]["runs"] == 4
assert site["on"]["wrapper_transitions"] == 0 and site["on"]["handler_edges"] == 1
print("Verified 17 fixture roots, 43 Commons roots, 14 builds and both trace differences.")
if (folder/"reexport.json").exists():
    record = json.loads((folder/"reexport.json").read_text())
    for svc in ("cases","cli"):
        assert record[svc]["first"] == metrics[svc]["dot_sha256"]
        assert record[svc]["sorted_lines_sha256"] == metrics[svc]["sorted_lines_sha256"]
    assert record["cases_output"]["base"] == record["cases_output"]["off"]
    observed = {k:metrics[k] for k in ("scores","audit")}
    data = (json.dumps(observed, indent=2, sort_keys=True) + "\n").encode()
    assert hashlib.sha256(data).hexdigest() == record["scores_and_audit_sha256"]
    print("Independent export and MRE replay also recorded.")
