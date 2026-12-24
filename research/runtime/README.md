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

## Limits

* The developer test suite contains tests that were added together with the fix (other than the triggering tests).
  A real team would not have them.
* A test failure is not a production incident. Many failures are wrong results with no production frame.
* Projects from one family (Commons, Jackson) are different folds but share conventions.
* Calls through JDK code are attributed to the nearest instrumented caller in the runtime graph, and are missing in the
  static graph.

## Reproduce

Push a change of `RUN` to the branch `research/rca-runtime-2026-12-24`. `mode=full` collects all bugs in 20 jobs,
builds features, trains and reports. `mode=rank` with `from_run=<run id>` repeats the ranking on collected records.
Results are in `results/`.
