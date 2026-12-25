# Study 2: the failing run and the graph

## Question

Study 1 shows that a profile of normal runs does not improve on the static call graph. The set of methods that the
failing run executes is new information. Does the graph still add when the failing run is known, and how much does the
failing run add to the graph?

## Plan (written before any computation of this study)

Same 819 bugs, same candidates, same folds, same hyperparameters as study 1.

Data.

* Phase 1 uses the records of study 1. `ef` = number of triggering tests that execute the method (own agent, one run per
  triggering test, the whole test, not cut at the failure). `ep`, `P` = number of passing tests that execute the method,
  and number of passing tests (all developer tests without the triggering tests).
* Phase 2 records again. For the first triggering test: the methods executed up to the end of the test method (what a
  service can record for one failed request), their order, and the caller to callee pairs. For bugs with a production
  frame: `ep`, `P` only over passing tests that execute the top frame method (control group). Without a production frame
  the control group is all passing tests.

Rankers.

* a `flat`, b `static` (study 1).
* c Ochiai, Tarantula, Jaccard, DStar, Op, no training.
* d `flat_E`: flat and executed set. e `static_E`. f `flat_S`, `static_S`: and passing test spectrum.
* g formula `log2 h(rank) + log2 l(m)`, no training, on the flat and on the static list. `l(m)` is theorem 4:
  `1 - c + c [ef = F] prod_{j=1..F} (P+j)/(ep+j)`; with the executed set only, `P = ep = 0`. `h` (probability of the true
  method by rank) and `c` come from the other projects. Also the hard filter: executed methods first.
* h the same with the executed set permuted between methods (control).
* i `dyn_E`: graph features only on static edges between executed methods. Phase 2: order features (executed before the
  failure, depth and recency of the last activation, active at the failure), graph of the calls of the failing run.

Main comparisons at Top-10: `static_E` vs `flat_E`, `static_S` vs `flat_S` (does the graph still add), `static_E` vs
`static`, `flat_E` vs `flat` (what the failing run adds). All others are exploratory.

## Predictions

From the theory text (J1 to J5, J9; J6 in phase 2), checked literally:

* J1 a true method runs in the failing test in at least 95 % of bugs; refuted below 88 %.
* J2 share of executed methods in the first 100 of `flat` is at least 3 times the share in the project, and itself 0.1
  to 0.4; refuted if the ratio is below 1.5.
* J3 Top-10 after removal of methods not executed differs from the theorem 2 sum (with `e_i` by rank from other
  projects) by at most 5 points; refuted above 8.
* J4 with one triggering test all formulas give equal Top-k; any difference refutes.
* J5 control group = tests through the top frame: a true method with `ep = P` never gains a place among executed
  methods; at least 60 % of the graph wins have `ep/P >= 0.5`; refuted by one gain or a share below 40 %.
* J9 `log2 h + log2 l` has Top-5 at least 63 % on the 395 bug set and 5 points above each source; refuted at 58 % or
  less, or not above the better source.
* J6 order features on top of the set change Top-10 by -1.5 to +1.5 points; refuted above +3.

Own expectations, from the tables of study 1 only: the graph gain over `flat` (+4.8 points) becomes smaller when the
executed set is known, and stays above zero; the failing run adds more to `static` than the graph added to `flat`.

The theory text was corrected after a review (version of 2026-12-25 01:34). Changed before any result of this study
was seen: J4 compares only the order of executed methods; J5 is split in J5a (control group, a true method with
`ep = P` never gains) and J5b (share of graph wins with `ep/P >= 0.5`); J1 counts execution before the failure, which
only the phase 2 trace gives.

Added on request, also before any result: every ranker is counted on the 395 bugs of Defects4J v1.2 (a bug that cannot
be used is a miss), and the main rankers also get 10-fold training inside each project as a second number. The main
number stays leave one project out.

Already seen before this plan: a sanity check showed that 768 of 777 records have a true method in the coverage of the
triggering tests, so J1 is not a blind prediction.

## Results

819 bugs (818 with a trace). Top-10 as number of bugs and share; MRR. `hard`: 621 bugs. Tables: `results2/`.

