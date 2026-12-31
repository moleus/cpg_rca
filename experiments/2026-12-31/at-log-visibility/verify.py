"""Small checks of the public aggregate files, no runtime dependencies."""
from pathlib import Path
import json
import sys

folder = Path(sys.argv[1])
data = json.loads((folder/"metrics.json").read_text())
cost = json.loads((folder/"costs.json").read_text())
for m in ("base", "off", "flow", "on"):
    active = m in ("flow","on")
    release, probe = data[m]["commons"], data[m]["probe"]
    assert release["roots"] == 43 and release["project_tests"] == 38
    assert release["changed_languages"] == (["getOptionObject"] if active else [])
    assert release["equal_languages"] == 43-int(active)
    assert release["added_root_events"] == release["visible_sites"] == int(active)
    assert release["dropped_root_events"] == 0
    assert probe["accepted"] == (8 if active else 6)
    assert probe["changed_languages"] == (["direct","wrapper"] if active else [])
    assert probe["added_root_events"] == 2*int(active) and probe["dropped_root_events"] == 0
    assert cost[m]["exit"] == 0 and min(cost[m]["elapsed_seconds"],cost[m]["max_rss_KiB"])>0
    if m != "off":
        assert release["repeat_identical_files"] == 88
        t = data["stages"][m]
        assert t["pre_merge"]["reachable"] and not t["pre_merge"]["labeled"]
        assert t["after_merge"]["present"] and t["after_merge"]["reachable"] == active
        assert t["after_prune"]["present"] == active
        assert t["before_serialization"] == t["after_serialization"] == int(active)
        assert t["root_only_transitions"] == 0 and t["owner_as_root_transitions"] == int(active)
        assert not active or t["without_exception_edge"] == 0
    r = data["runtime"][m]
    assert r["trie_hits"] == r["completed"] == (2 if m == "on" else 0)
    assert r["runtime_catalog_loaded"] == active
    if active:
        assert r["supplied_wrong_ids"] == 0 and r["supplied_correct_ids"] == 2
        assert r["negative_cases"] == 7
        assert r["negative_default"]  # known ambiguity, do not claim precision
assert data["base"]["commons"]["json_sha256"] == data["off"]["commons"]["json_sha256"]
assert data["depth_zero_wrapper_transitions"] == 0
print("Verified 43 release roots, 6 fixture roots and two runtime observations.")
