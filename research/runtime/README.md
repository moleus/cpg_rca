# Does a runtime profile of normal runs help to rank the faulty method?

## Question

An engineer has the stack traces and messages of a failed run. The team can also run the same program version in its
own environment and record how it works normally: call edges and call counts. Does a call graph with this profile rank
the faulty method better than no graph, or better than a static call graph?

## Setup

* Data: all active bugs of Defects4J 3.0.1. Each bug is a real Java bug with a triggering test and a patch.
* Candidates: all methods with a body in the production sources of the buggy version.
* Truth: methods of the buggy version that the patch changes. A bug whose patch changes no existing method is excluded.
* Observation: the stack traces and messages of the triggering tests (`trigger_tests` of Defects4J), limited to frames
  in production code, and the name of the test entry point. Coverage of the failing run is not used.
* Runtime profile: all developer tests run on the buggy version with a Java agent (`agent/`). The agent injects a
  `return` at the start of each triggering test method, so these tests do not run. A bug is excluded if this cannot be
  confirmed. The agent counts entries and caller to callee pairs, and exits by exception, for each production method.
* Static call graph: from the compiled classes, class hierarchy analysis for virtual and interface calls.
* Both graphs use the same method identifiers (mapped to source methods by line numbers).
* Entry calls: the production methods that the triggering test method calls (also through test helpers) are seeds in
  both graph variants. They come from the compiled test code, not from the failing run.
* Rankers: stack order; stack order then BM25; LightGBM LambdaRank with these feature groups:
  * `flat`: stack position, text similarity, same class, file and package as a frame, size, kind. No graph.
  * `flat_entry`: `flat` and one flag, the test entry point calls this method. It separates that one hop from the rest
    of the graph.
  * `static`: `flat` and static graph features.
  * `executed`: `flat` and per method facts of the normal runs (executed, counts, exits by exception). No edges.
  * `runtime`: `executed` and the same graph features on the runtime graph, and edge share features.
  * `both`: `runtime` and static graph features.
  * `static_perm`, `runtime_perm`: controls, edge targets are permuted (degrees stay the same).
  * `*_notn`: the same without features from the test name and test class name.
* `ochiai_reference` uses coverage of the failing tests. Production does not have it. It is only a reference.
* Evaluation: leave one project out. Same hyperparameters for all rankers, fixed before any comparison, three seeds.
  Training rows: true methods, frame methods, entry calls and 400 random methods per bug. All methods are scored.
* Rank: worst rank in ties, of the best ranked true method.
* `hard` stratum: no true method is a frame of an observed stack trace. `hard_not_called_by_test`: also, the test
  entry point does not call a true method.

## Results

819 of 854 active bugs are used. Excluded: 32 patches change no existing method, 3 bugs where the exclusion of a
triggering test could not be confirmed (Chart-4, Lang-57, Mockito-12). 621 bugs are `hard`, 438 of them are also not
called by the test entry point.

Top-10 (number of bugs and share), MRR.

| Ranker | all (819) | MRR | hard (621) | hard, not called by test (438) |
|---|---|---|---|---|
| stack order | 195 (0.238) | 0.167 | 0 | 0 |
| stack order, then BM25 | 387 (0.473) | 0.288 | 192 (0.309) | 103 (0.235) |
| flat | 552 (0.674) | 0.453 | 369 (0.594) | 227 (0.518) |
| flat_entry | 558 (0.681) | 0.460 | 376 (0.606) | 229 (0.523) |
| executed | 540 (0.659) | 0.447 | 362 (0.583) | 222 (0.507) |
| static | 591 (0.722) | 0.472 | 412 (0.663) | 250 (0.571) |
| runtime | 584 (0.713) | 0.478 | 401 (0.646) | 241 (0.550) |
| both | 593 (0.724) | 0.478 | 411 (0.662) | 248 (0.566) |
| static_perm | 567 (0.692) | 0.462 | 384 (0.618) | 235 (0.537) |
| runtime_perm | 563 (0.687) | 0.464 | 382 (0.615) | 229 (0.523) |
| flat_notn | 295 (0.360) | 0.238 | 111 (0.179) | 87 (0.199) |
| executed_notn | 279 (0.341) | 0.236 | 95 (0.153) | 73 (0.167) |
| static_notn | 456 (0.557) | 0.363 | 276 (0.444) | 138 (0.315) |
| runtime_notn | 461 (0.563) | 0.383 | 278 (0.448) | 129 (0.295) |
| both_notn | 486 (0.593) | 0.383 | 300 (0.483) | 150 (0.343) |
| ochiai_reference (uses failing coverage) | 454 (0.554) | 0.281 | 328 (0.528) | 179 (0.409) |

Primary comparisons at Top-10 (8 tests). Discordant: bugs only the first / only the second ranker has in Top-10.
`p`: exact McNemar. Interval: 95% bootstrap over projects of the difference of Top-10 shares.

| Comparison | Stratum | Discordant | p | Difference | Interval |
|---|---|---|---|---|---|
| runtime vs static | all | 35 / 42 | 0.49 | -0.009 | -0.029 .. 0.010 |
| runtime vs static | hard | 29 / 40 | 0.23 | -0.018 | -0.039 .. 0.000 |
| runtime vs flat | all | 67 / 35 | 0.0020 | +0.039 | 0.016 .. 0.067 |
| runtime vs flat | hard | 63 / 31 | 0.0013 | +0.052 | 0.020 .. 0.093 |
| both vs static | all | 28 / 26 | 0.89 | +0.002 | -0.015 .. 0.022 |
| both vs static | hard | 23 / 24 | 1.00 | -0.002 | -0.024 .. 0.020 |
| runtime vs executed | all | 66 / 22 | 0.000003 | +0.054 | 0.026 .. 0.088 |
| runtime vs executed | hard | 58 / 19 | 0.00001 | +0.063 | 0.028 .. 0.109 |

In total `results/pairs.csv` has 16 ranker pairs, 4 strata and 3 cut-offs (192 McNemar tests and 64 sign tests). No
correction for multiple tests is applied. Treat everything outside the table above as exploratory.

## Reading

* The call graph helps: `static` and `runtime` are better than the same ranker without a graph.
* The runtime graph is not better than the static graph. Adding it to the static graph changes nothing measurable.
* The facts "was executed in normal runs" without edges do not help.
* A large part of the gain does not need the exact edges: with permuted edges the ranker keeps some of it.
* Exploratory: without test name features, `both` beats `static` (Top-10 0.593 vs 0.557, p = 0.0012).

## Data provenance

Records come from three workflow runs: 51654410774 (all bugs), 51666407002 (bugs with compile errors, patches with
shifted hunks or without added lines) and 51674342629 (old Jackson sources, and the ranking). Later records replace
earlier ones.

## Limits

* The developer test suite contains tests that were added together with the fix (other than the triggering tests).
  A real team would not have them.
* Two source changes are needed to build: an explicit `Module` import for old jackson-databind sources on Java 11,
  and debug line tables for Closure. Line numbers do not change.
* One set of hyperparameters. Three training seeds are averaged, their spread is not reported.
* A test failure is not a production incident. Many failures are wrong results with no production frame.
* Projects from one family (Commons, Jackson) are different folds but share conventions.
* Calls through JDK code are attributed to the nearest instrumented caller in the runtime graph, and are missing in the
  static graph.

## Reproduce

Push a change of `RUN` to the branch `research/rca-runtime-2026-12-24`. `mode=full` collects all bugs in 20 jobs,
builds features, trains and reports. `mode=rank` with `from_run=<run id>` repeats the ranking on collected records.
Results are in `results/`.