| Ranker | all | MRR | hard |
|---|---|---|---|
| flat / static | 552 (.674) / 591 (.722) | .453 / .472 | 369 (.594) / 412 (.663) |
| Ochiai (= Tarantula = Jaccard = DStar = Op in Top-k with one test) | 454 (.554) | .281 | 328 (.528) |
| flat / static, executed set, whole failing tests | 650 (.794) / 655 (.800) | .532 / .529 | 466 (.750) / 470 (.757) |
| flat / static, executed set before the failure, one test | 644 (.787) / 640 (.782) | .524 / .518 | 460 (.742) / 456 (.735) |
| flat / static, set and order, one test | 664 (.812) / 664 (.812) | .546 / .537 | 478 (.771) / 477 (.769) |
| graph of the calls of the failing test | 663 (.811) | .534 | 477 (.769) |
| flat / static, set and passing test spectrum | 662 (.808) / 667 (.814) | .555 / .557 | 478 (.770) / 477 (.768) |
| flat / static, spectrum over tests through the top frame | 672 (.822) / 674 (.824) | .562 / .557 | 484 (.781) / 486 (.784) |
| formula h x l on flat / static (spectrum, no training on execution data) | 641 (.783) / 640 (.781) | .540 / .528 | 457 / 456 |
| hard filter on flat / static | 663 (.810) / 653 (.797) | .545 / .534 | 471 / 463 |
| flat / static, executed set permuted between methods | 549 (.670) / 593 (.724) | .457 / .473 | 366 / 412 |
| no test-name features: flat / static | 295 (.360) / 456 (.557) | .238 / .363 | 111 / 276 |
| no test-name features, executed set: flat / static | 508 (.620) / 553 (.675) | .374 / .405 | 329 / 372 |
| no test-name features, set and spectrum: flat / static | 615 (.751) / 635 (.775) | .470 / .489 | 433 / 449 |
| 10 folds inside each project: flat / static / static with set and spectrum | 536 / 587 / 664 | .404 / .471 / .548 | 376 / 410 / 480 |

Main comparisons at Top-10 (discordant bugs, exact McNemar, difference, 95% bootstrap over projects).

| Comparison | all | hard |
|---|---|---|
| static_E vs flat_E | 20/15, p=.50, +.006 [-.009, .023] | 17/13, p=.59, +.006 [-.014, .028] |
| static_S vs flat_S | 20/15, p=.50, +.006 [-.013, .019] | 14/15, p=1, -.002 [-.025, .013] |
| static_E vs static | 77/12, p=9e-13, +.079 [.044, .120] | 70/10, p=3e-12, +.097 [.061, .138] |
| flat_E vs flat | 105/9, p=7e-22, +.117 [.095, .142] | 101/7, p=2e-22, +.151 [.117, .192] |

Exploratory: static vs flat with one test before the failure, -.005 (p=.65); without test-name features, static_E
beats flat_E (+.055, p=1e-5) and static_S beats flat_S (+.024, p=.02).

## Predictions, checked

* J1 holds: a true method runs before the failure in the first triggering test in 810 of 818 bugs.
* J2 not refuted, the expectation is missed: executed share in the first 100 of `flat` is 0.195, in the project 0.091,
  ratio 2.1 (expected 3, refuted below 1.5).
* J3 holds on `flat` and `static` (predicted .803 / .802, measured .810 / .797). Refuted on the flat list without
  test-name features: predicted .521, measured .630.
* J4 holds: no difference between the five formulas in any of 542 bugs with one test and an executed true method.
* J5a: not tested cleanly. It follows from the formula for the true method with `ep = P`; the check took the best of
  all true methods, so 1 or 2 bugs with several true methods show a gain (86 bugs, one failing test).
* J5b refuted: of 21 graph wins only 2 have `ep/P >= 0.5` (6 with frames: 1). Without a production frame the control
  group is all passing tests; a control group exists for 262 bugs.
* J6 not refuted on all bugs, the expected band is missed: order features add +2.4 points (flat) and +2.9 (static).
  On `hard` with the static graph +3.4, above the +3 limit. The features also hold call counts, no branches.
* J9 holds on the main lists: Top-5 on the 395 bugs (misses counted) is 266 (.673, on `flat`) and 275 (.696, on
  `static`), +9 and +5 points above the list alone and +21 above Ochiai. Without test-name features it is 225 (.570)
  on flat, refuted (58% or less), and 246 (.623) on static, below the expected 63%.

## The 395 bugs of Defects4J v1.2

377 are usable, 18 count as misses. Numbers of bugs, Top-1 / 3 / 5. Full list: `results2/old395.csv`.

