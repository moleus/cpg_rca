# Nineteenth project trial

[Project registry](results/next-projects.csv) · [Pinned revisions](nineteenth.json) · [Preliminary checks](next-projects.md) · [Locked inputs and scores](results/nineteenth-lock.sha256) · [Score adapter](atlas/nineteenth_policy.py) · [Graph experiment](path-mass.md)

## Registration

Freeze the policy before opening any issue in these 32 projects and before seeing PathMass outcomes on earlier projects. Keep the primary group at the 28 projects marked separate. APEXMALHAR, BATIK, LUCENE and XBEAN are secondary because of family overlap. Give both groups separately and report every attempted project, including zero cases and failures. Recheck forks, migrations and shared history. Any newly established overlap disqualifies an incident from a claim of independent replication. Retain the registered counts alongside this audit.

Apply the same [intake and independence criteria as in intake 18](eighteenth-inputs.md#acquisition-and-independence) with 4,962 earlier linked incidents, both peer projections and the original archives. Retain only chronological unique links to production changes for the paired sample. The primary metric is report-level recall of any uniquely matched edited method among the first ten at worst tied rank, on clean strict remote cases with no edited method in recognized frames. Do not select by graph distance or successful retrieval. Show the outside-file subset and a sensitivity excluding within-repository repeats. Keep a separate post-evaluation review of changes to behavior, reporting and incidental edits. Empty samples have no estimate. Report the integer target as the ceiling of four fifths of the denominator. Preserve the denominator and count prediction failures as misses. Report project counts and paired gains and losses. Multiple incidents from one project can be correlated.

Build prior and all views for every paired parent before ranking, with no limit on files or methods. Include regular Java sources in tests, modules, generated directories and examples. Verify blob IDs, manifest, parsed path count, declarations and signatures, locals, parameters, instance and static fields, reads, writes, call binding, unresolved symbols, syntax errors, mapped edit keys, method coverage, data and call reach, effects of hard pruning and losses at every stage. Report submodules, links and nonregular sources separately. Leave the pruned set diagnostic. Keep even unmatched original candidates. A failure to acquire a project or a graph is a limitation on completeness.

## Scoring and release order

1. Publish acquisition counts, identity checks, links and source manifests. Preserve issue field hashes. Publish graph, root, candidate, content and eligibility receipts with the same checks as intake 18. Do not publish raw Jira reports or Apache source blobs.
2. Use the existing nine scores from [intake 18](atlas/intake18_predict.py), including the same future weights and diagnostic rules. Preserve the original observations. Keep the new [frame recovery](frame-sites.md) separate. Use the existing registered score from the recovered-error model as the reference. The scorer sees descriptions only through the defined logs, frames, exception headers and recovered diagnostics. Never pass issue identifiers, labels, project groups or patch evidence to the ranking function.
3. Apply [PathMass](path-mass.md) to the all view, using the original code graph. Test the temporary build and confirm identical structural and baseline outputs. Add the five complete score vectors produced by the adapter. **The single primary score is mass_agreement over registered.** Keep exact, wide, call and data as diagnostics. Validate integer credits and one Q record per channel. A missing channel is a failure. No selection among runs after seeing new outcomes.
4. Save receipts of all fourteen scores, including candidate order, ties and score hashes, before joining labels. Check publication and reproduce these before evaluating. Keep negative outcomes and separate partial coverage from a complete test. Run the previously frozen methods unaltered even if the historical replay later gives a negative result.

## Preflight

The previous ledger was extended from intake 18 with the same files as its original verification. Its 4,962 data rows give SHA-256 `8f9c23917e22e7a06765e9dbfea7642d4ce68cca0830b7a65613f18a730b162a`. The staged readers add the new intake name and register the previous 35 cases without changing earlier locked files. Run the following in the atlas directory with a fresh staging directory name and the earlier local inputs under W.

```sh
set -eu
shasum -a 256 -c results/nineteenth-lock.sha256
cmp nineteenth.json results/next-projects.json
perl atlas/later_pins.pl nineteenth.json "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" eighteenth
perl atlas/check_inputs.pl --reuse "$W/eighteenth-history.csv" --extend "$W/nineteenth-history.csv" "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" eighteenth > "$W/19-prior-overlap"
cmp "$W/19-prior-overlap" results/eighteenth-overlap.csv
perl atlas/stage_nineteenth.pl "$W/reader19"
ARCHIVE_INPUTS="$W" prove atlas/cohort.t atlas/later_pins.t atlas/nineteenth_inputs.t
```

Use the [previous verification](eighteenth-inputs.md#acquisition-checkpoint) with nineteenth as the intake, intake_pages.pl for the new keys and `perl -Iatlas "$W/reader19/NAME.pl"` for project_census, check_inputs and project_observations. Before scoring, run the [cloud graph and rank tests](path-mass.md#build-and-verification) and `PYTHONPATH="$PWD:$PWD/whole" python3 -Bm unittest atlas.test_nineteenth_policy`. A registration records the proposed experiment. Execution and validation results belong in subsequent checkpoints.
