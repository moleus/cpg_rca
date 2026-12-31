"""Standard-library consistency checks for the released aggregates."""
from collections import Counter
import json
from pathlib import Path

p = Path(__file__).parent
x = json.loads((p / "metrics.json").read_bytes())
repeat = json.loads((p / "repeat.json").read_bytes())
seals = json.loads((p / "seals.json").read_bytes())
assert all(x[key] == expected for key, expected in seals.items())
opportunity = json.loads((p / "opportunity.json").read_bytes())
flow = sum(map(Counter, x["flow"].values()), Counter())
all_rows = x["pooled"]["all"]
projects = [item for item in x["projects"].values() if item["reports"]]
assert len(projects) <= repeat["snapshots"] <= x["snapshots"]
assert repeat["same_graph"] <= repeat["snapshots"]
assert repeat["same_prediction"] <= repeat["queries"]
assert flow["selected"] == x["reports_ranked"] + flow["under_50"]
assert flow["eligible"] == all_rows["reports"] == sum(g["reports"] for g in projects)
assert all_rows["targets"] == sum(g["targets"] for g in projects)
assert all_rows["reports"] <= x["reports_ranked"] <= flow["opened"]
for p_name, f in x["flow"].items():
    assert sum(f.values()) == 2 * f["opened"] + f["selected"]
    assert f.get("eligible", 0) == x["projects"][p_name]["reports"]
for g in projects + list(x["pooled"].values()):
    n = g["reports"]
    if not n:
        continue
    base = g["arms"]["text"]
    assert g["text49_hits"] <= base["hits"] <= n
    for name, a in g["arms"].items():
        assert a["hits"] - base["hits"] == a["gains"] - a["losses"]
        assert a["targets"] - base["targets"] == a["added_targets"] - a["lost_targets"]
        assert a["new_unlabelled"] + a["added_targets"] == a["new_slots"]
        assert a["hits"] <= a["targets"] <= g["targets"]
        if name != "exact_first":
            assert g["text49_hits"] <= a["hits"] <= n
            assert a["swapped_cases"] == a["new_slots"] <= n
            if name != "text":
                assert a["gains"] <= a["misses_with_reachable_target"] <= n - base["hits"]
                assert a["losses"] <= base["hits"] - g["text49_hits"]
        if "paired_95_pp" in a:
            lo, hi = a["paired_95_pp"]
            assert lo <= a["delta_pp"] <= hi
    for other, pair in g["joern_vs"].items():
        assert pair["hits"] - g["arms"][other]["hits"] == pair["gains"] - pair["losses"]
for name, a in all_rows["arms"].items():
    for field in ("hits", "gains", "losses", "added_targets", "lost_targets", "swapped_cases"):
        assert a[field] == sum(g["arms"][name][field] for g in projects)
assert all_rows["reports"] - all_rows["arms"]["text"]["hits"] == opportunity["misses"]
for a, bins in opportunity["first_target_in_offer_order"].items():
    assert sum(bins.values()) == opportunity["misses"]
    assert bins.get("1", 0) == all_rows["arms"][a]["gains"]
    reached = sum(v for k, v in bins.items() if k not in {"unreachable", "no_neighbor"})
    assert reached == all_rows["arms"][a]["misses_with_reachable_target"]
print(f"Verified {flow['opened']} openings, {flow['selected']} selected, "
      f"{flow['eligible']} eligible in {len(projects)} projects.")
