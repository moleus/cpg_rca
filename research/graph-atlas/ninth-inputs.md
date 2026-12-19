# Ninth Apache intake and prospective evaluation

[Repository pins](ninth.json) · [Intake counts](results/ninth-link.csv) · [Parent and fix identities](results/ninth-pairs.csv) · [Overlap](results/ninth-overlap.csv) · [Cloud experiment](ninth-project.md)

These are unscored inputs from nine new repositories. Of 5,210 public fixed Jira bug reports, 438 had recognized log lines, 264 had one eligible commit subject link, 263 passed the creation-time check and 215 had a modified production Java file. Eight repositories supply linked cases. SIS contributes zero and remains in the intake. The linkage rule does not establish that the edited method was the root cause.

The [metadata implementation](atlas/link_inputs.pl) uses the project mapping and pinned non-merge history. It matches issue keys in non-revert subjects and requires one key in that repository. Diffs use modified paths without rename inference. Creation time includes the recorded offset. Unparseable timestamps stop the run. [Field hashing and log recognition](atlas/ApacheFields.pm) reproduce the previous 51 Sqoop input rows byte for byte, including field hashes and production file counts. No issue body, report title or log text is published.

The [source census](results/ninth-census.csv) checks every direct parent and records its tree and SHA-256 over sorted blob IDs and full paths. It counts 137,749 regular Java paths across the 215 snapshots including repeats, with no Java symlinks or submodules. Counts include test and checked-in generated files. The 94 symlinks in these trees are outside the Java manifest. Blank selection columns mean that the historical restricted compiler stage is not part of this inventory. Graph extraction must match these manifests independently.

## Separation

The [audit](atlas/check_inputs.pl) verifies the 9,066-entry [peer catalogue and its 3,356-entry casebook](peer-ledger.md) and 3,285 earlier Atlas inputs. It rejects a shared project, key, revision in either role or available field digest. All 215 new keys, parents, fixes and field digests are distinct within their own columns. Five fixes also serve as later parents inside this intake. Keep repositories together and never fit on an earlier test case while scoring a later one.

The script replays all 3,285 previous cross-project comparisons, including changed parent blob IDs, exact log strings and lowercase ASCII words of at least three letters. There are no new cross-project exact log or modified-source repeats against those inputs. NUTCH-3012 and NUTCH-2935 repeat the normalized words of SQOOP-2783. Twelve reports, including those two, have a normalized repeat within their own repository. Two Lens reports also repeat the raw log. No within-project changed blob repeat was found. Report similarity outside the archived inputs and other forms of code reuse remain possible.

## Evaluation rules before ranking

Keep all 215 in the intake. Before scoring, remove both cross-project repeats from the comparable cohort. Also report the conservative result excluding every within-project repeat, leaving 203 inputs before any difficulty selection. Separate unmapped labels, unmatched logs, logging method, same logger file, typed direct neighbors and any changed method in a recognized raw stack frame. Retain the prior strict off-stack definition for the primary test. Report unfiltered input coverage and the subset outside every frame file. Missing retrieval, path or build contributes no hit in a defined evaluation cohort. Never silently remove a failed case from the count. If eligibility itself is unknown, show this as an open denominator.

Use pre-fix source, observed log lines and stack evidence only. Keep report titles, human diagnoses, post-fix tests, patch contents and labels away from scoring. The prospective comparison for the [state producer](project-scope.md#expanded-method-experiment) is the combined rule against its unchanged prior on the same union of all explicit Java methods and previous candidates. The individual bonuses and path filters are controls. Keep the 24-step search as a matched control and report any unrestricted search separately. Perform all fitting and rule selection on earlier projects only. Freeze the complete model and inputs before examining new ranks. Use worst-tie method Top-10 with at least one matched target, paired gains and losses and repository-level results. A rule selected after reading these test ranks requires other unseen projects.

## Replay

Use the [previous source cache](remote-replay.md) and [peer projections](peer-ledger.md#replay-the-audit). Place bare mirrors and paginated Jira records in W/ninth using the same project-key layout as W/eighth. Pin history to ninth.json. Live Jira edits may change the hashes. Never substitute changed records into an existing evaluation.

```sh
perl atlas/link_inputs.pl "$W" ninth "$W/intake.csv" > "$W/pairs.csv" &&
diff -u results/ninth-link.csv "$W/intake.csv" &&
diff -u results/ninth-pairs.csv "$W/pairs.csv"
perl atlas/check_inputs.pl "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" > "$W/overlap.csv" &&
diff -u results/ninth-overlap.csv "$W/overlap.csv"
perl atlas/project_census.pl "$W/ninth" 0 ninth > "$W/census.csv" &&
diff -u results/ninth-census.csv "$W/census.csv"
```