| Ranker | leave one project out | inside the project, 10 folds |
|---|---|---|
| flat, no execution data | 133 / 205 / 232 (study 1) | 124 / 190 / 224 |
| static graph | 141 / 216 / 254 | 147 / 223 / 253 |
| static, executed set before the failure | 160 / 244 / 272 | 145 / 236 / 266 |
| flat, set and spectrum | 164 / 247 / 286 | 169 / 252 / 278 |
| static, set and spectrum | 172 / 250 / 287 | 176 / 256 / 277 |
| static, set and spectrum, no test-name features | 150 / 226 / 262 | - |
| Ochiai, own coverage | 73 / 151 / 182 | - |

Published numbers and their conditions: `LITERATURE.md`. On the same bugs GRACE (195 / 263 / 298, inside the project)
and DeepFL with mutation (207 / 285 / 308, cross project) are above. DeepFL without mutation (166 / 248 / 279) and
the simplified FLUCCS (160 / 249 / 275), both inside the project, are at the level of the rankers here.

## Limits

* The failing run is a unit test. Its executed set is small and names are informative. This is not a production request.
* Control group: tests through the top frame method, not through the failing line.
* No versions of the phase 2 rankers without test-name features.
* One hyperparameter set; no correction for multiple tests (`results2/pairs.csv` holds several hundred).
* Reruns of the same ranker differ by up to 2 bugs in Top-10 with test-name features and by up to 14 without them
  (the order of text terms is not fixed, so floating point sums change). Differences below about 2 points are noise.

## Control: permuted graph without test names (written before the run)

Setting: no failing run, no test-name features, entry calls kept, same folds and candidates. Published numbers on hard
bugs, Top-10: `flat_entry_notn` 192 of 621, `static_notn` 276. Variants: `static_notn`, `flat_entry_notn`,
`static_perm_notn` (edge targets permuted over the project), `static_permfile_notn` (targets permuted among the edges
whose target is in the same file). Two replicates: each with its own text term order (hash seed), three training seeds
and, for the controls, its own permutation.

Expectation: about half of the gain stays with permuted edges, as in the setting with names, so `static_perm_notn` near
230 on hard bugs. Permutation inside the file keeps more, because the file of the target stays.

Refutation of "the exact edges matter": `static_notn` is not better than `static_perm_notn` at Top-10 on hard bugs with
exact McNemar p < 0.05, in either replicate.

## Control: the neighbourhood of the entry calls without edges (written before the run)

`flat_entry_notn` knows one flag, "the entry calls this method". Its class, file and package features are computed
against stack frames, and 542 bugs have no production frame. So the graph could win only because it brings the
neighbourhood of the entry calls. `flat_entry_near_notn` adds: same class, file, package as an entry-called method
(flag and count), common package depth, and text similarity of the method body and name to the names of the
entry-called methods (for frames there is no such text feature; it is added here only). `static_near_notn` = the same
features and the static graph features; `static_near_perm_notn` and `static_near_permfile_notn` = the same with
permuted edges. Two seed sets as above.

Expectation: a part of the 192 to 276 gain disappears.

Refutation of "the graph itself helps": `static_near_notn` is not better than `flat_entry_near_notn` at Top-10 on the
621 hard bugs with exact McNemar p < 0.05.

## Control: neighbourhood baseline and the executed set, without test names (written before the run)

`flat_entry_near_notn` and `static_near_notn` with one more feature for both: the method runs in the first triggering
test before its failure (E1). Also the two permuted graphs on the same features. Two seed sets.

Expectation: the gain of the graph with the executed set known (329 to 372 on hard bugs without the neighbourhood
features) shrinks and may vanish.

Refutation of "the graph still helps when the failing run is known": `static_near_E1_notn` is not better than
`flat_entry_near_E1_notn` at Top-10 on the hard bugs with exact McNemar p < 0.05 in both seed sets.

## Controls without test names: results

Tables: `results3/`. Hard bugs, Top-10, two seed sets.

| Ranker | seed set 1 / 2 |
|---|---|
| flat_entry_notn | 192 / 190 |
| static_perm_notn / static_permfile_notn | 196 / 198, 218 / 213 |
| static_notn | 276 / 280 |
| flat_entry_near_notn | 255 / 255 |
| static_near_perm_notn / static_near_permfile_notn | 264 / 251, 264 / 260 |
| static_near_notn | 297 / 288 |

