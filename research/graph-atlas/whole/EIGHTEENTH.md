# Intake 18. What remains of the graph signal when the logs are incomplete?

**The frozen isolated-line rule made no promotions.** Its four ranks were identical to the diagnostic union, with two Top 10 hits against the required four. The broader rule marked nine methods in two reports. It moved the leading edit backwards in both and gained no hits. A prior-to-fusion gain on one report does not separate graph effects from source, size or name features.

The largest limitation comes before ranking. Of 35 linked reports, 12 had no method match from either logs or frames, 11 had only stack matches, four had only logger matches and eight had both. All four reports that survived the hard-case definition had logger matches. A test on this subset cannot establish operational performance when the logging site is unknown.

[Registration](../eighteenth-inputs.md) · [Coverage](results/eighteenth/coverage.csv) · [Graph audit](results/eighteenth/family-stages.csv) · [Sealed vectors](results/eighteenth/predictions.csv) · [Ranks](results/eighteenth/evaluation/cases.csv) · [Paired loss study](results/eighteenth/excerpt/paired.csv) · [Replay](#reproduction)

## Selection and independence

Cohorts below follow the preassigned project families. The six separate projects are the primary comparison. The eleven related ones are a transfer check. Pooling does not create independent replications. The two Tuscany reports share one project.

| Scope | Fixed bugs | With accepted log | Unique link | Chronological | Linked snapshots | Clean | Primary | Unique | Outside | Top 10 isolated | Required |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Separate, 6 | 5,741 | 336 | 171 | 169 | 28 | 27 | 4 | 4 | 4 | 2 | 4 |
| Related, 11 | 2,242 | 27 | 11 | 11 | 7 | 7 | 0 | 0 | 0 | unassessable | — |
| Repository-disjoint, 17 | 7,983 | 363 | 182 | 180 | 35 | 34 | 4 | 4 | 4 | 2 | 4 |

| Separate project | Fixed | Accepted | Chronological | Linked | Clean | Primary |
|---|---:|---:|---:|---:|---:|---:|
| ACE | 157 | 16 | 7 | 7 | 7 | 1 |
| BIGTOP | 1,669 | 148 | 128 | 0 | 0 | 0 |
| CLOUDSTACK | 6 | 3 | 1 | 1 | 1 | 0 |
| FOP | 1,600 | 44 | 6 | 5 | 5 | 1 |
| HTRACE | 150 | 6 | 5 | 2 | 2 | 0 |
| TUSCANY | 2,159 | 119 | 22 | 13 | 12 | 2 |

The [17-project table](results/eighteenth/families.csv) retains every zero. In [BIGTOP](../results/eighteenth-exclusions.csv), 126 chronological links had no Java changes and two had only excluded paths. All seven related snapshots lacked a logger match. Two had a frame match. No eligible related report remains to estimate transfer.

Among 35 reports, three lacked an edited-method label, 20 were unresolved at the logger stage, four edited the logger, two were in its file, one was adjacent and five were remote. Four passed the strict remote check, with no edited method among the recognized frame methods. The [mask replay](results/eighteenth/masks.csv) independently checked the producer signal, frame visibility, file stems, overlap, retrieval and prior ranks. TUSCANY-2498 shared raw and normalized log evidence with SUREFIRE-735. We kept both of its graph projections and excluded it from independent scoring. It also fails the strict test. No within-project repeats were found. All four eligible edit sets were outside recognized frame files.

These are bug descriptions linked to changes in existing production Java files. There is no guarantee of a single request, a deployed build matching the parent or a change that isolates the cause. The endpoint is any uniquely mapped edited method. Role assessment is separate and cannot change the denominator.

## Full graph construction before selection

The [input commit](https://github.com/moleus/cpg_rca/commit/700ef58a6082bbbfb0ce2a7d9ba24815edbbbde9) followed [registration](https://github.com/moleus/cpg_rca/commit/f952bcabc49653a6db452d4bd30ef119bc1a0552). The SHA-256 of the 25-entry lock is `70fbbc6b8cd561440c86e87841ad039a85bdbbb30c144bf6582517d6a687e69f`. We checked all 25 entries, all seven tables and 29 Jira pages. The replay used the nine filtered mirrors that produced linked cases. Page fingerprints cover all 17 projects. The published negative link checks for the other eight and the existing comparisons against 4,927 previous pairs, archives and the 9,066-row peer catalogue were reused. We did not independently reacquire those histories. The nine-project relink reproduced every pair.

Direct parent, Git tree, Java manifest, Git blob identity and ordered content were verified for every [snapshot](results/eighteenth/source-content.csv). All modules, tests, examples and generated Java files were included. The only symlink was inspected as metadata in HTRACE-372. Its target directory contained 42 resources and zero Java paths. There were no gitlinks or nonregular Java entries. No Apache application or project test was launched. Analyzers used the JDK compiler with annotation processing disabled.

| Count per projection | Separate | Related | Combined |
|---|---:|---:|---:|
| Snapshots | 28 | 7 | 35 |
| Java path occurrences | 56,163 | 3,545 | 59,708 |
| Method declarations | 393,971 | 29,457 | 423,428 |
| Nodes | 8,034,625 | 625,776 | 8,660,401 |
| Edges | 11,664,464 | 841,670 | 12,506,134 |
| Edited methods | 60 | 69 | 129 |
| Edits retrieved by the initial pool | 17 | 61 | 78 |
| Reports with an initial rank | 14 | 4 | 18 |

Both graphs were computed before primary selection for all 35 parents, with 297,502,404 Java bytes per projection. All 70 [streams](results/eighteenth/streams.csv) passed manifest, byte hash, structural digest, root digest, declaration, edge and variable checks. The two projections have identical underlying graphs. Counts include repeated code across revisions.

Full path coverage coexists with compiler errors. Of 423,428 declarations, 410,243 have bound methods. There were 599 parse errors across six Tuscany snapshots, including four in TUSCANY-2229, and 417,106 attribution errors. The [error histogram](results/eighteenth/compiler-errors.csv) includes missing packages, unresolved names and duplicate classes. Parsing a whole multi-module tree without its build classpath cannot fully resolve these references.

Of 1,857,930 invocation sites, 815,741 resolved to source, 723,780 to other targets, 318,409 were uncertain and zero went unvisited. Bound and unbound accesses numbered 2,835,494 and 111,670. Of 1,066,641 variable declarations, 21,502 were unbound, comprising 4,424 locals, 13,717 parameters and 3,361 fields. [Variable census](results/eighteenth/variable-census/cases.csv) · [Paths](results/eighteenth/variable-census/paths.csv) · [Loop controls](results/eighteenth/variable-census/loop-controls.csv)

All 129 labelled methods had a file and unique declaration, 128 had an expression. The 34,430 original candidates expanded by 388,998 to 423,428 with no dropped, unmatched or ambiguous candidates. An initialized rank can be the bottom tied block for a target absent from the earlier pool. The original pool had a rank on 18 reports, the expanded pool on the 32 with labels. All four primary reports had an initial rank. Their 4,853 original candidates expanded to 59,156 and five of eight edited methods were retrieved initially. The remaining three stayed in the comparison.

| Audit over 35 reports | Prior projection | All roots |
|---|---:|---:|
| Logging methods / stack methods / raw positions supplied | 24 / 93 / 0 | 28 / 155 / 408 |
| Reports with a matched logger / frame method | 12 / 19 | 12 / 19 |
| Positive value reach, reports / edited methods | 12 / 18 | 13 / 19 |
| Receiver reach within 24, reports / edited methods | 12 / 18 | 13 / 20 |
| Unbounded receiver reach, reports / edited methods | 13 / 22 | 14 / 23 |
| Positive bidirectional call reach, reports / edits | 15 / 25 | 15 / 25 |
| Candidates retained by hard filter / retained edits | 1,722 / 2 | 1,833 / 2 |
| Initial / supplied / hard-filter Top 10 | 3 / 3 / 2 | 3 / 3 / 2 |

The earlier cap of six logger methods and ten stack methods omitted four and 62 matches, respectively. All roots also supply raw positions, so differences between projections combine those changes. The all-root audit found 27 log owners among 28 matched methods, with one lacking a logging call. Of the original three hits, hard filtering preserved EMAIL-132, lost ACE-307 and FOP-3021 and gained TUSCANY-3543. In the four primary cases positive call paths reached six edits across all four reports. Bounded receiver and value reach covered zero. Unbounded receiver reach covered one. The hard filter left 173 candidates in three reports, no edited methods and zero hits. Static reach is unsafe as a necessary condition in this sample.

## Frozen rankings

[Scoring code and quality plan](https://github.com/moleus/cpg_rca/commit/86879a4795cde789800a58235ff18a2a18883c04) → [features, roots and eligibility](https://github.com/moleus/cpg_rca/commit/8d4532df230d6b7b79a76a2e1e49ed3a473818b5) → [36 prediction receipts](https://github.com/moleus/cpg_rca/commit/9e76e164b378e63acad34e67b823507852151c1a) → [post-replay assessment](https://github.com/moleus/cpg_rca/commit/485bfe3305b3dd7c325fe8d4ca7990a8e09ba598). The remote branch head was checked after each push.

The historical initialization reproduced 200 control ranks after fitting the original 387 records. Extraction used only the allowed observation channels and parent code for ranking. Routing used identifiers to load and verify the corresponding inputs. Scoring received rows with the issue key removed. Edit labels, fix revisions, project family and narrative were excluded from the score function. Eligibility and initial rank audits necessarily used labels separately. The guarded replay checked data reads and subprocesses. No diagnostic compiler trigger or extra failure-channel match fired. All candidate-order and ordered score hashes, threshold tie blocks and the feature-only export matched before comparison with edits. All candidates stayed in the pool. A tie takes the last occupied rank, and an unavailable labelled prediction counts as a miss.

| Case | Candidates | Initial | Fusion | Registered | Field | Dispatch | Clause | Union | Two | Isolated |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ACE-307 | 4,151 | 10 | 9 | 9 | 9 | 9 | 9 | 9 | 10 | 9 |
| FOP-3129 | 20,471 | 17 | 6 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |
| TUSCANY-1939 | 14,145 | 13 | 13 | 13 | 13 | 13 | 13 | 13 | 20 | 13 |
| TUSCANY-2229 | 20,389 | 314 | 234 | 234 | 234 | 234 | 234 | 234 | 234 | 234 |

[All groups and pairings](results/eighteenth/evaluation/summary.csv) · [Per-edit ranks](results/eighteenth/evaluation/edits.csv) · [Worst ties](results/eighteenth/evaluation/ranks.csv) · [Chance comparison](results/eighteenth/evaluation/comparisons.csv)

Both new rules had zero gains and zero losses in Top 10 against union. Isolated selected no candidate and its conditional benefit remains untested. Two selected one production method for ACE-307 and eight for TUSCANY-1939. Ranking dropped in both. MRR@30 was 0.05894 initially, 0.08868 for union and isolated, and 0.07917 for two. No arm had a Top 3 hit. A uniform random permutation has an expected **0.006918 Top 10 hits in four reports**, calculated without replacement from each candidate count and its number of uniquely mapped edits. This comparison does not isolate a graph advantage. The gain against initialization is one project, with two-sided project sign-flip p = 1. The unique and outside sensitivities use the same four reports.

### Why FOP-3129 rose

For the only extra hit, [the three existing fusion inputs](results/eighteenth/evaluation/components.csv) ranked the edit 125th, first and 13th for supplied, graph mass and body boundary. The sum of 1/(10 + rank) put it sixth. The mass model also uses method size, name and earlier scores. Its leading method beat the best other candidate by 0.2281. The [linear contribution differences](results/eighteenth/evaluation/mass-features.csv) were +0.5767 from the logarithm of method length, +0.2296 from the name indicator for make-like verbs and −0.4491 from the positive value-path indicator. The latter favored the competitor. This post-hoc comparison explains the existing score gap against one rival. It gives no causal estimate for removing a feature or retraining. No arm was selected from this comparison.

## Quality of the observed evidence

**A recognizable record can lose the path that mattered.** With only the first accepted log and first recognized frame, five reports lost all bounded receiver paths to an edit. Four still had a starting method. In contrast, only three reports in the entire intake lost their last starting method. A check for any matched method would miss most of the damage to reachability.

The [quality plan](https://github.com/moleus/cpg_rca/blob/86879a4795cde789800a58235ff18a2a18883c04/research/graph-atlas/whole/EIGHTEENTH.md) preceded selection and scoring. It was informed by earlier results and the intake counts. Evidence consists of excerpts from Jira descriptions. There is no paired full application stream for the same executions. These tests quantify sensitivity to **additional** information loss. They cannot identify how much was already lost by an exporter, by the person reporting the bug or by any earlier pipeline.

### What the reports contain

* Across 2,321 description lines, 133 had severity tokens and 129 passed the acceptance rule, with 102 distinct accepted lines summed within reports. Nineteen reports had one accepted line. No accepted line exceeded the parser's 2,000-character limit. This rules out that particular local cut here. It says nothing about cuts before the text reached Jira.
* There were 409 Java frame occurrences, 359 distinct frame tuples summed within reports and 408 raw positions under a separate extractor. Twenty-one reports included frames. Ten included an elision marker and 12 a cause clause. An exception printer can abbreviate shared frames. Elision alone is not proof of export loss. The [opaque identifier check](../results/eighteenth-opaque.csv) found no repeated identifier with distinct usable timestamps for a single ordered chain.
* Logs mapped to methods in 12 reports and frames in 19. Of 12 without either, ten also lacked raw positions. Six of 19 singletons and six of 16 longer reports lacked method matches. The line count by itself does not establish evidence quality. [Per-report measurements](results/eighteenth/observations.csv) · [Selection and coverage](results/eighteenth/coverage.csv)

### Paired reconstruction under four cuts

The unit is the report, including three without a method label. Each condition keeps the same parent and all candidates. We hold raw line positions fixed for the separate line diagnostic and change only method roots. The reference uses all observed method matches. We re-parsed 92,698 Java path occurrences for the 51 distinct additional graph inputs. The other 89 cuts shared inputs within the same parent. All 175 projections reconciled with the reference structural digests and symbol counts. Edits are checked only after sealing. Reach counts reports with a path to any uniquely mapped edit within the original 24-step budget.

| Evidence retained | Any method | Value path | Receiver path | Receiver losses with some method left | Calls including distance 0 | Fixed-initialization supplied Top 10 |
|---|---:|---:|---:|---:|---:|---:|
| All observed | 23 | 13 | 13 | — | 21 | 3 |
| First log and first frame | 20 | 8 | 8 | 4 of 5 | 18 | 3 |
| 128-character prefixes and first five frames | 22 | 11 | 11 | 2 of 2 | 21 | 3 |
| Logs only | 12 | 4 | 4 | 2 of 9 | 11 | 3 |
| Frames only | 19 | 11 | 11 | 1 of 2 | 16 | 3 |

* The planned endpoint, any method after the first-record cut, lost three and gained zero. The change was −8.57 percentage points, 95% project bootstrap interval [−13.04, 0.00], exact two-sided project sign-flip p = 0.50.
* Receiver reach lost five and gained zero across four affected projects. The difference was −14.29 points, interval [−29.63, −5.26], p = 0.125. With each project omitted in turn the change ranged from −18.18 to −10.00 points. ACE-276 lost every method. CLOUDSTACK-1137, FOP-2321, FOP-2581 and TUSCANY-978 retained some method but lost the path.
* Removing all frame methods lost nine receiver hits, gained zero and left four. The change was −25.71 points, interval [−40.00, −13.89], p = 0.0625. Removing logger methods lost two, gained zero and left eleven, p = 0.50. These exploratory effects cannot establish which records went missing upstream.
* Positive call reach alone rose from 15 to 16 reports under the first cut. Seven individual targets moved from distance zero to a positive path, none from absent to positive. Counting distance zero makes the coverage loss visible. The supplied Top 10 diagnostic stayed at three because it holds the earlier full-evidence scores fixed and only perturbs the graph component. This is not an end-to-end reranking experiment.

[All paired estimates](results/eighteenth/excerpt/paired.csv) · [Case pairs](results/eighteenth/excerpt/cases.csv) · [Loss mechanisms](results/eighteenth/excerpt/mechanism.csv)

We preserve pairing by flipping the sign of the whole within-project difference, enumerating all sign configurations, and resample nine projects with replacement 20,000 times for percentile intervals. Each resample uses the total reports in the selected projects as its denominator. A separate verifier reconstructs bootstrap draws as project multiplicities and checks every omission. With four nonzero project differences the smallest two-sided sign p is 0.125. A percentile interval excluding zero under the empirical project mix can coexist with this coarse test. These are exploratory intervals and unadjusted tests on a small, selected sample.

### What changes when a line is clipped or sampled?

[Recognition audit](results/eighteenth/recognition.csv) · [Project-paired retention](results/eighteenth/retention.csv) · [Ordinal counts](results/eighteenth/individual.csv) · [Sampling comparisons](results/eighteenth/sampling.csv)

All 129 accepted lines remained recognizable at 64, 128 and 512 characters. At 64, logger-method matches fell from 28 to nine. Seven of the 12 reports with any logger match lost all such matches, p = 0.125. Using the original text for surviving records restores all 28 matches. The observed loss thus occurred in content matching. At 128, all 12 reports retained a logger match but seven individual method matches were lost across two reports. At 512 all 28 were retained. This differs from [intake 17](SEVENTEENTH-QUALITY.md), where 128 characters removed the last logger match from 16 reports. Neither sample establishes a safe production threshold.

As an exploratory control, the last characters plus an externally known severity within the same 128-character budget retained 22 method matches across eight reports. Compared with the prefix it recovered seven individual matches and sacrificed six. A larger count of methods can coexist with fewer reports covered.

A second post-hoc check matched each accepted line and each frame separately. Their unions equal the original method sets. Keeping the first item of each channel retained at least one match in 20 reports. Keeping the last retained 13, with seven losses, no gains and p = 0.125 against first. Uniform independent sampling of one item per available channel gives an expectation of 12.948 reports. With five items per channel the first items retained 22 and uniform sampling gives 19.027. These are exact conditional expectations. For a channel with N items, M matching items and k draws without replacement, the miss probability is C(N−M,k) / C(N,k), using k no greater than N. Multiply the two miss probabilities for independent channel sampling. Report order need not match runtime chronology.

### What would measure actual export loss?

Capture the same executions before transport and after ingestion. Use non-sensitive event IDs, request or trace IDs, service, exact build, timestamps, exception chain and the original event boundary. Keep explicit sampling and truncation flags, and compare within the same request and time window. Record multiline splitting, deduplication, delayed records and dropped events separately. Pair the same frozen localization pipeline on both sides, measuring complete-event and frame recall, matched methods, edit reach and Top 10. Include requests with zero exported events. Group repeats by independent failure scenario and project. A Jira-to-code pair alone supplies no denominator for this recall.

The [30 service runs](service-windows/RESULTS.md) use a different unit. They have fixed time windows around injected faults. The [stack-marker experiment](SERVICE-QUALITY.md) checked how that implementation used the available records. It did not certify upstream completeness. Static templates and paths are source hypotheses. They cannot establish that a specific request took a path.

## Checks, failure log and storage

* The first pass restricted Jira pages to the nine contributing repositories. The shared reader requires all prefixes and stopped at BEANUTILS. Fetching the remaining pages with the registered wrapper reproduced the 29-page table. EXEC requires the wrapper's quoted key. Only nine Git mirrors were needed.
* A synthetic fixture initially used zero-based declaration IDs. The frozen order check rejected it. The fixture now uses one-based IDs. The original prediction code and weights remained locked.
* Reusing the checked analyzer classes did not generate fresh variable control tables. The audit copy stopped. We rebuilt the controls in a separate directory, compared every compiled class and both control tables to the prior worker, then repeated the complete audit. A first quality wrapper put the operation where the typed reader expects the repository. It stopped before collecting evidence. Reordering the arguments fixed the wrapper and all nine repositories were reprocessed.
* The run passed 14 Python tests and 378 Perl checks across the commands below. Two stage replays each reproduced 490 ranks over 35 reports. The independent arithmetic verifier reconstructed nine ordered vectors per eligible report, worst ties, edit ranks and family totals. It shares the candidate representation and observation extraction, so these checks cannot certify causal labels.
* A superseded worker cache was compressed from 3,269,632 to 219,878 bytes after checking the original and restored bytes. No registered input or output was discarded. We retained the original working files in shared memory and private disk copies of the 29 pages, observation and prior inputs, feature cache, selected parent Java blobs, changed production blobs and selected commit/tree metadata. These private packs do not contain the full reachable histories. The nine filtered mirrors remain in cloud scratch. Rebuilding the history-dependent link step requires those mirrors or a fresh fetch at the pins.
* The 70 original streams were compressed from 33,977,428 gzip bytes to 10,281,807 zstd bytes. The 51 perturbation streams went from 28,308,209 to 8,503,237 bytes. Counts exclude sidecars. Restore to two fresh directories reproduced every original gzip file and sidecar byte for byte. The public branch contains derived features, digests and checks. Raw Jira text, source blobs and full worker streams remain private.
* At the final storage check there were about 28 MiB free on the persistent overlay, 5.1 GiB free in shared memory and about 6.3 GiB in use in a 16 GiB cgroup. The cgroup reported no OOM kills. These are shared worker readings, not per-process peaks. More persistent storage is needed before keeping another cohort of comparable size. The current material can be replayed from the saved private inputs or rebuilt from the stated dependencies.

## Reproduction

Use the atlas directory, an environment with the [historical dependencies](FIFTEENTH.md#reproduction-on-a-fresh-output-directory), OpenJDK 21.0.13, Python with NumPy and threadpoolctl, Perl, Git and zstd. Keep assertions enabled. Use absolute paths for scratch directories. The first block checks the tracked numerical receipts without private bug text. The full reconstruction additionally needs the feature cache. Run all commands from `research/graph-atlas`.

```bash
set -euo pipefail
export ATLAS_INTAKE=eighteenth PYTHONHASHSEED=0
export PYTHONPATH="$PWD:$PWD/whole:${PYTHONPATH:-}"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LOKY_MAX_CPU_COUNT=1
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
T=whole/results/eighteenth
SEAL=9e76e164b378e63acad34e67b823507852151c1a
sha256sum --quiet -c results/eighteenth-lock.sha256 "$T/engine.sha256"
python3 -Bm unittest atlas.test_eighteenth_policy whole.test_intake18 whole.test_intake18_sampling
prove atlas/eighteenth_inputs.t atlas/property_diagnostic.t atlas/cohort.t
perl atlas/ninth_gate.pl --eighteenth "$T" | cmp - "$T/intake-gate.csv"
perl atlas/ninth_gate.pl --eighteenth "$T" prior all | cmp - "$T/eighteenth-gate.csv"
perl atlas/recent_stages.pl eighteenth | cmp - "$T/stages.csv"
(cd whole && python3 -B ninth_replay.py --eighteenth)
for check in verify comparisons totals coverage sampling quality_verify
do
  python3 -B "whole/intake18_$check.py"
done
```

For a source replay use a fresh working copy with Git ancestry to the seal. Set W to a scratch directory with the earlier `research`, `graph-atlas`, `previous` and historical input directories as in [intake 17](SEVENTEENTH.md#from-source). Preserve the earlier 387 training and 200 control records. Set RUN to a new scratch directory outside W. Use the archived pages when available. Jira edits may prevent fresh acquisition from matching. The overlap ledger and eight zero-project link results below are the checked [published inputs](../eighteenth-inputs.md#acquisition-checkpoint). For the full independent collection commands see that document.

```bash
export W RUN
export WHOLE_CLASSES="$RUN/classes" DIAGNOSTIC_CLASSES="$RUN/diagnostic-classes" BODY_CACHE="$RUN/body"
I="$W/eighteenth"
D="$W/prospective-eighteenth"
mkdir -p "$D" "$I" "$RUN" "$BODY_CACHE" "$DIAGNOSTIC_CLASSES" "$RUN/features" "$RUN/confirm"
prefixes=(ACE BCEL CLOUDSTACK EMAIL FOP HTRACE LANG MRESOLVER TUSCANY)
sh atlas/eighteenth_pages.sh "$I" | cmp - results/eighteenth-cohort.csv
for prefix in "${prefixes[@]}"
do
  perl atlas/pin_trees.pl "$I" eighteenth.json "$prefix" >"$RUN/pin-$prefix"
done
python3 -Bm atlas.fifteenth_blobs "$W" | cmp - "$T/blobs.csv"
perl atlas/link_inputs.pl "$W" eighteenth "$RUN/links.csv" "${prefixes[@]}" | cmp - results/eighteenth-pairs.csv
awk -F, 'NR==1 || $7>0' results/eighteenth-link.csv | cmp - "$RUN/links.csv"
perl atlas/project_census.pl "$I" 0 eighteenth | cmp - results/eighteenth-census.csv
perl atlas/project_observations.pl --eighteenth "$W" 0 | cmp - results/eighteenth-observations.csv
perl atlas/project_observations.pl --eighteenth "$W" 0 --opaque | cmp - results/eighteenth-opaque.csv
python3 -Bm atlas.intake18_inputs "$W" "$RUN/content.csv"
cmp "$RUN/content.csv" "$T/source-content.csv"
python3 -Bm atlas.variable_census "$W" build
javac -proc:none -cp "$WHOLE_CLASSES" -d "$DIAGNOSTIC_CLASSES" whole/DiagnosticRules.java
python3 -Bm unittest atlas.test_diagnostic_rules
for repo in ace commons-bcel cloudstack commons-email xmlgraphics-fop incubator-retired-htrace commons-lang maven-resolver tuscany-sca-2.x
do
  python3 -Bm atlas.ninth "$W" projects "$repo"
done
for view in prior all
do
  python3 -Bm atlas.ninth_graph "$W" "$view"
done
python3 -Bm atlas.intake18_check "$W" graphs
python3 -Bm atlas.ninth "$W" prior
python3 -Bm atlas.intake18_check "$W" eligibility
for table in streams masks eligibility root-counts families
do
  cmp "$D/$table.csv" "$T/$table.csv"
done
perl atlas/ninth_gate.pl --eighteenth "$D" | cmp - "$T/intake-gate.csv"
(cd whole && python3 -B ninth_replay.py --eighteenth --extract "$W" --features-only --folder "$RUN/features")
cmp "$RUN/features/graphs.csv" "$T/graphs.csv"
cmp "$RUN/features/methods.tsv.xz" "$T/methods.tsv.xz"
test ! -e "$RUN/features/targets.tsv.gz"
python3 -Bm atlas.intake18_predict "$W" prepare
python3 -Bm atlas.body_project "$W"
cmp "$BODY_CACHE/eighteenth/source.csv" whole/results/body/eighteenth/source.csv
python3 -Bm atlas.intake18_predict "$W" seal
python3 -Bm atlas.intake18_guard "$W" local
git merge-base --is-ancestor "$SEAL" HEAD
python3 -Bm atlas.intake18_guard "$W" "$SEAL"
```

Only after the published prediction checkpoint has been reproduced, check the outcome files. For the original release, the remote branch was read back after every push and checked for ancestry before the label join. These commands compare a replay with that release.

```bash
for view in prior all
do
  python3 -Bm atlas.ninth_score "$W" "$view"
  for table in audit summary
  do
    cmp "$D/$view-$table.csv" "$T/$view-$table.csv"
  done
done
python3 -Bm atlas.variable_census "$W" audit
for name in cases paths loops controls loop-controls
do
  cmp "$D/variable-census/$name.csv" "$T/variable-census/$name.csv"
done
cp "$T"/{eligibility,prior-summary,prior-audit,all-summary,all-audit}.csv "$RUN/confirm/"
(cd whole && python3 -B ninth_replay.py --eighteenth --extract "$W" --folder "$RUN/confirm")
for name in graphs.csv methods.tsv.xz
do
  cmp "$T/$name" "$RUN/confirm/$name"
done
gzip -dc "$RUN/confirm/targets.tsv.gz" | cmp - <(gzip -dc "$T/targets.tsv.gz")
python3 -Bm atlas.intake18_evaluate "$W" "$SEAL" "$RUN/evaluation"
for name in cases ranks edits summary
do
  cmp "$RUN/evaluation/$name.csv" "$T/evaluation/$name.csv"
done
python3 -B whole/intake18_verify.py "$BODY_CACHE"
python3 -B whole/intake18_diagnostics.py "$D" "$BODY_CACHE"
python3 -Bm atlas.intake18_quality "$W" observations
python3 -Bm atlas.intake18_sampling "$W"
python3 -B whole/intake18_sampling.py
python3 -Bm atlas.intake18_quality "$W" build "$RUN/extra"
python3 -Bm atlas.intake18_quality "$W" measure "$RUN/extra" "$RUN/excerpt"
for name in cases paired
do
  cmp "$RUN/excerpt/$name.csv" "$T/excerpt/$name.csv"
done
python3 -B whole/intake18_quality_verify.py "$RUN/extra"
python3 -B whole/intake18_archive.py pack "$D" "$RUN/archive"
python3 -B whole/intake18_archive.py restore "$RUN/check" "$RUN/archive"
python3 -B whole/intake18_archive.py pack "$RUN/extra" "$RUN/cuts" --extra
python3 -B whole/intake18_archive.py restore "$RUN/check-cuts" "$RUN/cuts" --extra
diff -qr "$RUN/check-cuts" "$RUN/extra"
```
