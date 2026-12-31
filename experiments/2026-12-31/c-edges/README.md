# Where non-call edges help method retrieval

**Synthetic controls only.** On 72 reports over 384 methods the augmented arm found the observed method in the first five results 56 times. Text found it 45 times and text plus static calls found it 48 times. All 11 improvements over text needed a change in candidate membership in this design. The experiment tests a mechanism. It provides no estimate of real fault localization accuracy.

## Reproduce locally

Tested on Linux x86-64, Python 3.12.14 with PyYAML 6.0.3 and OpenJDK 21.0.13 including the compiler module. Run in this directory with these dependencies installed in the Python environment. Both commands require fresh output directories. No project build, network connection or API credentials are used.

```sh
python3 run.py replay
python3 -B check.py replay build/checks
sha256sum replay/summary.json build/checks/thin/summary.json
```

`run.py` generates Java code, resources and opaque report IDs. It hashes inputs, invokes the static predictor in its own process, locks predictions and only then compiles and executes the fixture project. The terminal method records its caller identity with StackWalker. For each of 24 scenarios the same observed downstream leaf labels two symptom reports (sparse and detailed). A separately executed local check labels one negative control. The terminal identity is a proxy for a fault location. There are 48 executions, 24 directed routes and 72 ranked queries. No fix is supplied. The author controlled the fixture design and reports. Blinding isolates the prediction process from runtime metadata and labels by code and input selection, without an OS access barrier or independent annotators.

`src/Inspect.java` uses javac trees and symbols. The restricted grammar has default-package, zero-argument methods, simple fields, one direct interface per implementation, scalar dotted properties and nested YAML/JSON maps. The registry, event and injection constructs are fixture APIs. `src/predict.py` takes the same documents for each arm, including vocabulary of resources adjacent to literal references and their target methods. `src/evaluate.py` performs evaluation. See [the frozen design](PROTOCOL.md) for scores, tie breaks and resampling.

* T combines BM25 and character TF-IDF cosine.
* C adds resolved static inter-candidate calls.
* A adds exact config, resource, exception, named injection and registry links when one candidate remains. These links are hypotheses.
* U is a stress test. It also follows conflicting matches and unqualified injection alternatives with the same bonus.

Each run returns 12 methods. Free retrieval allows all methods to compete. Fixed retrieval reranks the exact 12 selected by T. The budget limits returned methods, with all candidates scored before truncation.

## C1 results

All 72 reports produced positive seeds and full result sets. Counts below are hits out of 72. MRR@12 assigns zero to misses.

| Retrieval | Arm | Top 1 | Top 3 | Top 5 | Top 10 | In 12 | MRR@12 |
|---|---|---:|---:|---:|---:|---:|---:|
| Free | T | 31 | 42 | 45 | 48 | 48 | .516 |
| Free | C | 32 | 45 | 48 | 51 | 51 | .542 |
| Free | A | 41 | 53 | 56 | 60 | 60 | .663 |
| Free | U | 43 | 56 | 59 | 63 | 63 | .700 |
| Fixed | T / C | 31 | 42 | 45 | 48 | 48 | .516 |
| Fixed | A | 35 | 43 | 45 | 48 | 48 | .550 |
| Fixed | U | 37 | 43 | 45 | 48 | 48 | .566 |

| Free Top 5 | Wins | Losses | Difference, pp | 95% scenario bootstrap, pp |
|---|---:|---:|---:|---:|
| A − T, primary | 11 | 0 | +15.28 | [8.33, 22.22] |
| C − T | 3 | 0 | +4.17 | [0.00, 9.72] |
| A − C | 8 | 0 | +11.11 | [5.56, 18.06] |
| U − A | 3 | 0 | +4.17 | [0.00, 8.33] |

The paired percentile bootstrap resamples whole scenarios 10,000 times. Grouping by six families instead gives [11.11, 19.44] pp for A − T. Both describe variability in this deliberately balanced synthetic set. Templates are shared, and there is no sampling frame of real bugs.