* "The exact edges matter" is not refuted. The expectation was missed: with permuted edges almost no gain stays.
* "The graph itself helps" is not refuted (`static_near_notn` vs `flat_entry_near_notn`: p = 5e-6 and 6e-4).
* Most of the earlier gain needs no edges beyond the entry calls: 192 to 255 comes from the neighbourhood features,
  and the graph adds 33 to 42 bugs on top of them. At Top-1 the graph adds nothing significant (p = .50 and .11).

### Result: neighbourhood baseline with the executed set, without test names

Run 3 of `rca-control.yml`, 818 bugs (620 hard; one hard bug has no executed set), tables in `results3/`.
Both sides use E1 (executed before the failure in the first triggering test). Hard bugs, seed sets 1 / 2:

| ranker | Top-1 | Top-5 | Top-10 |
|---|---|---|---|
| flat_entry_near + E1 | 128 / 132 | 296 / 289 | 378 / 376 |
| static_near + E1 | 124 / 118 | 293 / 292 | 378 / 378 |
| static_near, permuted targets, + E1 | 132 / 130 | 295 / 286 | 377 / 370 |
| static_near, permuted within file, + E1 | 124 / 127 | 281 / 304 | 384 / 384 |

`static_near` against `flat_entry_near` at Top-10: p = 1.0 (28 bugs each way) and p = 0.90 (34 / 32).
The refutation criterion is met: with the failing run known and no test names, the call graph adds
nothing measurable at Top-10 over features that need no edges. The expectation (gain shrinks, may vanish) held.
The only nominal Top-1 difference favours the baseline, in seed set 2 only.
`static_near` with test names was not computed.

## Ablation of the sources, without test names (written before the run)

Question of the group meeting: which extra sources, even weak ones, help next to the code graph? Same 818 traced bugs, strongest baseline (`flat_entry_near_notn`),
two seed sets. Sources: T text, stack, entry calls and their neighbourhood; G static call graph; R facts of the normal runs alone (executed, number of calls,
exits by exception); A methods of the failing run before the failure; D details of the failing run (number of calls, order, depth); S failing run compared with
the normal runs (spectrum, frequency of calls). `ablation.py`, 12 combinations, Top-10 on the hard bugs, exact McNemar.

Known: T 255, TG 297 / 288, TA 378 / 376, TGA 378 / 378. Expectations: R adds nothing to T and to TG (below 10 bugs). S adds at least 20 bugs to TA, because
normal runs show which executed methods are ordinary. D adds at least 10 bugs to TA. G adds nothing to TADS. Refuted if p of the pair is above 0.05 in either
seed set for an expected gain, or below 0.05 in both for an expected zero.

### Result: ablation of the sources

Run 51745849972, 818 bugs, 620 hard, two seed sets, ranks in `results4/`. Hard bugs:

| sources | Top-1 | Top-5 | Top-10 |
|---|---|---|---|
| T text, stack, entry calls, neighbourhood | 89 / 84 | 191 / 182 | 252 / 250 |
| T + graph | 99 / 97 | 223 / 234 | 288 / 284 |
| T + normal runs | 98 / 94 | 185 / 189 | 257 / 256 |
| T + graph + normal runs | 103 / 105 | 235 / 237 | 293 / 296 |
| T + methods of the failing run | 128 / 132 | 296 / 289 | 378 / 376 |
| the same + graph | 124 / 118 | 293 / 292 | 378 / 378 |
| T + failing run with number of calls, order, depth | 136 / 137 | 319 / 316 | 396 / 394 |
| **T + failing run compared with normal runs** | **176 / 173** | **365 / 364** | **437 / 440** |
| the same + graph | 177 / 168 | 360 / 360 | 437 / 434 |
| all sources | 171 / 168 | 370 / 366 | 434 / 436 |

Expectations. Normal runs alone add nothing to T (+33/-28, +33/-27) and to T + graph: held. Normal runs next to the failing run add 59 and 64 bugs
(+97/-38, p = 4e-7; +96/-32, p = 1e-8): held, also at Top-1 (+82/-34, p = 1e-5; +77/-36, p = 1e-4). Details of the failing run add 18 bugs, p = 0.066 and 0.079:
refuted by the rule. The graph on top of all run-time sources: +15 and +9, p = 0.014 and 0.16: the expected zero is not refuted, a small effect stays open.

A source that is useless alone becomes useful next to another one: normal runs do not point to the cause, but they show which of the executed methods are ordinary.
Limits: one test stands for the failed request, the developer tests stand for normal work, and the failing run must be recorded.

## How many normal runs are needed (written before the run)

