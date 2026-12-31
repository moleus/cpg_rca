"""Standard-library assertions for the saved aggregates or a fresh run."""
import json
from pathlib import Path
import sys


def verify(folder):
    def read(name):
        return json.loads((folder / f"{name}.json").read_text())

    report, times, hashes = map(read, ("metrics", "costs", "hashes"))
    assert report["ordinary_methods"] == 254
    assert (report["structural_edges"], report["alternate_roots"]) == (330, 101)
    assert report["source_alignment"] == {"unique": 804, "receiver_chain": 32}
    assert report["base_visibility"]["lost_in_merge"] == {
        "sites": 121, "internal": 64, "contains_log_site": False}
    assert report["base_visibility"]["lost_in_prune"] == {
        "sites": 6, "internal": 0, "contains_log_site": True}
    assert report["javac_reachable_at_5"] == 591
    assert hashes["sorted_normalized_dot"] == "53638d2184884c9d58e1b6f1f7793e35c1216202aa5c723ae60009df7116bd50"
    assert times["loader"]["native_unique"] == times["loader"]["native_edges"] == 2423
    variants = report["variants"]
    for v, pairs, distinct, heads, relay in [
        ("base", 571, 193, 591, 12), ("ac", 574, 193, 594, 16), ("hybrid", 577, 194, 597, 17)
    ]:
        row = variants[v]
        assert row["project_tests_passed"] == 38
        assert row["roots"] == row["states"] == row["log_probe"]["roots_accepting_empty"] == 43
        assert row["root_fqns_sha256"] == variants["base"]["root_fqns_sha256"]
        assert row["transitions"] == 0 and row["templates"] == 1
        assert row["method_entries"] == pairs and row["distinct_methods"] == distinct
        assert row["reach_delta"] == {"added": 0 if v == "base" else 6, "dropped": 3 if v == "ac" else 0}
        assert row["traversal"]["dfs_matches_cli"] and row["traversal"]["shortest_within_5"] == heads
        assert row["traversal"]["missing_due_to_first_visit"] == 20
        assert row["traversal"]["skipped_sha256"] == variants["base"]["traversal"]["skipped_sha256"]
        assert row["before_compaction_in_cli_owners"]["internal"] == 405
        for scope, total, internal in [("all_methods", 836, 411), ("represented_all_methods", 709, 347),
                                       ("cli_distinct", 664, 341)]:
            s = row[scope]
            assert (s["sites"], s["internal"], s["field_hits"]) == (total, internal, internal)
            assert s["flow_declaration_hits"] == internal - int(v == "ac")
            assert s["flow_non_declaration_pairs"] == (2 if v == "ac" else 0)
            assert s["fixed_incompatible_pairs"] == s["external_with_internal_bodies"] == 0
            assert s["fixed_hits"] == s["fixed_internal"]
        assert row["all_methods"]["virtual_unknown_sites"] == 460
        assert row["cli_distinct"]["virtual_unknown_pairs"] == 254
        witness = row["witness"]
        assert witness["roots_with_site"] == witness["overrides"] == 3
        assert witness["roots_reaching_declaration"] == (0 if v == "ac" else 3)
        assert witness["hit_executions"] == (0 if v == "base" else 2)
        assert witness["candidate_execution_nonmatches"] == (0 if v == "base" else 4)
        assert witness["unwitnessed_candidate_pairs"] == 0
        assert v == "base" or witness["missed_owners"] == ["PosixParser"]
        log = row["log_probe"]
        assert log["flow_has_owner"] and not log["flow_has_site"]
        assert log["empty_accepted"] and not log["event_accepted"]
        assert (log["valid_stderr_lines"], log["invalid_stderr_lines"]) == (0, 1)
        control = report["relay"][v]
        assert (control["method_entries"], control["states"], control["transitions"]) == (relay, 19, 20)
        assert (control["accepted"], control["no_root"]) == (6, 2)
        for alphabet in ("physical", "exact_template"):
            assert row["exact_languages"][alphabet]["equal_roots"] == 43
            assert control["equivalence"][alphabet] == {"equal_roots": 5, "subset_pairs": 15}
        assert len(times[v]) == 2 and len(times[v+"_downstream"]) == 3
        for trial in times[v] + times[v+"_downstream"]:
            assert trial.get("exit", 0) == 0 and min(trial["max_rss_KiB"], trial["elapsed_seconds"]) > 0
    print("Aggregates verified for three variants")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
