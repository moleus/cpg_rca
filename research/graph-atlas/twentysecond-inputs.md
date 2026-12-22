# Prospective test of symptom frequency on new projects

## Decision before collection

Use all [30 pinned heads](twentysecond.json) in the [registry](results/reserve22.csv). Fourteen are provisionally separate. Only names, public project keys and Git reference metadata were used to select them. Publish the decision and its lock before reading report fields. Do not select by yield. Recover every supportable nested revision as a separate graph tied to its host path. A missing tree, source, graph, label or rank is an explicit coverage failure. Neither rank nor availability of a signal is an eligibility test.

Follow the [previous decision](twentyfirst-inputs.md) on chronology, logging, direct ownership, overlap and evaluation. Compare commits to the 5,249 earlier cases and the peer and archive ledgers. Verify aliases, roots, shared revisions, content and changed pre-fix blobs. Exclude related and overlapping projects from independent claims. Show repeats, aliases, projects without eligible cases and a sensitivity excluding all Commons components. The primary panel uses clean strict remote cases on audited separate projects without an edited frame. Its minimum positive mixed call distance to a direct edit is at least three, or no edit is reached. Report unreachable and distant cases separately. Carry ambiguous eligibility from missing outputs into a conservative sensitivity as failures. Count all regular Java paths in each parent regardless of source location. Check declarations, expressions, bindings by variable kind, use and field links, mapping, retrieval, constrained retrieval, full pool, depth and ranking separately.

The single primary comparison is **common against distant**, with registered reported alongside. A report hits when at least one directly edited method has worst tied rank at most ten. The target requires at least ceil(4N/5) hits. An empty panel has no score. Show denominators, gains, losses and projects. Inspect the behavioral relevance of hits separately. A small successful cohort alone cannot establish generalization.

## Frozen orders

The [reader](atlas/stage_twentysecond.pl) builds a fresh input directory. Install its typed, remote and edit_owners modules into a fresh staging copy after adapting intake names. Use a new index and no earlier compiled cache. [The earlier coordinate discrepancies](whole/CONTACTS45.md) arose because the legacy blob reader handled lone carriage returns for two named repositories only. [The new adapter](atlas/java_terminators.py) handles them for every project during legacy indexing and lazy reads. When either revision contains a lone carriage return, recompute zero-context edit hunks on temporary copies using the same conversion. Byte lengths and CRLF remain intact. The original source bytes still feed javac, object hashes and eligibility. The check is agreement of coordinates on the 31 known affected files plus all unmatched keys, affected declarations and direct edits in the new intake. Do not rewrite earlier results.

Generate the [blind scorer](atlas/blind22.pl) from the exact previous adapter. The registered and distant orders use the same frozen weights, graph and observation channels as before. No post-fix method, issue ID, project family, label, narrative, title or mask enters ranking. Prior retrieval is a diagnostic. Both graph views parse every regular Java file. The primary order retains every candidate, including previous unmatched keys. Publish prediction receipts, repeat the complete seven orders and verify their hashes before joining any labels or determining the primary set.

The five new orders use [the historical rules](whole/constraints42.json) and [the same production-method evidence](whole/constraints42.py) on logs and non-suppressed exception headers only. Let r be the worst tied distant rank, l the method's strength (0–4), N the full pool and C(l) the number with strength at least l. Minimize each cost.

* Contract uses (r + 5) × 2^(4 − l).
* Specific uses (r + 5) × C(l).
* Common uses (r + 5) × 2^(4 − l) × C(1) when l is positive, and (r + 5) × 16 × N otherwise.
* Rotated and commonShift repeat contract and common after rotating strengths within each eligible observation-role stratum by half its size rounded down.

The [implementation](atlas/symptoms22.py) preserves ties. When no method matches all five orders equal distant by rank. [Earlier outcomes](specificity48.md) include reports used in design. Service-name, history and writer results cannot be used to switch policies after collection.

## Checks

From the atlas directory, W identifies the private archive workspace. The previous acquisition already created reader21b and the previous ledger. Use an unused directory for reader22 and an unused path for the extended ledger. Reruns can verify their hashes directly. Run numerical checks in the cloud.

```sh
set -eo pipefail
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
shasum -a 256 -c results/twentysecond-lock.sha256
perl -Iatlas "$W/reader21b/check_inputs.pl" --reuse "$W/twentyfirst-history.csv" --extend "$W/twentysecond-history.csv" "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" twentyfirst | cmp - results/twentyfirst-overlap.csv
ARCHIVE_INPUTS="$W" prove atlas/reserve22.t atlas/twentysecond_inputs.t
perl atlas/stage_twentysecond.pl "$W/reader22"
perl atlas/blind22.pl > "$W/reader22/blind22.py"
PYTHONPATH="$PWD:$PWD/whole" python3 -Bm unittest atlas.test_java_terminators atlas.test_symptoms22 whole.test_binding50
```

The previous ledger must extend to SHA-256 `28432d5eb043ea7a15ee9f186326e4a60c6c943fe50beebba7c164c442cdb05e`. Use the earlier procedure for project histories, pages and source graphs with the new manifest and reader. Collect all primary and legacy links separately. Freeze collection manifests and the exact technical adapters used for this run as additional checkpoints.