The gain of TAS uses all developer tests as normal runs (median above a thousand). Here only k random ones are known, k = 3, 10, 30, 100, 1000, all. The records
hold the number of tests per method, so the sample is drawn per method (hypergeometric); methods of one test are not kept together. Control `perm`: the facts of all
normal runs, permuted between the methods that the failing run executed. Same 818 bugs, two seed sets. Compared with TA (378 / 376 hard bugs in Top-10).
Expected: `perm` gives no gain over TA (below 10 bugs); 100 runs keep at least half of the gain of all runs; 3 runs give less than a third.
Refuted if a stated bound is missed in both seed sets.

### Result (run 51748675614)

Hard bugs with the cause in Top-10 (of 620), seed set 1 / 2; TA = 378 / 376. p: exact McNemar against TA.

| normal runs known | Top-10 | won / lost | p | Top-1 |
|---|---|---|---|---|
| 0 (TA) | 378 / 376 | | | 128 / 132 |
| all, permuted between executed methods | 373 / 381 | 23/28, 30/25 | 0.58 / 0.59 | 126 / 118 |
| 3 | 390 / 386 | 41/29, 32/22 | 0.19 / 0.22 | 139 / 157 |
| 10 | 411 / 405 | 60/27, 56/27 | 0.0005 / 0.002 | 155 / 145 |
| 30 | 413 / 413 | 64/29, 74/37 | 0.0004 / 0.0006 | 150 / 161 |
| 100 | 430 / 423 | 85/33, 79/32 | 2e-6 / 1e-5 | 160 / 157 |
| 1000 | 434 / 437 | 96/40, 99/38 | 2e-6 / 2e-7 | 170 / 181 |
| all | 439 / 431 | 98/37, 92/37 | 2e-7 / 1e-6 | 179 / 179 |

All three expectations held in both seed sets: the permuted control changes nothing (−5 / +5), 100 runs keep 85 % of the gain (52 of 61, 47 of 55), 3 runs keep
20 % and 18 %. Ten runs keep about half. By project (sign flips over 17 projects): 10 runs p = 0.012 / 0.044, 100 runs 0.001 / 0.003, all 0.004 / 0.007.
Limits: the gain is concentrated, Closure and JxPath give 29 of the 61 won bugs net in seed set 1; methods are sampled independently, so real runs, whose methods come in
groups, carry less information per run and the needed number may be larger; tests of one project are more alike in purpose than production requests are.

### Against the known method alone (computed after the results, no rule written before)

Comparing a failing run with normal runs is an old idea (spectrum-based fault localization). Plain Ochiai on the same 620 hard bugs, worst rank for ties: Top-1 87,
Top-10 328. TAS: 176 / 173 and 437 / 440, Top-10 won / lost 136/27 and 139/27, p below 1e-17, by project 0.0001. The gain over the known formula comes from joining it
with the stack, the message and the entry point in one trained ranker. TA, which needs no normal runs, is also above Ochiai: 378 / 376, p = 0.001, by project 0.005. T, without any
recorded run, is below it: 252 / 250. Part of the gain may be the breaking of ties, which count at the worst rank for Ochiai; that part is not measured.

## Only a part of the methods is recorded (written before the run)

With the complete record of the failing run the graph adds nothing. In production a complete record is not affordable. Question: does the graph restore what the
unrecorded methods did? `partial.py`: 3, 10 or 30 % of the methods are recorded (chosen by a hash of the name, the same in all runs and bugs of a project; another choice in
seed set 2), or only the methods called from another package (`pkg`). A recorded method gives: executed or not in the failing run, share of normal runs that execute it.
`flat`: these facts and their summary over the class, file and package, no edges. `graph`: also the static graph and the facts of callers and callees, distances from executed
methods, a walk from suspicious methods. `mixed`: as `graph` with the edge targets exchanged inside one file. Same 818 bugs, 620 hard, Top-10, two seed sets.
Primary: `graph_p10` against `flat_p10`, exact McNemar p < 0.05 in both seed sets and sign flips by project p < 0.05 in at least one.
Expected: gain at 10 % at least 20 bugs net; gain at `pkg` at least 15; the gain at 30 % is smaller than at 3 %; `mixed_p10` keeps less than half of the gain at 10 %.
Each expectation is refuted if it fails in both seed sets; the primary one if it fails in either.

### Result (run 51750817796)

Hard bugs with the cause in Top-10 (of 620), seed set 1 / 2. The set also changes which methods are recorded. p: exact McNemar, then sign flips by project.

