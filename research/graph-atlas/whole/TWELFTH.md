# Twelfth Apache intake and the test of residual symptom terms

**[Correction to independence](../archive-overlap.md)**. Four primary reports belong to Phoenix, including two exact archived pairs. This table preserves the original comparison. Excluding Phoenix retrospectively leaves 7/22 hits.

[Input rules](../twelfth-inputs.md) · [Frozen ranker](../twelfth-project.md) · [Earlier controls](RESIDUAL.md) · [Eligibility](results/twelfth/eligibility.csv) · [Roots](results/twelfth/root-counts.csv) · [Intake gate](results/twelfth/intake-gate.csv)

**The predeclared joint score finds an edited method in 7/26 reports (26.9%). The initialized prior finds 8/26. The target was 21.** Adding path multipliers to residual text changes no Top 10 outcome. The one gain over the prior also occurs with plain text and with rotated evidence. Keep these new reports separate from the 118 historical controls.

[Per-report ranks](results/twelfth/residual.csv) · [Evidence and new slots](results/twelfth/residual-links.tsv) · [Both graph views](results/twelfth/graphs.csv) · [All candidates](results/twelfth/methods.tsv.xz) · [Patch targets](results/twelfth/targets.tsv.gz)

Eligibility was [published before scoring](https://github.com/moleus/cpg_rca/commit/f9eecea17b870bd5e3b7263d354b5833840bd35e). The prior was fitted on the original 387 historical reports and reproduced all 200 archived ranks. No new repository entered training. All six residual tests passed. The two full projections passed the Perl gates and [independent replay](ninth_replay.py) for 2,492 ranks and 1,733,071 candidate occurrences. All 300 paired comparisons were checked. The 1,657 sparse evidence rows were reconciled with target membership, first evidence ranks, matched edit counts and new entries. Running the lexical stage again with Python hash seed 314 instead of 0 reproduced both files byte for byte.

## Predeclared test

Use the full pool and worst ties. Missing evidence leaves the prior contribution in place. All 26 reports have an identifiable edit in this pool. A zero is a miss, including for MRR@30 where ranks beyond 30 also score zero. New slots count methods crossing into the first ten from below the initialized cutoff. Evidence Top 10 counts reports with an edit in the first ten by signal alone.

| Model | Top 1 / 3 / 10 | MRR@30 | Zero ranks | Gains / losses vs initialized | Matched edits / 61 | Reports with matched edit | Evidence Top 10 | New slots (edits) |
|---|---|---:|---:|---|---:|---:|---:|---|
| Initialized | 1 / 3 / 8 | 0.12681 | 0 | 0 / 0 | — | — | — | — |
| Plain | 0 / 5 / 8 | 0.11088 | 0 | 2 / 2 | 54 | 25 | 4 | 63 (2) |
| Residual | 2 / 4 / 7 | 0.13665 | 0 | 1 / 2 | 54 | 25 | 5 | 74 (1) |
| **Joint** | **1 / 4 / 7** | **0.12367** | 0 | **1 / 2** | 54 | 25 | 6 | 74 (1) |
| Rotated | 0 / 0 / 6 | 0.05855 | 0 | 1 / 3 | 36 | 20 | 4 | 104 (1) |
| Distance, all roots | 1 / 3 / 8 | 0.12589 | 0 | 0 / 0 | — | — | — | — |
| Hard filter, all roots | 1 / 2 / 5 | 0.08587 | 18 | 2 / 5 | — | — | — | — |

Joint improves the best edit rank in seven cases, leaves it unchanged in two and worsens it in 17. Its Top 10 gains / losses are 1 / 2 against initialized, 1 / 2 against plain, 0 / 0 against residual, 1 / 0 against rotated, 1 / 2 against distance and 3 / 1 against hard. The primary change is −3.85 percentage points (95% repository bootstrap −15.79 to 0.00, two-sided exact paired p = 1, repository sign-flip p = 1). Six of seven repositories have zero net change. The interval ends at zero because no repository has a positive net change. With only three discordant reports this does not establish harm or equivalence.

| Changed Top 10 decision vs initialized | Initialized | Plain | Residual | Joint | Rotated |
|---|---:|---:|---:|---:|---:|
| CONTINUUM-1513 | 11 | 3 | 3 | 3 | 8 |
| CONTINUUM-1219 | 6 | 5 | 11 | 11 | 17 |
| MASSEMBLY-510 | 9 | 15 | 14 | 14 | 20 |

The gain promotes [DefaultShellCommandHelper.executeGoals at lines 177–226](https://github.com/apache/continuum/blob/35ad4c2bc9826717ab0b2c54f54995aeddc840e5/continuum-commons/src/main/java/org/apache/continuum/utils/shell/DefaultShellCommandHelper.java#L177-L226). Rotation promotes another edited overload at lines 164–175. Only one of the 74 new joint slots contains an edit. MRELEASE-232 has no matched edit before fusion and remains in the denominator. The graph factors improve PHOENIX-4960 from residual rank 17 to joint rank 11 but miss the cutoff. Lexical evidence is common on the edited methods, yet few of those methods displace a competitor in the first ten.

## Sensitivity and project counts

The last two columns use the expanded view. The without-Maven group excludes MASSEMBLY, MCOMPILER, MRELEASE, MSHADE and MTOMCAT. The Phoenix family includes Phoenix, Omid and Tephra. No subgroup is substituted for the primary test.

| Group | n | Need | Initialized | Plain | Residual | Joint | Rotated | Joint gains / losses | Distance | Hard |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| Primary | 26 | 21 | 8 | 8 | 7 | 7 | 6 | 1 / 2 | 8 | 5 |
| No repeats | 25 | 20 | 7 | 7 | 6 | 6 | 5 | 1 / 2 | 7 | 4 |
| Outside broader frame files | 24 | 20 | 6 | 6 | 5 | 5 | 4 | 1 / 2 | 6 | 3 |
| Without Phoenix | 22 | 18 | 8 | 7 | 7 | 7 | 6 | 1 / 2 | 8 | 4 |
| Without Phoenix family | 21 | 17 | 8 | 7 | 7 | 7 | 6 | 1 / 2 | 8 | 4 |
| Without Maven plugins | 14 | 12 | 4 | 6 | 4 | 4 | 4 | 1 / 1 | 4 | 4 |
| Continuum | 9 | 8 | 4 | 5 | 4 | 4 | 4 | 1 / 1 | 4 | 3 |
| Maven Assembly | 3 | 3 | 1 | 0 | 0 | 0 | 0 | 0 / 1 | 1 | 0 |
| Maven Release | 7 | 6 | 1 | 0 | 1 | 1 | 1 | 0 / 0 | 1 | 0 |
| Maven Shade | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 / 0 | 1 | 0 |
| Phoenix | 4 | 4 | 0 | 1 | 0 | 0 | 0 | 0 / 0 | 0 | 1 |
| Phoenix Omid | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 / 0 | 0 | 0 |
| Tomcat Maven | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 / 0 | 1 | 1 |

Commons Configuration, Commons DBCP, Maven Compiler and Phoenix Tephra contribute no primary reports. They remain in the full matrix.

## Input and eligibility checks

* All 14 pinned Git histories and the field digests of the 178 selected Jira records passed verification. Of 5,698 fixed bugs, 497 had recognized messages (8.7%), 250 had an unambiguous commit match, all 250 passed chronology and 178 changed an existing production Java file. The funnel, pairs, census and overlap tables were reproduced byte for byte. Commons Net, Commons Pool and RocketMQ contributed no pair.
* The 178 distinct fixes, parents and parent trees in 11 repositories contain 140,305 regular Java file occurrences including examples and tests, none nonregular. Phoenix contributes 68 reports and 110,385 occurrences. Repeated files across parents count repeatedly.
* The previous ledger covers 3,993 Atlas rows, the external catalogue of 9,066 and its 3,356-entry casebook subset. As in [the eleventh audit](ELEVENTH.md#source-and-input-checks), historical tree metadata suffices for comparing old blob IDs. Comparisons of messages and old production blobs depend on the records available. No cross-project production blob matched. MRELEASE-663 repeats FELIX-3117 exactly. PHOENIX-5533 and PHOENIX-2542 repeat normalized symptoms from other projects. This leaves 175 clean reports. Removing both CONTINUUM-1217 and CONTINUUM-1814 leaves 173 before difficulty selection.
* The primary rule requires a clean strict remote case with no changed method in the prior stack set. The stricter file check is reported separately. Both rules use the patch for evaluation cohort selection. They do not predict difficulty at incident time. A hit is an identified edit at rank 1–10, taking the worst tied position. Zero ranks and missing evidence stay in the denominator. An edited method is a proxy for the incident cause.

### What was observed

Jira descriptions are excerpts selected by reporters. There is no paired production stream. The following counts measure available context in textual order. A clock pattern does not establish order, a shared request, collection completeness or the deployed revision.

| Observation | All 178 | Primary 26 |
|---|---:|---:|
| Recognized lines / distinct within reports | 2,444 / 2,030 | 746 / 617 |
| Median lines / maximum | 3 / 849 | 9 / 187 |
| Exactly one line / at least three | 63 / 91 | 0 / 23 |
| At least one ERROR or FATAL | 103 | 14 |
| Another recognized line before / after the first error | 50 / 56 | 12 / 10 |
| Both sides / both sides plus clocks on all three | 38 / 9 | 8 / 3 |
| Raw Java frame candidates, reports / frame occurrences | 100 / 2,572 | 11 / 334 |
| Recognized lines before first and after last raw frame | 17 | 5 |
| Standalone frame regex, reports / frame occurrences | 95 / 2,427 | 11 / 311 |
| Qualified exception header regex, reports / lines | 93 / 190 | 9 / 17 |
| Template method roots / matched stack method roots, reports | 71 / 86 | 26 / 8 |

A single line occurs in 35.4% of reports (95% repository bootstrap 24.85–43.97%). Among reports with an error, 38/103 have context on both sides (36.9%, interval 22.3–66.7%) and 9/103 have the timed window (8.7%, interval 3.7–18.0%). Draw repositories with replacement 20,000 times from the relevant subset, include every report of each sampled repository, and take percentiles of the pooled proportion. The seed for these context intervals is `twelfth-availability-1` with sorted repository names and Python random.choices. The other intervals use [paired inference](inference.py). These are descriptive estimates with few independent histories.

The 26 primary reports all have multiple log lines and a matched logging method. Among the eight with a message on either side of the first error, initialized and joint find the same two reports. Among the three with clocks on all three lines, both find the same one. They are unusually rich in observations. For 56/178 reports neither a logging method nor a stack method was matched under the original policy. A Java common-tail abbreviation appears in 38 reports. This can be normal JVM behavior. The 2,000-character limit clips one recognized line in TEPHRA-179, removing 8,922 characters. None of the primary reports loses text at this step. No additional timed matches appeared when checking beyond the first 180 characters under the same frame exclusion. The counts come from [observed](capture.py) and the [query patterns](../atlas/residual.py). They cannot identify an exporter drop rate.

### What is lost if the log excerpt is shortened?

As a separate input check, [capture.py](capture.py) reproduced every ordered template list in the legacy cache. This direct matcher uses the [original tie order](../atlas/diagnose.py) by score and then method key. It is useful for checking the input, with a different endpoint from the worst-tie primary test.

| Supplied messages | Reports with a template match | Different first six vs all | Direct Top 10 out of 178 | Direct Top 10 out of 103 with an error |
|---|---:|---:|---:|---:|
| All recognized | 71 | 0 | 22 | 9 |
| First recognized | 42 | 44 | 11 | 3 |
| ERROR or FATAL | 19 | 56 | 6 | 6 |
| Through first error, all if absent | 70 | 6 | 22 | 9 |
| Original length, including clipped suffix | 71 | 0 | 22 | 9 |

Restoring the full excerpt from one line gains 11 hits and loses none (95% project bootstrap +3.57 to +10.91 points, project sign-flip p = 0.03125). From errors alone it gains 16 and loses none (project p = 0.0078). Thirteen of these gains occur where no error was recognized at all. Conditioning on an error leaves three gains and no losses (project p = 0.25). Restoring lines after the first error changes six leading lists and zero hits. The primary reports yield zero direct hits with each list. The cohort was selected to exclude edits already at a matched logger.

## Graph coverage and controls

[Original input audit](results/twelfth/prior-audit.csv) · [Expanded input audit](results/twelfth/all-audit.csv) · [Original summary](results/twelfth/prior-summary.csv) · [Expanded summary](results/twelfth/all-summary.csv) · [Cross-check](results/twelfth/twelfth-gate.csv)

The prior view takes the first six matched log methods and ten stack methods. The all view supplies every matched method plus frame coordinates for separate exact-line paths. Both cover the entire pre-fix Java tree. In the 178 pairs all graph digests, node, edge and method counts agree. Across parents there are 49,433,964 nodes and 64,854,727 edges. Of 1,733,071 declarations, 1,720,862 bound to symbols. Some code cannot be resolved with this classpath. There are 982 syntax diagnostics in 34 parents and 4,380,368 attribution diagnostics. Of 12,793,536 explicit calls and constructions, 4,468,130 bind to source, 4,755,799 to other executables, 3,562,204 are uncertain and 7,403 were unvisited in 62 parents. Complete source enumeration does not guarantee a complete graph.

The original prior pool had 154,556 entries including 313/615 edited methods. All prior entries survived expansion, with no ambiguous or unmatched keys. All 615 edits mapped, including 611 with an expression node. Thirteen reports had no method label. Zero ranks fell from 67 to 13, with 44 initial hits in either pool. In the primary group, expansion maps 61/61 edits against 54/61 previously, keeping eight hits. The full primary pools range from 318 to 25,444 methods with median 2,093.5. A uniform random permutation would yield 0.268 expected Top 10 hits across the 26 and 3.414 across all 178. For each report subtract the probability of drawing ten unedited methods without replacement from one and sum over reports. This reference includes all declarations.

| Group and roots | n | Value path | Receiver path | Unlimited receiver | Initialized | Distance | Stored | Supplied | Constant | Combined | Hard |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Intake, prior | 178 | 79 | 87 | 93 | 44 | 46 | 43 | 41 | 40 | 41 | 21 |
| Intake, all | 178 | 82 | 90 | 93 | 44 | 46 | 44 | 42 | 40 | 41 | 21 |
| Clean, prior | 175 | 77 | 85 | 91 | 44 | 46 | 43 | 41 | 40 | 41 | 21 |
| Clean, all | 175 | 80 | 88 | 91 | 44 | 46 | 44 | 42 | 40 | 41 | 21 |
| Primary, prior | 26 | 4 | 8 | 10 | 8 | 8 | 10 | 10 | 8 | 9 | 5 |
| Primary, all | 26 | 5 | 9 | 10 | 8 | 8 | 11 | 11 | 8 | 9 | 5 |

Path columns count reports with a reached edit at positive distance. Ranking columns count Top 10 hits. Lifting the caps changes inputs for 101 reports but changes the count of log or stack call roots for only 23, including three primary. The receiver search has no starting node in 61 reports including four primary under either policy. Exact-line paths use a separate set of roots. Expanded distance gains three and loses one across 178 (paired p = 0.625, project p = 0.5). The hard filter has 143 zero ranks and gains six while losing 29. Even retaining all initial primary hits and promoting every edit reachable by unrestricted receiver paths gives at most 15/26.

### Where path information mattered

The secondary stored and supplied controls both gain three primary cases and lose none on expanded inputs (paired p = 0.25, project p = 0.5). These are bonuses for a store followed by a load on the selected value path, with an initial argument edge also required for supplied. The three gains occur in just two repositories. Both controls lose hits elsewhere in the full intake. Selecting either after seeing these data would change the experiment.

* [CONTINUUM-1988](../twelfth-review.md) goes from rank 23 to 5 with stored and 2 with supplied. Six edited methods have such paths to calls in the matched executeTask method. The paired source review follows a map across the build queue.
* PHOENIX-4289 goes from 52 to 4 and 2. A 22-edge path connects MetaDataClient.createTableInternal to an info call in collectStats. No matched stack method is present.
* PHOENIX-4960 goes from 13 to 8 and 5. Capping the stack gives stored rank 193. Expanding it from 10 to 64 matched methods adds a 15-edge path from [updateIndexState](https://github.com/apache/phoenix/blob/e07e04a54a6720a0ba8e7a806cd98a2ebc8b2d17/phoenix-core/src/main/java/org/apache/phoenix/coprocessor/MetaDataEndpointImpl.java#L3838-L4097) to [getMutationTime at line 771](https://github.com/apache/phoenix/blob/e07e04a54a6720a0ba8e7a806cd98a2ebc8b2d17/phoenix-core/src/main/java/org/apache/phoenix/execute/MutationState.java#L771). The containing method validateAndGetServerTimestamp is 37th in matcher order, which can differ from stack order.

An isolated coverage check held the full anchors, frame coordinates and compiler digest fixed for PHOENIX-4960. With the first ten stack methods there were 93 call or throw roots and no edit on a value path within 24 edges. Adding just method 37 gave 140 roots and reached the edit. The other 63 without method 37 still reached it through [PhoenixStatement.execute at line 917](https://github.com/apache/phoenix/blob/e07e04a54a6720a0ba8e7a806cd98a2ebc8b2d17/phoenix-core/src/main/java/org/apache/phoenix/jdbc/PhoenixStatement.java#L917) in 16 steps (570 roots). That call reads a JAR path. Its presence illustrates how name matching and conservative analysis can admit an unrelated operation. Neither path establishes the runtime call sequence. All 64 gave 617 roots. Unlimited value traversal already reached an edit with the first ten. This is a joint sensitivity to input and search depth. The additional builds were used for reachability only.

### Two checks of data quality

1. **Logger recognition.** Eight expanded graphs have matched logger methods yet zero recognized logging call nodes. All 20 matched method occurrences in these reports contain a logInfo call. In an isolated copy of [Whole.java](Whole.java) add only `"loginfo"` to LOG and rebuild these same eight expanded graphs. This recovers 37 call nodes, with identical graph digests, declarations, sites, nodes and edges. CONTINUUM-1217, CONTINUUM-1219 and CONTINUUM-1513 already have stack roots. MRELEASE-1022, 1154, 364, 618 and 697 acquire their first receiver roots. Receiver reachability gains one edited method each in MRELEASE-1022 and MRELEASE-1154, only the former primary. All published ranks retain the original detector.
2. **Integration tests counted as targets.** The [historical production rule](source.py) admits src/it paths. Following the [PHOENIX-4171 review](../twelfth-review.md#label-boundary), screening every released target found 70/615 in src/it across 17 Phoenix reports. Every affected pre-fix file imports JUnit. Five reports have only these targets, including PHOENIX-4171 in the primary group. Four of 61 primary edit occurrences are affected across three reports. As a sensitivity check, keep all reports and candidate ranks fixed, give no credit for targets under src/it and count missing labels as misses. Four full-intake hits disappear for both initialized and expanded distance (PHOENIX-1248, 4269, 4387 and 7440). Their totals become 40 and 42. The primary initialized and joint totals stay 8 and 7. These flagged paths are only one source of label error. The original targets are unchanged.

## Reproduction and limits

For the original builder fingerprint use [revision 42ef51e](https://github.com/moleus/cpg_rca/tree/42ef51e531f01282e8ab0eea021b09119b978760/research/graph-atlas). Its source and compiled class fingerprint matches all 356 rows. The subsequent [path policy](../atlas/target_paths.py) changes the builder file and therefore the fingerprint. It preserves the twelfth legacy rule and excludes src/it targets from future cohorts. Both policy tests passed, the [target inventory](../results/target-inventory.csv) reproduced and the updated input linker gave byte-identical twelfth funnel and pair files.

Use the [input replay](../twelfth-inputs.md#reproduction) with the same historical workspace, training corpus and JDK 21 as the eleventh run. Keep the new compiled outputs and projections separate. Per-repository legacy jobs can isolate their vars directories and share immutable inputs. The 68 Phoenix root sets were also materialized early from the saved observations to parallelize compilation. All 178 root files were checked byte for byte against the ordinary pass before scoring. The compiler analyzes source without building projects, running annotation processors or executing application code. Only the historical prior uses legacy file selection. The complete compiler reads and hashes every Java blob for each parent.

After copying the corresponding CSVs as described in [the previous replay](ELEVENTH.md), run these checks from graph-atlas. To recreate the paired matrices from the graph cache add `--extract "$W"` to the Python replay command. The Perl checks and the numerical replay without extraction require only published tables. The lexical run needs the original descriptions and full Git mirrors.

```sh
export ATLAS_INTAKE=twelfth
D=whole/results/twelfth
perl atlas/ninth_gate.pl --twelfth "$D" | cmp - "$D/intake-gate.csv"
perl atlas/ninth_gate.pl --twelfth "$D" prior all | cmp - "$D/twelfth-gate.csv"
(cd whole && python3 -B ninth_replay.py --twelfth)
python3 -Bm atlas.test_residual
python3 -Bm atlas.residual "$W"
```

For the excerpt check, run this per repository with a separate scratch directory. The CSV for each repository contains counts and ranks. Compare its ordered matches with the cached lists as enforced by the script.

```sh
export PYTHONPATH="$PWD:$PYTHONPATH"
mkdir -p "$RUN/template"
for repo in $(tail -n +2 results/twelfth-pairs.csv | cut -d, -f2 | sort -u)
do
  python3 -B whole/capture.py "$W" "$repo" "$RUN/template/$repo.csv" || exit 1
done
```

[Inputs](results/twelfth/inputs.csv) and [coverage](results/twelfth/coverage.csv) count reports with positive fields or sum source occurrences over parents. [Paired changes](results/twelfth/paired.csv) compare initialized with each listed rank within a view. [Input changes](results/twelfth/expanded-inputs.csv) compare prior and all views within each metric. For a target count use presence above zero, for a rank use 1–10. Apply [paired](inference.py) to the resulting triples of repository and the two indicators. The two views share code, candidates and scores of the prior. Several revisions can share code and failures. The project resampling intervals and two-sided sign flips describe the observed variation across a small number of repositories. One-repository intervals are degenerate.
