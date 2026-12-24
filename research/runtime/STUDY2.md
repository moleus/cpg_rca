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
