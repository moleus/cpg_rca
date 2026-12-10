"""Check call-site evidence, ties, projections, and build comparisons."""

import copy
import json
from pathlib import Path
import sys
import unittest

EXPERIMENT = Path(__file__).resolve().parents[1] / "experiments" / "aggregation-coverage"
sys.path.insert(0, str(EXPERIMENT))
try:
    import call_site_replay as calls
finally:
    sys.path.pop(0)


def site(caller="org/opensearch/search/aggregations/Example#run()V", ordinal=0,
         callee="java/lang/Object#toString()Ljava/lang/String;", source="Example.java", line=12):
    return {"caller": caller, "source": source, "line": line, "ordinal": ordinal,
            "opcode": "INVOKEVIRTUAL", "callee": callee}


def wire(rows, registered=None):
    header = f"callsites\t{len(rows) if registered is None else registered}"
    body = [f"{count}\t{json.dumps(metadata)}" for count, metadata in rows]
    return "\n".join([header, *body, "end", ""])


def spectra(entries):
    catalog, samples = {}, [{}, {}, {}, {}]
    for metadata, counts in entries:
        key = calls.site_id(metadata)
        catalog[key] = metadata
        for sample, count in zip(samples, counts):
            if count:
                sample[key] = count
    return catalog, samples


class SnapshotTests(unittest.TestCase):
    def test_snapshot_preserves_overloads_and_separate_calls_on_same_line(self):
        first = site(ordinal=0)
        second = site(ordinal=1)
        overload = site(caller="org/opensearch/search/aggregations/Example#run(JD)V")
        registered, counts, catalog = calls.parse_snapshot(wire([(1, first), (3, second), (2, overload)], 10))
        self.assertEqual(registered, 10)
        self.assertEqual(len(counts), 3)
        self.assertEqual(counts[calls.site_id(second)], 3)
        self.assertEqual(catalog[calls.site_id(overload)], overload)

    def test_empty_idle_is_valid(self):
        self.assertEqual(calls.parse_snapshot("callsites\t200\nend\n"), (200, {}, {}))

    def test_rejects_missing_end_errors_duplicate_sites_and_bad_counts(self):
        cases = [wire([(1, site())]).replace("end\n", ""),
                 "callsites\t100\nerror\tCapacity exceeded\nend\n",
                 wire([(1, site()), (2, site())]),
                 wire([(-1, site())]), wire([(0, site())]), wire([(1, site())], 0),
                 wire([(1, {**site(), "ordinal": True})]),
                 wire([(1, {**site(), "opcode": "UNKNOWN"})]),
                 wire([(1, {**site(), "source": "../Example.java"})])]
        for raw in cases:
            with self.subTest(raw=raw), self.assertRaises((ValueError, TypeError)):
                calls.parse_snapshot(raw)

    def test_indy_has_bootstrap_metadata_and_is_not_a_runtime_target(self):
        metadata = {**site(callee="<dynamic>#run()Ljava/lang/Runnable;"),
                    "opcode": "INVOKEDYNAMIC", "bootstrap": "java/lang/invoke/LambdaMetafactory#metafactory()V"}
        _, _, catalog = calls.parse_snapshot(wire([(3, metadata)]))
        self.assertEqual(catalog[calls.site_id(metadata)]["callee"], "<dynamic>#run()Ljava/lang/Runnable;")
        del metadata["bootstrap"]
        with self.assertRaises(ValueError):
            calls.parse_snapshot(wire([(3, metadata)]))

    def test_same_site_cannot_change_target_within_one_build(self):
        metadata = site()
        catalog = {calls.site_id(metadata): metadata}
        with self.assertRaises(ValueError):
            calls.merge_catalog(catalog, {calls.site_id(metadata): {**metadata, "callee": "java/lang/Object#hashCode()I"}})