For A versus T, 20 reports changed membership, each by one slot. Twelve observed targets entered and none left (candidate difference +16.67 pp, interval [9.72, 23.61]). The new targets ranked in the first ten, including one at rank 10. Only sparse reports improved at Top 5 (0 to 11 of 24). Detailed reports remained at 23/24 and local controls at 22/24. One control slipped from rank 7 to 8. At fixed membership the Top-5 difference was zero. Four detailed reports improved to rank one. On 48 downstream reports, 42 had the entry among the three text seeds. From those seeds C reached 8 targets, A reached 28 and U reached 36, before applying the output budget.

### Directed route accuracy

| Arm | True | False | Missed | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| C | 4 | 0 | 20 | 100% | 16.67% |
| A | 15 | 1 | 9 | 93.75% | 62.50% |
| U | 20 | 6 | 4 | 76.92% | 83.33% |

Against one observed profile, A recovered 4/4 direct calls, 3/4 config routes, 3/4 resource routes, 1/4 exception routes, 2/4 injections and 2/4 aliases. Additional links alone yielded 11 true and one false link. The exact ReadFailure match led to StockPageArchive while the actual ShardRouter threw its subclass. DeliveryForm caught a superclass with no exact throw site. Two computed resource or alias names were unresolved. A abstained on four conflicting matches and one unqualified injection. U recovered five more routes at the cost of five more false links. A false link for a particular execution can be valid in another profile.

A single C1 wall-clock run took 9.89 s. Parsing including Java startup and source-mode compilation took 3.44 s, document indexing 0.158 s, joining extracted facts 0.003 s, text scoring 0.853 s and ranking all arms 0.042 s. Preparation through prediction lock took 4.75 s including these phases. Java execution and evaluation took 5.14 s. This is a small local timing sample.

## Post hoc sensitivity checks

The twelve generated history methods per scenario could fill the entire budget. [C2](ROBUSTNESS.md) removed all 288 such methods after seeing C1, leaving 96. The 48 terminal observations and extracted edges stayed identical. T recovered 14/24 sparse targets in 12. Free Top-5 counts became 56, 59, 66, 69 for T, C, A, U. A − T was +13.89 pp (10 wins, 0 losses, [6.94, 20.83]). At fixed membership A improved from 56 to 60 (+5.56 pp, [1.39, 11.11]). Thus the split between candidate generation and ordering depends on the distractors. Local-control MRR fell from .604 to .528 in A. U reduced control Top 3 from 24 to 21.

Switching a hidden setting or profile changed the observed leaf in all four applicable scenarios with static results held fixed. U placed both alternatives in the first two slots for three sparse queries, in each case with the initial truth second. The config case missed both because the entry was outside the seeds. A abstained on those ambiguous edges. A larger Top-k count does not resolve dispatch. Reversing the query order and replacing every ID preserved all 72 predictions after remapping. C2 reuses C1 reports and supplies no independent replication.

## Provenance and interpretation

All scripts, source templates, resources and reports were created for this synthetic experiment. No external code corpus, issue data or third-party assets are bundled. PyYAML (MIT), Python (PSF license) and OpenJDK (GPLv2 with Classpath Exception) are external runtime dependencies. No new license is assigned here. The base repository declares no license in its root metadata. This directory was developed independently of its source code. The comparison uses a direct static call baseline and does not execute or assess Joern itself.

Base Git tree comes from commit `f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8`. Local experiment checkpoints, separate from publication history, are `a238cfe9c26eb043b1a2964f4684c243c829d607` for the protocol and `13177bf93d15cd7f460e4e7e98463bdfac2eb6b8` before execution. Protocol SHA-256 is `3eee96d381ade6881c4105b62510d9fe96cde8d4f2ccfc8bf16aed522ef70b2f`. [Reference results](reference.json) include output hashes, arm totals, paired effects, timings and profile checks. Compare hashes on the tested runtime. Timing will vary.

In the replay folder inspect `freeze.json`, `prediction-lock.json`, `predicted/edges.json`, `predicted/predictions.json`, `trace.json`, `edge-audit.csv`, `cases.csv`, `summary.json` and `runtime.json`. Rank 13 denotes a miss, seed rank 0 means no entry seed. The thinner replay is in `build/checks/thin`. `check.py` verifies budgets, recomputes headline metrics and checks label and prediction invariants.

**Next test.** On a separate, licensed pre-fix corpus, freeze a candidate expansion rule for literal bindings. Evaluate one extra candidate per report against a text-only replacement under equal budgets. Audit false routes and displaced targets before considering any production integration.
