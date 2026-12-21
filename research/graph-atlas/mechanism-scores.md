# Which off-stack failures could the current flow scores recover?

Across [153 difficult reports](results/mechanism-scores.csv) in 35 repositories, the initialized prior finds 46 and the hard filter finds 28. We need 123. Even choosing among seven recorded Top-10 lists **after seeing the answer** would find only 56. This ceiling applies to switching whole lists. Reordering candidates or bringing in new evidence can exceed it.

This is a retrospective comparison on the primary populations from intakes nine through thirteen. Each intake originally tested its own hypothesis. Here we use only their common all-roots scores, with pessimistic ties and the original denominators. A hit means that at least one uniquely mapped edit ranks in the first ten. The frame repair finds a named edit in one report. Excluding that report leaves 46/152. Excluding every report with an edited Java file stem in those frames leaves 37/131.

## Where the misses go

All 704 edited methods map to candidates. The 107 reports missed by initialized split into the following disjoint groups, taking the first applicable row.

| First evidence for any edit in a missed report | Reports | Hits with any of seven lists |
| --- | ---: | ---: |
| Value path in the standard search | 30 | 8 |
| Receiver edges required in that search | 6 | 2 |
| Unrestricted receiver search only | 15 | 0 |
| No recognized logging call or stack call/throw root | 4 | 0 |
| Bidirectional call reachability only | 39 | 0 |
| None of the above | 13 | 0 |

All four cases without expression roots still have a method-level call connection. The call graph reaches an edit in 93 of the 107 misses. A call path does not identify the written value, the receiver or the actual invocation. Preserving all prior hits and perfectly ranking every reachable edit under unlimited receiver search would cover 97 reports. Reaching the threshold would still require an estimated 26 recoveries outside that set. This bounds a strategy restricted to those promotions, not fault localization in general.

## Inspect the mechanism before selecting evidence

The seven lists are initialized, distance, stored, supplied, constant, combined and hard from [the replay](whole/ninth_replay.py). Hard keeps only unique, previously scored candidates with a positive receiver distance. It retains an edit in 55 reports and discards every edit in 23 baseline hits. Supplied adds a bonus for an argument-bearing path into storage. It gains five hits and loses seven. The [grouping code](atlas/mechanism_scores.pl) maps the five human review tables into broad hypotheses after scoring. Family names are unavailable to the ranker.

| Review family | Reports | Initialized | Supplied | Gained | Lost |
| --- | ---: | ---: | ---: | ---: | ---: |
| State and context | 22 | 5 | 7 | 2 | 0 |
| Representation | 31 | 8 | 9 | 1 | 0 |
| Validation and configuration | 28 | 7 | 8 | 2 | 1 |
| Scheduling | 18 | 7 | 6 | 0 | 1 |
| Lifecycle | 19 | 6 | 4 | 0 | 2 |
| Diagnostics and retries | 14 | 7 | 4 | 0 | 3 |
| Indirect labels | 2 | 0 | 0 | 0 | 0 |
| Unresolved | 19 | 6 | 6 | 0 | 0 |

All five gains have a parseable Java frame after line repair and multiple distinct recognized log lines. Switching to supplied only under both observable conditions gives 49/153, gaining five and losing two. This rule was selected on these same outcomes. It drops a hit on intake eleven. The apparent benefit depends heavily on intake twelve. Freeze this as a secondary comparison on [intake fourteen](fourteenth-inputs.md) with no change to the primary test.

## Frozen observation check for all 466 new reports

The [calendar and key rules](project-observations.md) detect multiple distinct messages in 284 reports and multiple messages with explicit offsets in two. No report repeats a recognized named request or trace key. The [opaque ID check](results/fourteenth-opaque.csv) finds repeated UUIDs on distinct unambiguous lines in 43 reports, all in Drill. None has two distinct instants with explicit offsets for such an ID. A single query may include several parallel fragments. Keep all candidates and avoid inferring order from pasted text.

Run from research/graph-atlas. The cache holds the dated pages used for [the new pairs](results/fourteenth-pairs.csv). The first command needs only the repository. The final two require the new eligibility, target and audit tables.

```sh
perl atlas/mechanism_scores.pl | cmp - results/mechanism-scores.csv
perl atlas/project_observations.pl --fourteenth "$CACHE" 120 | cmp - results/fourteenth-observations.csv
perl atlas/project_observations.pl --fourteenth "$CACHE" 120 --opaque | cmp - results/fourteenth-opaque.csv
perl atlas/wrapped_frames.pl "$CACHE" fourteenth | cmp - results/wrapped-fourteenth.csv
perl atlas/mechanism_scores.pl fourteenth | cmp - results/mechanism-fourteenth.csv
perl atlas/frame_sensitivity.pl results/wrapped-fourteenth.csv | cmp - results/frame-fourteenth.csv
perl atlas/nullable_scores.pl results/nullable fourteenth | cmp - results/nullable-fourteenth.csv
perl atlas/choice_check.pl fourteenth | cmp - results/choice-fourteenth.csv
```

## Results on the new projects

The [frozen secondary rule](https://github.com/moleus/cpg_rca/commit/6f84763) selected the supplied score for 34 of the 79 hard reports. It [found 22 hits](results/mechanism-fourteenth.csv), the same total as initialization. The historical gain failed to transfer. The [primary test](whole/FOURTEENTH.md) remains 23/79. The following ranks use the supplied score before the primary invocation check.

| Report | Distinct log lines | Repaired frame count | Initialized | Supplied | Selected |
|---|---:|---:|---:|---:|---:|
| PIG-174 | 12 | 0 | 36 | 5 | 36 |
| PIG-416 | 6 | 8 | 19 | 6 | 6 |
| DRILL-4964 | 3 | 29 | 5 | 18 | 18 |

These are all the changes in Top 10 membership between initialized and supplied. The frame requirement blocks the gain on PIG-174 and lets the loss on DRILL-4964 through. See [frames](results/wrapped-fourteenth.csv), [observations](results/fourteenth-observations.csv) and [full ranks](whole/results/fourteenth/all-audit.csv).

* [Repairing wrapped frames](results/frame-fourteenth.csv) exposes no edited method among the 79. Excluding any edited file stem found in a frame leaves 73 reports and 21 supplied hits.
* The [nullable return check](results/nullable-fourteenth.csv) finds relevant traces in seven hard reports and matching files in three. None reaches a matching producer. Top 10 membership stays unchanged.
* The [fitted flow comparison](results/choice-fourteenth.csv) gains three and loses six against initialization, for 19 hits. The checker verifies 13,950 published scores across 466 reports. The [cloud replay](whole/fourteenth_choice_check.py) checks ranks over the full candidate pool.
* The union of the seven scores from initialization through hard pruning covers 27 reports. Even choosing among those lists with the answers available would miss the target.