class BlindScoreTests(unittest.TestCase):
    def test_processor_can_change_in_patch_and_still_have_no_blind_interaction(self):
        processor = site(caller=calls.MECHANISM[0], source="BucketCollectorProcessor.java")
        catalog, samples = spectra([(processor, [1, 3, 1, 3])])
        report = calls.summarize(samples, catalog, {})
        for formula in ("absolute", "ratios"):
            evaluated = report["evaluation_only"][formula]["callers"][calls.MECHANISM[0]]
            self.assertTrue(evaluated["observed"])
            self.assertEqual(evaluated["score"], "0")
            self.assertIsNone(evaluated["rank"])
        fixed_catalog, fixed_samples = spectra([(processor, [1, 2, 1, 2])])
        self.assertEqual(calls.score_round(fixed_samples, fixed_catalog)["ratios"]["sites"][calls.site_id(processor)], 0)

    def test_sites_distinguish_paths_when_total_entries_stay_equal(self):
        first, second = site(ordinal=0), site(ordinal=1)
        catalog, samples = spectra([(first, [1, 0, 1, 1]), (second, [0, 1, 0, 0])])
        self.assertEqual([sum(sample.values()) for sample in samples], [1, 1, 1, 1])
        scored = calls.score_round(samples, catalog)
        self.assertEqual(set(scored["absolute"]["sites"].values()), {1})
        self.assertEqual(set(scored["ratios"]["sites"].values()), {1})
        # A caller projection takes a maximum. It does not reward a method for more sites.
        self.assertEqual(scored["absolute"]["callers"], {first["caller"]: 1})

    def test_score_does_not_depend_on_gold_names(self):
        known = site(caller=calls.MECHANISM[0], source="BucketCollectorProcessor.java")
        unknown = site(caller="org/opensearch/search/aggregations/Other#step()V", source="Other.java")
        known_catalog, known_samples = spectra([(known, [1, 2, 0, 0])])
        other_catalog, other_samples = spectra([(unknown, [1, 2, 0, 0])])
        for formula in ("absolute", "ratios"):
            left = calls.score_round(known_samples, known_catalog)[formula]["sites"]
            right = calls.score_round(other_samples, other_catalog)[formula]["sites"]
            self.assertEqual(list(left.values()), list(right.values()))

    def test_top_ten_contains_full_tie_and_zero_has_no_rank(self):
        scores = {"first": 3, **{f"tie-{i}": 2 for i in range(12)}, "zero": 0}
        result = calls.table(scores)
        self.assertEqual(result["candidates"], 14)
        self.assertEqual(result["positive_candidates"], 13)
        self.assertEqual(len(result["top"]), 13)
        self.assertEqual(result["top"][-1]["rank"], [2, 13])
        self.assertEqual(calls.evaluate(scores, ["zero", "missing"]), {
            "zero": {"observed": True, "score": "0", "rank": None},
            "missing": {"observed": False, "score": None, "rank": None},
        })
        self.assertEqual(calls.table({})["top"], [])
        self.assertEqual(len(calls.table({"one": 1})["top"]), 1)

    def test_file_projection_uses_sourcefile_for_inner_classes(self):
        inner = site(caller="org/opensearch/search/aggregations/Example$1#run()V")
        no_source = site(caller="org/opensearch/search/aggregations/Hidden#run()V", source=None)
        catalog, samples = spectra([(inner, [1, 2, 0, 0]), (no_source, [1, 3, 0, 0])])
        result = calls.summarize(samples, catalog, {})
        files = result["rankings"]["absolute"]["files"]
        self.assertEqual(files["candidates"], 1)
        self.assertEqual(files["scores"], {"org/opensearch/search/aggregations/Example.java": "1"})
        self.assertEqual(result["observed_sites_without_source_file"], 1)

    def test_idle_overlap_is_reported_and_clean_scores_are_separate(self):
        active = site()
        catalog, samples = spectra([(active, [0, 1, 0, 0])])
        result = calls.summarize(samples, catalog, {calls.site_id(active): 2})
        self.assertEqual(result["rankings"]["ratios"]["sites"]["positive_candidates"], 1)
        self.assertEqual(result["idle_overlap_sites"], [calls.site_id(active)])
        self.assertEqual(result["idle_removed_rankings"]["ratios"]["sites"]["candidates"], 0)

    def test_rejects_missing_metadata_wrong_variant_count_and_negative_counts(self):
        catalog, samples = spectra([(site(), [1, 1, 1, 1])])
        with self.assertRaises(ValueError):
            calls.score_round(samples[:3], catalog)
        with self.assertRaises(ValueError):
            calls.score_round(samples, {})
        samples[0][calls.site_id(site())] = -1
        with self.assertRaises(ValueError):
            calls.score_round(samples, catalog)


