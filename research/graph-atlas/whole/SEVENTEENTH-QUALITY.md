# What does losing the rest of the excerpt cost?

**Keeping the first log and first frame cut the number of reports with a receiver path to an edit from 58 to 37 out of 81.** At 128 characters all 430 log lines remained recognizable, yet 16 reports lost their last logging-method match. These are controlled cuts of existing excerpts. No paired complete stream is available to measure upstream loss.

[Evidence counts](#what-is-actually-observable) · [Pooled sensitivity](#paired-availability-across-published-observations) · [Label audit](#checking-the-target-labels) · [Text cuts](#a-recognized-log-line-can-already-be-too-short) · [Path losses](#do-fewer-observations-cost-paths-to-the-fix)

## Plan for a secondary experiment

The sampling frame is the 81 linked reports from [intake 17](../seventeenth-inputs.md), including seven without a method label. We know the eligibility counts and earlier initial ranks. Keep the primary experiment unchanged. Run this stress test after sealing and evaluating it. No thresholds, weights or new predictions for the registered ranking depend on these comparisons.

Replicate the [previous perturbations](SIXTEENTH-QUALITY.md) on the same Java parent as each original observation. The reference has every matched logging and stack method. Test the first accepted log and first recognized frame, a limit of 128 characters per log with the first five recognized frames, log methods alone and stack methods alone. Recheck recognition after clipping. Use report order throughout. Keep the raw-position diagnostic unchanged and use method-origin paths only. Recompute the complete graph if the input has changed, reusing identical inputs within the same parent. Verify each tree, method and edge inventory, graph digest and stream identity.

The main quality contrast is the paired change in the presence of any matched starting method under the first-record cut. Count the same endpoint for all four cuts. Also count positive value, receiver and call paths to any uniquely mapped edit within the original budget. For calls count zero-distance matches separately and also include them in a second coverage measure. A method that stops being a starting point may appear to gain a positive path. Check if these gains were already covered. Keep the historical supplied Top 10 as a diagnostic only. Its initial scores retain all available evidence, so it only measures the effect through the graph.

For every endpoint publish losses, gains, the net change, exact two-sided project sign flips and percentile intervals over 20,000 paired project bootstrap resamples. Repeat with each of the four projects omitted in turn. Four clusters give low resolution and unstable intervals. Interpret the secondary contrasts descriptively. Count page selection, parser and mapper losses separately and check the coverage of the original labels against pre-fix declaration spans.

All evidence here comes from the fixed Jira fields. An accepted line is neither a complete request nor an independent execution. A stack elision marker can mean shared frames were abbreviated by the exception printer. No complete paired application stream is available for these reports. The experiment measures sensitivity to further loss and cannot estimate original retention by an exporter.

## Supplemental plan after observing the counts

These are post-hoc diagnostics. The 50 to 34 drop in logger availability at 128 characters and the primary outcomes are already known. Keep all ten ranking results and the four controlled projections as specified above.

1. For 64, 128 and 512 characters, recheck recognition on each clipped prefix. Recompute the logger matcher using **the original text of just the surviving lines**. This intermediate control separates loss due to line rejection from loss due to shortening the retained content. Report any gains as well. As an engineering sensitivity check, keep an already parsed severity and take the tail within the same character budget. Leave short lines untouched. Tail retention assumes a known record boundary and severity. It can remove useful context and can generate spurious matches. Compare matched method sets with the original, without feeding any new method into ranking.
2. Count the joint availability of logger or frame matches on the four existing sets of observations collected with the same perturbations (intakes 14–17). Use only published counts. Compare both first records and the 128-character plus five-frame cut. Retain all reports and show a sensitivity analysis excluding recorded historical and within-wave repeats. Require distinct project and issue identities between batches. Resample whole repositories and sign-flip their net paired changes. These are exploratory historical estimates, with the current intake reported separately. Do not pool prospective ranking results.

## What is actually observable?

[Original plan](https://github.com/moleus/cpg_rca/commit/7e41b59947bda533b9073e7fc07e8dabf55720ec) · [Supplemental plan](https://github.com/moleus/cpg_rca/commit/3164b8f1b15c4566f23d788eb8aed8f37fda1a87) · [Prospective outcome](SEVENTEENTH.md) · [Counts per report](results/seventeenth/observations.csv) · [Retention](results/seventeenth/retention.csv)

These are descriptions of fixed bugs, including pasted log excerpts and exceptions. The corpus contains neither the complete application stream nor a paired exporter stream for the same executions. The denominator for acceptance is the [Jira query](../results/seventeenth-link.csv). A task can fail the recognizer because it has no log, uses a different format, or refers to an external attachment. Of 3,325 descriptions, 222 (6.68%) had accepted records. Of those, 115 had one compatible chronological link, and 81 had a modification to existing production Java code. All figures below for the current intake concern these 81. Neither 6.68% nor 81/3,325 measures how many events were lost in production.

* Across 4,812 lines of text, 438 had a severity token and 430 passed the log rule. There were 407 distinct lines summed within reports. In 36 cases there was only one accepted record. The parser clipped one accepted line by 327 characters at its own 2,000-character limit. Removing that limit preserved every matched logging method and its order. This does not recover anything omitted upstream.
* In 54 reports there were 1,526 recognized Java frame occurrences, with 854 distinct tuples summed within reports. The earlier position extractor recorded 857 positions under its own rule. Twelve reports had stack elision markers and 16 contained at least one cause header. These counts describe the available text. They cannot count independent incidents or complete stacks.
* Logging matched 115 methods across 50 reports and frames matched 397 across 48. Both succeeded in 32, the log alone in 18, the stack alone in 16 and neither in 15. The first log preserved a match in 40 reports. Keeping just the first frame left 30 stack matches at report level. Even the first ten frames missed all stack methods in two of the original 48 reports.
* Of 81 reports, 53 had a full calendar date and time on at least one distinct log line, 26 had it on at least two, and none had an explicit offset under the [date parser](../results/seventeenth-observations.csv). Three had repeated [opaque identifiers](../results/seventeenth-opaque.csv). No tested identifier linked two distinct resolved instants. A shared thread label alone would not prove request identity. A reliable before/after split around a known fault time cannot be recovered here.

## Paired availability across published observations

[Aggregates and sensitivity](results/seventeenth/joint.csv) · [Reconstruction](seventeenth_joint.py)

A report succeeds here if the matcher returns any logging or frame method. A report can retain a match and still lose the only useful one. Counts below are paired on the same reports. Each difference is the perturbed rate minus the original rate in percentage points. The ranges are percentile 95% project bootstrap intervals.

| Intake | Reports / projects | Original | First records | Change and interval | Short prefix and five frames | Change and interval |
|---|---:|---:|---:|---:|---:|---:|
| 17 | 81 / 4 | 66 | 55 | −13.58 [−17.65, −5.00] | 55 | −13.58 [−15.20, −10.00] |
| 14–17 | 665 / 44 | 467 | 349 | −17.74 [−23.88, −14.34] | 384 | −12.48 [−17.32, −7.97] |
| 14–17 without recorded repeats | 630 / 44 | 444 | 329 | −18.25 [−24.35, −14.70] | 363 | −12.86 [−17.93, −8.03] |

In the pooled observations 118 of 467 reports with an initial match lost every starting method after the first-record cut (25.3%). There were no gains. The shorter-prefix cut lost 83 of 467 (17.8%). All four batches lost matches. The first cut affected 29 projects, the other 24. Omitting each project in turn left decreases of 17.23–19.48 and 9.91–13.73 points respectively.

The project sign-flip tail areas are 0.25 for each cut in intake 17. Only three of the four project differences were nonzero. Across the four batches they are 3.73 × 10⁻⁹ and 1.19 × 10⁻⁷. The first-record operation can only remove evidence from a set-based matcher. The sign calculation therefore describes consistency of observed losses under a symmetry reference. It is not a randomized trial. Project bootstrap intervals and a discrete sign test can disagree. Neither statistic estimates an exporter loss rate, a change in Top 10 accuracy or the gain from deploying more instrumentation.

## Checking the target labels

[Changed spans](results/seventeenth/followup/spans.csv) · [Witness locations](results/seventeenth/followup/locations.csv)

The 190 modified production files had 623 change hunks. Of these 186 were pure insertions. Under the original pre-fix rule 414 hunks touched a method declaration, 413 touched an edit key and 117 pure insertions were outside every method span. Three files had no enumerated method. Forty-two had no edit key. The 260 registered method keys all intersected a hunk. The single additional span in SLIDER-276 belonged to a bodyless declaration. Seven unlabelled reports had no hunk in an old method span. The audit changed no label.

Using all starts, the retained value witness reached 153 edited methods and its starting point intersected a changed old line in 53. Receiver edges increased these counts to 176 and 56. Of those 176, 162 had a changed old line and six starts were beside an insertion. In the ten primary reports, one of 16 receiver witnesses intersected a changed old line (CARBONDATA-3371). Two others began beside an insertion (CARBONDATA-2016 and SLIDER-905). None of the eleven value witnesses in the primary set intersected a changed old line. The one intersecting receiver witness was in a Top 10 miss. Only one witness per method and mode is retained. The change can also implement a workaround or a missing operation with no prior line to hit.

The [separate source review](../seventeenth-review.md) shows why even a declared method can be a poor target. In EAGLE-491 a spelling edit ranks fifth, while the constructor overwriting an initialized list with a possibly null parameter ranks eighteenth under initialization and sixteenth under the union. The official hit is for the spelling edit. In SLIDER-1236 the only Java label concerns log syntax. The change to startup timing is in Python and lies outside this ranking universe. A retrospective restriction excluding direct source-file mentions in logs and headers as well as frames leaves two of eight hits. All registered cases and ranks remain unchanged.

### Replaying the seven sealed rankings with reviewed labels

[Review decisions](../results/seventeenth-roles.csv) · [Per-edit ranks](results/seventeenth/sensitivity/edits.csv) · [All reports](results/seventeenth/sensitivity/cases.csv) · [Totals](results/seventeenth/sensitivity/summary.csv)

This is a post-hoc check based on the [reviewer's six categories](../seventeenth-review.md#which-score-survives-a-stricter-reading-of-the-fix). The reviewer had already seen the ranks. We reproduced the original sealed score hashes before reading the categories. We then held the entire order and all ties fixed. A separate numerical reconstruction checked the 168 individual ranks by sorting the candidate scores. No scoring function changed. Blank ranks mean that no Java target survives the restriction. Such reports stay in the denominator of ten.

| Definition of a relevant edit | Reports with targets | Edited methods | Initial Top 10 | Fusion | Registered 16 | Field | Dispatch | Clause | Union |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Original mapping | 10 | 24 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| Remove formatting and unrelated edits | 9 | 18 | 3 | 3 | 3 | 3 | 3 | 3 | 3 |
| Only behavior changes judged relevant to the remote failure | 8 | 12 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |

The first restriction removes the EAGLE-491 spelling hit. The strictest definition also excludes the change to log severity in CARBONDATA-2646 and the parallel delimiter fix in CARBONDATA-94. The header comparison that affects the failing guard in CARBONDATA-94 ranks 13th under the union. Only SLIDER-399 remains a hit. It is also the primary hit with no positive receiver path. The earlier criterion counted the location of a change, which can differ materially from the location of a relevant remedy. The stricter counts are a sensitivity analysis. They do not replace the original preregistered result, establish unique causes or independently validate the reviewer's judgments.

## A recognized log line can already be too short

[Per-report contrasts](results/seventeenth/recognition.csv) · [Control implementation](../atlas/seventeenth_recognition.py)

At 128 characters **all 430 lines still passed recognition**, yet 16 of 50 reports lost their last logging-method match. Shortening the content accounted for the entire drop. Counting only accepted lines would miss this failure. At 64 characters, rejection accounts for five lost reports, and shortening the surviving lines accounts for a further 40. At 512 characters report availability is unchanged while four method matches in one report still disappear.

| Budget | Accepted prefix lines | Reports with matched logger using original text of survivors | Reports using prefix | Reports using severity plus tail | Matched methods, prefix / tail |
|---|---:|---:|---:|---:|---:|
| Original | 430 | 50 | 50 | — | 115 / — |
| 64 | 424 | 45 | 5 | 24 | 7 / 48 |
| 128 | 430 | 50 | 34 | 37 | 69 / 78 |
| 512 | 430 | 50 | 50 | 49 | 111 / 110 |

The tail alternative assumes the severity is available before truncation and spends part of the budget on it. At 128 characters it recovered an original logger match in 13 reports where the prefix had none, while losing the last match in ten other reports. Across method sets it restored 26 original matches and sacrificed 17 relative to the prefix. Neither direction generated methods outside the original matched sets at any tested length. This check compares text retention after an initial log selection. It cannot certify which matches identify the true runtime logging site. Choosing one end of the string is unreliable. Preserve the event template or call-site identifier separately from the rendered text, and evaluate both against actual runtime sites.

## Do fewer observations cost paths to the fix?

[All 405 case rows](results/seventeenth/excerpt/cases.csv) · [140 paired contrasts](results/seventeenth/excerpt/paired.csv) · [Reprojection](../atlas/seventeenth_stress.py)

There are 81 original and 324 perturbed inputs. Of the latter, 165 required new full projections, and 159 reused identical inputs within the same snapshot. The table counts reports. Value and receiver columns use positive paths to at least one uniquely mapped edit within 24 steps. Calls include both directions. The hit column uses only the old supplied bonus on fixed initialization.

| Method starts | Any match | Value | Including receivers | Positive call distance | Call distance zero | Calls including starts | Supplied Top 10 |
|---|---:|---:|---:|---:|---:|---:|---:|
| All available | 66 | 55 | 58 | 35 | 45 | 61 | 14 |
| First log and frame | 55 | 33 | 37 | 36 | 25 | 52 | 16 |
| 128 characters and five frames | 55 | 40 | 44 | 35 | 32 | 52 | 12 |
| Logging methods alone | 50 | 24 | 27 | 38 | 17 | 45 | 17 |
| Stack methods alone | 48 | 39 | 42 | 26 | 33 | 46 | 13 |

**The same number of reports with matches can hide different path losses.** Both clipping controls preserved a start in 55 reports. Keeping just the first log and frame removed receiver paths in 21 reports and added none (−25.93 points, interval −32.38 to −18.42, project sign-flip p = 0.25). Twelve of these 21 still had a method match. Leaving out each project in turn gave decreases of 21.15 to 28.57 points. In the 128-character control, 14 lost receiver paths, five despite keeping a match (−17.28 points, interval −20.48 to −14.29, p = 0.25). In the ten primary reports, receiver coverage went from eight to four and seven respectively. These are exploratory checks of path availability.

Removing the stack matched the logger-only condition. This cost 31 reports with receiver paths. Removing the logger cost 16. The unrestricted call metric needs careful interpretation. Six reports gained a positive call distance after the first-record cut, five after the short-prefix cut and twelve with logging methods alone. Every one of these apparent gains involved an edit that was already a starting method. No new report acquired coverage when starting methods were included.

Shorter excerpts sometimes increased the supplied Top 10 count. Both gains in the first-record comparison are in CarbonData, including the known historical overlap CARBONDATA-1781. The short-prefix comparison lost CARBONDATA-1839 and EAGLE-602. Removing the stack gained four and lost one. Removing the logger lost one. The initial scores retain all original information, so these changes only measure how a graph bonus shifts an existing ranking. More possible paths need not improve the order of methods. The registered comparison is unchanged.

## What would identify production loss?

For a deployment study, collect paired records on the application side before export and at the downstream reader. Preserve the same request and event identifiers, build revision, monotonic sequence, logger template and exception-chain boundaries. Record sampling, filtering and length limits separately. Compare the same incidents with the same candidate pools and recompute every input feature from each stream. Attribute drops separately to transport, parsing, source alignment and ranking. Validate the causal change independently of incidental edits. Report event recall, order recovery, stack preservation, reach and Top 10 together, including complete intake failures and clustered uncertainty. The public Jira data cannot supply that paired comparison.
## Reproduce the quality controls

From the atlas directory use the [intake 17 environment and complete main replay](SEVENTEENTH.md#reproduction). Keep all graph streams, typed caches and checks of the pinned parent sources. The stress worker handles one parent at a time. Its scratch path must be separate from the main output. The suffix experiment and the pooled counts do not modify any graph.

```sh
export ATLAS_INTAKE=seventeenth
T=whole/results/seventeenth
for repo in commons-compress carbondata eagle incubator-retired-slider
do
  python3 -Bm atlas.sixteenth_excerpt "$W" "$repo"
done
python3 -Bm atlas.seventeenth_stress "$W" build "$RUN/extra"
python3 -Bm atlas.seventeenth_stress "$W" measure "$RUN/extra" "$RUN/excerpt"
diff -r "$T/excerpt" "$RUN/excerpt"
python3 -Bm atlas.seventeenth_recognition "$W" "$RUN/headers"
cmp "$T/recognition.csv" "$RUN/headers/recognition.csv"
python3 -Bm atlas.seventeenth_sensitivity "$W" "$RUN/sensitivity"
diff -r "$T/sensitivity" "$RUN/sensitivity"
python3 -B whole/seventeenth_verify.py "$BODY_CACHE"
```

These checks use only published counts and the earlier observation and overlap tables. They recompute the pooled comparison, check all pairings and repeated projections, independently enumerate the current project sign flips and check the resampling intervals via project multiplicities.

```sh
python3 -B whole/seventeenth_joint.py
python3 -B whole/seventeenth_comparisons.py
(cd whole && python3 -Bm unittest test_seventeenth_quality)
prove atlas/seventeenth_review.t atlas/seventeenth_source.t atlas/reviewed_roles.t
perl atlas/reviewed_roles.pl | cmp - results/seventeenth-reviewed.csv
```

The [original service experiment](service-windows/RESULTS.md) is a separate dataset with a known injection time and real before/after windows. Its counts and labels are excluded from all the comparisons above.
