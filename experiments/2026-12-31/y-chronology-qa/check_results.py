"""Offline cross-checks for the aggregate-only distribution. Does not verify source data."""
import json
from pathlib import Path
from math import comb

from audit import check


def verify(metrics):
    j, n = metrics["J"], metrics["N"]
    for result in (j, n):
        check(sum(result["projects"].values()) == result["rows"], "project totals")
    check(j["rows"] == metrics["J_history"]["joined"] == j["unambiguous_pair_joins"],
          "J chronology")
    check(j["edited"] == metrics["J_history"]["different_at_read"], "J edits")
    check(j["discordant_50"] == 0 and
          all(v["50"] + j["shared_misses_50"] == j["rows"] for v in j["hits"].values()),
          "J main endpoint")
    gains = metrics["J_gains"]
    check(j["hits"]["CF_anchor_cap"]["10"] - j["hits"]["BM25"]["10"]
          == gains["cases"] == gains["target_named_at_open"], "J top ten")
    check(not metrics["J_proposal_control"]["release_method_eligible"], "control")
    check((n["tail"]+1)/(n["draws"]+1) == n["p"], "N null")
    case = metrics["N_conditional_sample"]
    check(case["earlier_method_bytes"] == case["edited_methods"], "N target match")
    check(case["public_commit_and_methods"] <= case["exact_pre_open_pr_base"] <= case["cases"],
          "pre-open evidence")
    for key, counts in metrics["evidence_totals"].items():
        check(min(counts.values()) >= 0 and sum(counts.values()) == metrics[key[0]]["rows"],
              "evidence accounting")
    overlap = metrics["opening_overlap"]
    check(j["rows"] + case["cases"] == overlap["reports"], "overlap denominator")
    within = sum(comb(count, 2) for count in j["projects"].values())
    # For N there are at most two projects in the sample.
    unknown_within = comb(overlap["reports"], 2) - within - overlap["cross_project_pairs"]
    check(unknown_within in {comb(a, 2)+comb(case["cases"]-a, 2) for a in range(case["cases"]+1)},
          "overlap denominator impossible")
    check(0 <= overlap["cross_project_identical"] <= overlap["cross_project_pairs"], "overlap")


if __name__ == "__main__":
    verify(json.loads(Path(__file__).with_name("metrics.json").read_bytes()))
    print("Aggregate consistency checks passed")
