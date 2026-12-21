"""Recompute the evidence contrasts from the published reports without opening sources."""

import unittest
from collections import Counter
from fractions import Fraction
from itertools import combinations, product

import numpy as np
from fifteenth_verify import BASE, keyed
from seventeenth_comparisons import chance

ROOT = BASE / "seventeenth"
CUTS = ("first", "short", "no_stack", "no_log")
ENDPOINTS = ("any_root", "values_targets", "receiver_targets", "bothcall_targets",
             "call_zero", "call_inclusive", "hit")


class Evidence(unittest.TestCase):
    def test_permutation(self):
        for n in range(1, 11):
            for m, k in product(range(n + 1), repeat=2):
                picks = list(combinations(range(n), k))
                hits = sum(any(x < m for x in t) for t in picks)
                self.assertEqual(chance(n, m, k), Fraction(hits, len(picks)))

    def test_pooled_observations(self):
        summary = keyed(ROOT / "joint.csv", "group", "view")
        archive = {}
        for wave in ("fourteenth", "fifteenth", "sixteenth", "seventeenth"):
            obs = keyed(BASE / wave / "observations.csv")
            overlap = keyed(BASE.parents[1] / "results" / (wave + "-overlap.csv"))
            for k, r in obs.items():
                repeat = any(v for a, v in overlap[k].items() if a not in ("issue", "repo", "blobs"))
                self.assertNotIn(k, archive)
                archive[k] = (r, wave, repeat)
        self.assertEqual(len(archive), 665)
        for (group, view), ref in summary.items():
            a, b = {"first": ("first", "frames1"), "short": ("limit128", "frames5")}[view]
            stats = Counter()
            affected = set()
            repos = set()
            for r, wave, repeat in archive.values():
                if group not in (wave, "pooled") and (group != "no_repeat" or repeat):
                    continue
                old = bool(int(r["anchors"]) or int(r["stack"]))
                new = bool(int(r[a]) or int(r[b]))
                repos.add(r["repo"])
                stats[old, new] += 1
                if old != new:
                    affected.add(r["repo"])
            self.assertEqual(sum(stats.values()), int(ref["reports"]))
            self.assertEqual(len(repos), int(ref["repos"]))
            self.assertEqual(stats[1, 1] + stats[1, 0], int(ref["before"]))
            self.assertEqual(stats[1, 1] + stats[0, 1], int(ref["after"]))
            self.assertEqual(stats[0, 1], 0)
            self.assertEqual(stats[1, 0], int(ref["lost"]))
            self.assertEqual(len(affected), int(ref["negative"]))
            self.assertEqual(2 ** (1 - len(affected)), float(ref["p_project"]))

    def test_recognition(self):
        obs = keyed(ROOT / "observations.csv")
        rows = keyed(ROOT / "recognition.csv", "issue", "limit")
        self.assertEqual(set(rows), set(product(obs, ("64", "128", "512"))))
        for (k, n), r in rows.items():
            self.assertEqual(r["lines"], obs[k]["recognized"])
            self.assertEqual(r["baseline"], obs[k]["anchors"])
            self.assertEqual(r["prefix"], obs[k]["limit" + n])
            counts = {c: int(v) for c, v in r.items() if c not in ("repo", "issue")}
            self.assertLessEqual(counts["accepted"], counts["lines"])
            self.assertLessEqual(counts["kept"], counts["baseline"])
            self.assertEqual(counts["suffix_original"], counts["baseline"] - counts["suffix_lost"])
            self.assertEqual(counts["restored"] - counts["sacrificed"],
                             counts["prefix_lost"] - counts["suffix_lost"])
            for view in ("prefix", "suffix"):
                self.assertEqual(counts[view] - counts["baseline"],
                                 counts[view + "_new"] - counts[view + "_lost"])

    def test_relabelled_ranks(self):
        official = keyed(ROOT / "evaluation/cases.csv")
        peer = keyed(BASE.parents[1] / "results/seventeenth-reviewed.csv", "issue", "view")
        roles = keyed(BASE.parents[1] / "results/seventeenth-roles.csv", "issue", "id")
        edits = keyed(ROOT / "sensitivity/edits.csv", "issue", "id")
        cases = keyed(ROOT / "sensitivity/cases.csv", "issue", "view")
        totals = {v: r for (v,), r in keyed(ROOT / "sensitivity/summary.csv", "view").items()}
        self.assertEqual(set(edits), set(roles))
        self.assertEqual(set(cases), set(peer))
        self.assertEqual(set(totals), {"any", "substantive", "remote"})
        for view, total in totals.items():
            n_labels = n_cases = 0
            counts = Counter()
            for k, row in official.items():
                scores = []
                for key, r in edits.items():
                    if key[0] != k:
                        continue
                    self.assertEqual(r["role"], roles[key]["role"])
                    if view == "remote" and r["role"] != "behavior":
                        continue
                    if view == "substantive" and r["role"] in ("format", "unrelated"):
                        continue
                    scores.append(r)
                ref = cases[k, view]
                self.assertEqual(len(scores), int(ref["labels"]))
                self.assertEqual(ref["initialized"], peer[k, view]["prior"])
                n_labels += len(scores)
                n_cases += bool(scores)
                for name in ("initialized", "fusion", "registered", "field", "dispatch", "clause", "union"):
                    pos = min((int(r[name]) for r in scores), default=None)
                    self.assertEqual(ref[name], str(pos) if pos else "")
                    if view == "any":
                        self.assertEqual(ref[name], row[name])
                    counts[name] += int(pos is not None and 1 <= pos <= 10)
            self.assertEqual(int(total["reports"]), 10)
            self.assertEqual((n_labels, n_cases), (int(total["labels"]), int(total["with_labels"])))
            for name, value in counts.items():
                self.assertEqual(value, int(total[name]))

    def test_edit_coverage(self):
        eligibility = keyed(ROOT / "eligibility.csv")
        spans = keyed(ROOT / "followup/spans.csv")
        self.assertEqual(spans.keys(), eligibility.keys())
        self.assertEqual(len(spans), 81)
        for k, r in spans.items():
            n = int(eligibility[k]["gold"])
            self.assertEqual(n, int(r["edit_keys"]))
            self.assertEqual(n - int(r["key_only"]), int(r["touched_spans"]) - int(r["span_only"]))
            self.assertLessEqual(int(r["bodyless"]), int(r["span_only"]))
            self.assertLessEqual(int(r["hunks_in_key"]), int(r["hunks_in_span"]))
            self.assertLessEqual(int(r["hunks_in_span"]), int(r["hunks"]))
        paths = keyed(ROOT / "variable-census/paths.csv", "issue", "method", "view", "mode")
        contacts = keyed(ROOT / "followup/locations.csv", "issue", "method", "view", "mode")
        self.assertEqual(len(paths), 260 * 4)
        self.assertEqual(paths.keys(), contacts.keys())

    def test_roots_and_reuse(self):
        inputs = keyed(ROOT / "observations.csv")
        raw = keyed(BASE.parents[1] / "results/seventeenth-observations.csv")
        cases = keyed(ROOT / "excerpt/cases.csv", "issue", "view")
        audit = keyed(ROOT / "all-audit.csv")
        graphs = keyed(ROOT / "graphs.csv", "issue", "view")
        self.assertEqual(set(cases), set(product(inputs, ("all", *CUTS))))
        self.assertEqual(len(cases), 405)
        for k, obs in inputs.items():
            self.assertEqual(obs["recognized"], raw[k]["lines"])
            self.assertEqual(cases[k, "all"]["stream"], graphs[k, "all"]["sha256"])
            for col in ("values_targets", "receiver_targets", "bothcall_targets", "supplied"):
                self.assertEqual(cases[k, "all"][col], audit[k][col])
            for view, a, b in [("all", "anchors", "stack"), ("first", "first", "frames1"),
                               ("short", "limit128", "frames5"), ("no_log", None, "stack"),
                               ("no_stack", "anchors", None)]:
                r = cases[k, view]
                self.assertEqual(r["anchors"], obs[a] if a else "0")
                self.assertEqual(r["stack"], obs[b] if b else "0")
                self.assertEqual(bool(int(r["any_root"])), int(r["anchors"]) + int(r["stack"]) > 0)
                self.assertEqual(bool(int(r["hit"])), 1 <= int(r["supplied"]) <= 10)
                self.assertEqual(int(r["call_inclusive"]), int(r["bothcall_targets"]) + int(r["call_zero"]))
                self.assertLessEqual(int(r["call_inclusive"]), int(audit[k]["declared_targets"]))
                self.assertLessEqual(int(r["from_absent"]) + int(r["from_zero"]), int(r["bothcall_targets"]))
                for field in r.keys() - {"view"}:
                    self.assertEqual(r[field], cases[k, r["projection"]][field])

    def test_paired_statistics(self):
        cases = keyed(ROOT / "excerpt/cases.csv", "issue", "view")
        groups = keyed(ROOT / "excerpt/paired.csv", "group", "view", "endpoint")
        repos = {r["repo"] for r in cases.values()}
        self.assertEqual(len(repos), 4)
        labels = ["intake"] + ["without_" + repo for repo in repos]
        self.assertEqual(set(groups), set(product(labels, CUTS, ENDPOINTS)))
        for (group, view, endpoint), r in groups.items():
            sizes, effects, changes = Counter(), Counter(), Counter()
            for (k, v), x in cases.items():
                if v != view or group == "without_" + x["repo"]:
                    continue
                a = int(cases[k, "all"][endpoint]) > 0
                b = int(x[endpoint]) > 0
                changes[a, b] += 1
                sizes[x["repo"]] += 1
                effects[x["repo"]] += b - a
            self.assertEqual((sum(sizes.values()), len(sizes)), (int(r["n"]), int(r["repos"])))
            self.assertEqual((changes[0, 1], changes[1, 0]), (int(r["gain"]), int(r["loss"])))
            self.assertEqual(changes[1, 0] + changes[1, 1], int(r["before"]))
            self.assertEqual(changes[0, 1] + changes[1, 1], int(r["after"]))
            d = sum(effects.values())
            self.assertEqual(round(100 * d / sum(sizes.values()), 3), float(r["delta_pp"]))
            p = sum(abs(sum(s * v for s, v in zip(signs, effects.values()))) >= abs(d)
                    for signs in product([-1, 1], repeat=len(effects))) / 2**len(effects)
            self.assertEqual(p, float(r["p_project"]))
            # Compute the same block resamples by multiplicities.
            keys = sorted(sizes)
            ids = np.random.default_rng(20261221).integers(len(keys), size=(20000, len(keys)))
            weights = np.array([(ids == i).sum(axis=1) for i in range(len(keys))])
            values = np.array([effects[k] for k in keys]) @ weights
            totals = np.array([sizes[k] for k in keys]) @ weights
            limits = np.round(np.quantile(100 * values / totals, [.025, .975]), 3)
            self.assertEqual(tuple(limits), (float(r["lo_pp"]), float(r["hi_pp"])))


if __name__ == "__main__":
    unittest.main()
