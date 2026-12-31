"""Portable checks on the small saved reports. No raw program artifacts required."""
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
metrics = json.loads((root/"metrics.json").read_text())
costs = json.loads((root/"costs.json").read_text())
assert not sys.flags.optimize
assert set(metrics) == set(costs) == {"cli", "dev", "hold"}
for group, report in metrics.items():
    expected = {"cli": [2, 0, 7, 0], "dev": [12, 2, 16, 0], "hold": [16, 3, 20, 3]}[group]
    release = group == "cli"
    for mode in ("base", "on", "off", "typed"):
        data, cost = report[mode], costs[group][mode]
        assert cost["build"]["exit"] == 0
        assert len(cost["cli"]) == 3 and len(cost["match_us_per_message"]) == 5
        assert data["input_csv_sha256"] == report["on"]["input_csv_sha256"]
        if release:
            assert data["tests_passed"] == 38
        for key in ("candidate", "completed"):
            scores = data[key]
            if scores is None:
                assert release and mode == "base" and key == "completed"
                continue
            assert len(scores["assignment_sha256"]) == 64
            for name, n in zip(("single", "tie", "negative", "confounder"), expected):
                if not n:
                    assert name not in scores
                    continue
                x = scores[name]
                assert x["n"] == n and 0 <= x["empty"] <= n
                if name in {"negative", "confounder"}:
                    assert n-x["empty"] == x["fp"] == len(x["hits"])
                else:
                    assert 0 <= x["exact"] <= n-x["empty"]
                    assert x["empty"] <= len(x["missed"]) <= n
        if data["completed"]:
            assert len(data["output_sha256"]) == 64
    assert {k:v for k,v in report["on"].items() if k != "same_files_on_repeat"} == report["off"]
    assert report["on"]["same_files_on_repeat"] == report["typed"]["same_files_on_repeat"]
    assert report["catalog_checks"]["unchanged_off"] == report["catalog_checks"]["unchanged_typed"]+1
    typed = report["typed"]
    if release:
        assert report["base"]["completed"] is None and report["same_at_reference"]
        harness = report["at_harness_typed"]
        assert harness["completed"] == harness["strict_completed"] == harness["trie_hits"] == 2
        assert harness["negative_cases"] == 7 and harness["negative_default"] == harness["negative_strict"] == harness["negative_trie"] == []
        assert harness["supplied_correct_ids"] == 2 and harness["supplied_wrong_ids"] == 0
        assert report["on"]["completed"]["negative"]["fp"] == 4
        assert report["on"]["candidate"]["negative"]["fp"] == 2
        assert report["on"]["completed"]["single"]["exact"] == 2
        assert typed["checks"] == {"correct_id": 2, "wrong_id": 0, "threshold_1_fp": 0,
                                  "threshold_0_fp": 0, "old_trie_accepted": 0, "missing_trie_accepted": 0}
        assert typed["completed"]["single"]["exact"] == 2
        assert typed["completed"]["negative"]["fp"] == 0
    else:
        assert typed["candidate"]["tie"]["exact"] == expected[1]
        assert typed["completed"]["tie"]["empty"] == expected[1]
        assert typed["checks"]["explicit_duplicate_ids"] == expected[1]
    print(group, "exact", typed["completed"]["single"]["exact"],
          "fp", typed["completed"]["negative"]["fp"],
          "other senders", typed["completed"].get("confounder", {}).get("fp", 0))