| recorded methods | flat | graph | won / lost | p | by project |
|---|---|---|---|---|---|
| none (T, TG) | 252 / 250 | 288 / 284 | | | |
| 3 % | 262 / 262 | 298 / 303 | 62/26, 68/27 | 2e-4 / 3e-5 | 0.007 / 0.002 |
| 10 % (primary) | 298 / 283 | 326 / 340 | 61/33, 87/30 | 0.005 / 1e-7 | 0.020 / 0.001 |
| 30 % | 351 / 335 | 380 / 382 | 58/29, 71/24 | 0.003 / 2e-6 | 0.020 / 0.0002 |
| called from another package, 21 % | 306 / 305 | 340 / 350 | 75/41, 79/34 | 0.002 / 3e-5 | 0.027 / 0.007 |
| all (TAS, TGAS) | 437 / 440 | 437 / 434 | | | |

Verdicts. Primary: passed in both sets. Gain at 10 % at least 20 (28 / 57) and at `pkg` at least 15 (34 / 45): held. Gain at 30 % smaller than at 3 %: held in set 1 (29 against
36), failed in set 2 (47 against 41); not refuted by the rule, not supported either. `mixed_p10` below half of the gain: 22 of 28 in set 1 (failed), 18 of 57 in set 2 (held); `graph_p10`
against `mixed_p10` +6 (p = 0.56) and +39 (p = 2e-4). So at 10 % it stays open how much comes from the exact edges and how much from the file-level structure of the graph.
The gain holds when the cause itself is not recorded: 10 % +24 / +49, 30 % +26 / +31, `pkg` +31 / +45, all p < 0.01.
Top-1: a gain only at 30 % (+19, p = 0.04; +26, p = 0.004; by project 0.14 / 0.03).
With 30 % of the methods recorded in the failing and the normal runs, the ranker with the graph reaches the level of the complete record of the failing run alone (378 / 376).
Recording everything is still much better: `graph_pkg` loses 97 / 90 bugs net to TAS. Limits: random choice of methods, not a tuned one; a normal run is a developer test.

## Do the exact edges matter in partial recording? (written before the run)

The control at 10 % gave a split answer. New: three more choices of recorded methods and seeds (sets 3, 4, 5), levels 10 % and 30 %, `flat`, `graph`, `mixed` (edge targets
exchanged inside one file). The decision uses the new sets only. For every hard bug the Top-10 hits are averaged over the three sets; the difference is tested by exact sign flips by project.
Primary: `graph` against `mixed` at 10 % and at 30 %, Holm for two tests. The exact edges matter if at least one level has p < 0.05 after Holm and both mean differences are above zero.
Otherwise the claim is "structure at the level of files", not "calls". Also a replication of the main result: `graph` against `flat`, p < 0.05 by project at both levels.
Expected: replication passes; `mixed` keeps about half of the gain; edges matter at 30 %.

### Result (run 51753051263)

Hard bugs with the cause in Top-10 (of 620), sets 3 / 4 / 5; net difference is the mean of the three sets; p: exact sign flips by project (17 projects).

| recorded | flat | mixed | graph | graph − flat | graph − mixed | mixed − flat |
|---|---|---|---|---|---|---|
| 10 % | 303 / 310 / 310 | 311 / 316 / 316 | 333 / 350 / 344 | +34.7, p = 0.0006 | +28.0, p = 0.0009 | +6.7, p = 0.35 |
| 30 % | 353 / 348 / 331 | 372 / 368 / 362 | 391 / 383 / 392 | +44.7, p = 0.0004 | +21.3, p = 0.0017 | +23.3, p = 0.052 |

Verdicts. Primary: the exact edges matter at both levels (Holm 0.0018 and 0.0018). The main result repeats on three new choices of recorded methods at both levels.
"`mixed` keeps about half of the gain": held at 30 % (52 %), failed at 10 % (19 %). The split answer of set 1 above was the noise of one draw.
Over all five sets: 10 % 301 -> 339 (48.5 -> 54.6 %), 30 % 344 -> 386 (55.4 -> 62.2 %).
Top-1, secondary and not registered, new sets: graph against flat 10 % +20.0 (p = 0.012), 30 % +16.7 (p = 0.046); against mixed +10.0 (0.032) and +15.0 (0.004).
Limit: the sets share the bugs, they differ in the recorded methods and the seeds; at 30 % Closure gives a third of the gain.
