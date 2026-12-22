# Prospective test of distant method localization

Publish this plan, the [43 project heads](twentieth.json), [family table](results/reserve20.csv), [scorer](atlas/twentieth_policy.py) and [input hashes](results/twentieth-lock.sha256) before opening these tickets. Earlier project selection used project names and public references only. The [historical study](distance-results.md) motivated a priority for distant methods. The [peer study](recurrent-results.md) adds no part to this rule. Freeze the scoring comparison even if the historical gain fails to transfer.

## Sample and primary decision

* Use all 43 pinned repositories, including all 31 provisionally separate families. Report the other 12 separately. Record every project even if no link survives. Enumerate fixed Jira bugs and link using the same [pre-fix conditions](nineteenth-inputs.md) on chronology, unique references and existing production Java files. Count verified historical-key recoveries separately. Preserve all absent links, zero targets, changes to other languages and acquisition failures.
* Screen against 5,032 linked earlier cases including all five historical-key recoveries, both peer tables, the archives, shared commits, renamed projects, matching log evidence and pre-fix blobs. Exclude new overlap from independent claims. Show both the originally separate group and the audited group, including sensitivity to removing within-project repeats. Hash the issue fields, manifests and observations. Never include report text or third-party source files in the release.
* Attribute edits to the [innermost affected declarations](enclosing-sensitivity.md). Keep a count of the enclosing-only labels and the old-rule sensitivity. Retain the intake 19 definition of clean strict remote with no edited method in recognized frames, using direct labels for both the masks and evaluation. The primary panel is its **difficult subset** in audited separate projects. Use the nearest positive all-view deep_bothcall distance to any edited declaration. Include cases at three or more steps and those with no such path. Report the two groups separately. Preserve the broader strict remote panel and the full linked sample as secondary denominators. A positive reach through a data edge does not remove a case. Never condition inclusion on retrieval or rank.
* The single primary metric is report-level recall of any direct edited method at worst tied rank at most ten, using **distant** against **registered**. Require at least ceil(4N/5) hits. An empty panel has no estimate. Keep prediction failures as misses. If graph failure prevents classification, include that otherwise eligible report in the conservative denominator as a miss and report the incomplete audit. Separate a sample threshold from evidence of generalization. Show paired gains and losses by repository, and identify concentrations and behavior-altering edits. An unreviewed patch hit cannot establish causation.

## Prediction and checks

1. Build one complete source inventory per pinned parent. Audit non-Java paths, symbolic links, referenced submodules, native syntax coverage and failures separately. Verify all regular Java blobs and parse every module, test, example and generated file. No file or method budget. Build both prior and all views. Reconcile parsed paths, declaration IDs, binding, unresolved calls, local variables, parameters, instance and static fields, reads, writes, graph edges, log and frame roots, unmatched candidates, target mapping, actual path reachability, and pruning losses. The persistence of every candidate is mandatory for the rank comparison. Keep legacy filtering diagnostic. Distinguish a missing edge from a proven impossibility.
2. Use the registered order of [intake 19](whole/predict19.py), identical fixed weights and observed inputs. No issue identifiers, descriptions outside the allowed observations, patch evidence, group labels, peer evidence or edit roles enter the score. For each pre-fix graph recover the signed deep_bothcall and deep_receiver vectors from the all-view stream with [recover](atlas/distance_replay.py). Verify its digest, method count, roles, order and all per-method receiver distances. Only graph method IDs in production with all_role zero and deep_bothcall either absent or at least three receive priority. Score each candidate as the negative worst tied registered rank plus the pool size if it has priority. Retain all other candidates including unmatched rows. No change to order within each tier. Rank every case without consulting the difficulty mask.
3. Publish input receipts, then separate prediction receipts for both orders with complete candidate and score digests before evaluating any edits. Reproduce both orders and verify the fetched public receipt commit before joining labels. Report the registered comparison even if a diagnostic performs better. Review causes, edited ownership, data paths and missing links only after scoring. If graph or acquisition work stops early, preserve completed checkpoints and acknowledge the limits.

## Preflight and prior ledger

Use the [previous 70-row combined acquisition](nineteenth-acquisition.md#replay) directory as COMBINED. W holds the versioned input mirrors, peer projections and the preceding ledger. Use fresh output names. The current row readers are staged separately from the historical versions.

```sh
set -eo pipefail
A=$PWD
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
shasum -a 256 -c results/twentieth-lock.sha256
cmp twentieth.json results/reserve20.json
ARCHIVE_INPUTS="$W" prove atlas/reserve20.t atlas/twentieth_inputs.t
perl atlas/stage_twentieth.pl "$W/reader20"
(
    cd "$COMBINED"
    perl -I"$A/atlas" "$W/reader19/check_inputs.pl" --reuse "$W/nineteenth-history.csv" --extend "$W/twentieth-history.csv" "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" nineteenth | cmp - results/nineteenth-overlap.csv
)
echo "971ffb97238ec3ff3bb2ca8dbb8aac8fd3e5807bdd0deaa94fc3e56b25afd654  $W/twentieth-history.csv" | shasum -a 256 -c -
PYTHONPATH="$PWD:$PWD/whole" python3 -Bm unittest atlas.test_edit_owners atlas.test_distance_rank atlas.test_twentieth_policy
```

Apply the [acquisition replay](nineteenth-acquisition.md#replay) to twentieth with the new reader directory. Use its project_keys, link_metadata, linked_trees, excluded_changes and renamed_projects adapters in addition to the three earlier readers. Validate submodule pins from the current trees. Never reuse a previous manifest or key map as a current observation.