class ComparisonTests(unittest.TestCase):
    def report(self, variant, entries):
        catalog, samples = spectra(entries)
        return {"variant": variant, "server_jar_sha256": variant,
                "fixture": {"version": "2.14.0", "docker_image": "same-image",
                            "tests": [{"query": {"variant": i}} for i in range(4)]},
                "catalog": catalog, "raw": [{"order": [0, 1, 2, 3], "queries": samples,
                                             "idle": {}, "registered_callsites": [100] * 4}]}

    def test_comparison_does_not_match_ordinals_or_lines_across_builds(self):
        old_site = site(caller=calls.MECHANISM[0], ordinal=5, line=80)
        new_site = site(caller=calls.MECHANISM[0], ordinal=3, line=78)
        suspect = self.report("suspect", [(old_site, [1, 3, 1, 3])])
        fixed = self.report("fixed", [(new_site, [1, 2, 1, 2])])
        result = calls.compare(suspect, fixed)
        changed = result["rounds"][0]["changed_edges"]
        self.assertEqual(len(changed), 1)
        self.assertEqual(changed[0]["suspect"], [1, 3, 1, 3])
        self.assertEqual(changed[0]["fixed"], [1, 2, 1, 2])
        self.assertNotEqual(changed[0]["suspect_sites"], changed[0]["fixed_sites"])

    def test_declared_target_change_is_a_removed_and_added_edge(self):
        old_site = site(callee="example/Old#postCollection()V")
        new_site = site(callee="example/New#postCollection()V")
        result = calls.compare(self.report("suspect", [(old_site, [1, 3, 1, 3])]),
                               self.report("fixed", [(new_site, [1, 2, 1, 2])]))
        changed = result["rounds"][0]["changed_edges"]
        self.assertEqual(len(changed), 2)
        by_target = {row["declared_callee"]: row for row in changed}
        self.assertEqual(by_target["example/Old#postCollection()V"]["fixed"], [0] * 4)
        self.assertEqual(by_target["example/New#postCollection()V"]["suspect"], [0] * 4)

    def test_comparison_rejects_different_workloads_and_images(self):
        suspect = self.report("suspect", [(site(), [1, 3, 1, 3])])
        fixed = self.report("fixed", [(site(), [1, 2, 1, 2])])
        for field in ("docker_image", "tests"):
            broken = copy.deepcopy(fixed)
            broken["fixture"][field] = "different" if field == "docker_image" else [{"query": {}}] * 4
            with self.subTest(field=field), self.assertRaises(ValueError):
                calls.compare(suspect, broken)

    def test_reanalysis_uses_raw_counts_not_stored_scores(self):
        original = self.report("suspect", [(site(), [1, 3, 1, 3])])
        original["rounds"] = [{"invented_score": 100}]
        rebuilt = calls.analyze(original)
        self.assertEqual(rebuilt["rounds"][0]["rankings"]["absolute"]["sites"]["positive_candidates"], 0)
        self.assertNotIn("invented_score", rebuilt["rounds"][0])


if __name__ == "__main__":
    unittest.main()
