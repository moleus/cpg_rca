# Does full-project flow improve method localization?

**The frozen model missed the target.** Flow put a changed method in the first ten for 4 of 9 eligible reports (44.4%). The prespecified 80% target required 8. Initialized and context found exactly the same four reports. Across all 91 reports, flow and context also had identical Top 10 membership. Adding full-project paths changed ranks but yielded no additional Top 10 hit over the refitted control.

[Protocol](../thirteenth-project.md) · [Frozen eligibility](https://github.com/moleus/cpg_rca/commit/ff9a3696e37ca98737167973b3d2fc36a8e29060) · [Paired projections](https://github.com/moleus/cpg_rca/commit/bc177b7cc45f439b5580b305b8bf05ce2a18a46c) · [Fitted results](https://github.com/moleus/cpg_rca/commit/8e9ae2da01c427750a880ffcc50ab1962afc0346)

## Primary comparison

The unit is one Jira report and its linked patch. A hit requires at least one uniquely identified pre-fix method edited by that patch. Ties take the worst rank. A report without such an edit remains a miss. The edit can be incidental to the actual failure. These data do not establish which binary ran or the runtime cause.

The models trained on 144 historical primary reports from 30 repositories, with 1,624,032 candidate occurrences and 688 edited-method labels. Every candidate contributed to fitting. The 13 new repositories and their reports were held out. Initialized is the historical prior on the expanded pool. Context refits with method, file, name and root features. Flow adds path and competition features. All three use a prior that already contains graph information. This comparison isolates the incremental value of the added features in the frozen ranking procedure.

| Population | Reports | Required | Initialized | Context | Flow | Flow wins / losses vs initialized | vs context |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Primary** | **9** | **8** | **4** | **4** | **4** | **0 / 0** | **0 / 0** |
| Unique primary | 9 | 8 | 4 | 4 | 4 | 0 / 0 | 0 / 0 |
| Outside frame filenames | 8 | 7 | 3 | 3 | 3 | 0 / 0 | 0 / 0 |
| Clean | 89 | 72 | 28 | 27 | 27 | 2 / 3 | 0 / 0 |
| Full intake | 91 | 73 | 28 | 27 | 27 | 2 / 3 | 0 / 0 |

Only the primary row decides the target. Outside excludes IVY-59 because a frame already names an edited file stem. Neither subgroup changes the conclusion. Nine reports across five repositories give little precision for generalizing to other projects. Identical Top 10 decisions do not establish model equivalence.

| Primary model | Top 1 | Top 3 | Top 10 | MRR@30 |
|---|---:|---:|---:|---:|
| Initialized | 1 | 1 | 4 | 0.194 |
| Context | 0 | 2 | 4 | 0.171 |
| Flow | 0 | 2 | 4 | 0.157 |
| Distance | 1 | 1 | 4 | 0.188 |
| Stored | 2 | 3 | 4 | 0.306 |
| Supplied | 2 | 3 | 4 | 0.310 |
| Hard receiver filter | 1 | 3 | 4 | 0.213 |

Stored and supplied moved some already-correct edits up the list. Neither added a primary Top 10 hit. The hard filter left four primary reports without any eligible edited method.

## What happened on each primary report?

A receiver path here is a positive path of at most 24 edges from an edited method under the expanded roots. The denominator in the last column is the number of edited methods.

| Report | Candidates | Initialized | Context | Flow | Receiver paths |
|---|---:|---:|---:|---:|---:|
| HTTPCLIENT-1224 | 4,773 | 4 | 2 | **2** | 3 / 3 |
| HTTPCLIENT-1340 | 5,380 | 240 | 209 | 262 | 0 / 3 |
| HTTPCLIENT-2364 | 6,779 | 22 | 24 | 23 | 0 / 1 |
| HTTPCLIENT-856 | 2,139 | 5 | 4 | **3** | 1 / 1 |
| IVY-257 | 2,538 | 2,538 | 1,248 | 1,259 | 0 / 1 |
| IVY-59 | 1,496 | 4 | 4 | **4** | 1 / 1 |
| JDO-246 | 23,324 | 653 | 644 | 599 | 0 / 2 |
| PARQUET-363 | 6,257 | 105 | 48 | 30 | 2 / 3 |
| TINKERPOP-3120 | 18,913 | 1 | 2 | **4** | 1 / 1 |

All nine have a matched logger and all 16 edits have unique declarations. Four misses have no receiver path even without a depth limit. The fifth illustrates competition among reachable methods. [PARQUET-363](https://github.com/apache/parquet-java/commit/f203d809d7b94501a2e5409c667ba86206480f90) has witnesses of 24 and 22 edges from the GroupType and ParquetFileWriter constructors. Both traverse field stores and loads. Removing the horizon reaches the third edit too. Flow moves the best edit to 30. Even a perfect selector restricted to reachable edits could cover at most 5 of the 9 reports with this receiver graph. The fitted model leaves unreachable candidates in the pool.

[TINKERPOP-3120](https://github.com/apache/tinkerpop/commit/074508c316dcd6028d973bb242de9eeb574b80bb) gains a 13-edge route from WebSocketAuthorizationHandler.channelRead under expanded roots. That restores a Top 10 hit under hard filtering. Initialized already ranked the edit first. In [JDO-246](https://github.com/apache/db-jdo/commit/2c114e943f7a8cea939a84c6ccb5092deccf760c) both edited methods are TCK tests in VariableInResult. The historical production-path rule admits this layout. We retained the report and its original labels.

[All ranks](results/choice/thirteenth/cases.csv) · [Groups](results/choice/thirteenth/groups.csv) · [Coefficients](results/choice/thirteenth/coefficients.csv) · [Top 10 methods and features](results/choice/thirteenth/top.tsv)

## Beyond the primary group

Across all 91 cases, the only gains over initialized were IVY-159 (22 → 10) and TINKERPOP-1335 (19 → 7). The losses were JCS-32 (5 → 21), RAT-524 (10 → 38) and TINKERPOP-3001 (8 → 11). Context made the same five membership changes. Top 1 was 13 for initialized, 9 for context and 10 for flow. MRR@30 was 0.190, 0.168 and 0.172 respectively.

An exploratory comparison across the 84 reports with a ranked edit finds 37 better ranks, 18 worse and 29 unchanged for flow versus context. None crossed position ten. Counting only the direction ignores how far a method moved. In a two-sided sign permutation of the 13 repository totals of wins minus losses, 512 of 8,192 assignments were at least as extreme (p = 0.0625). This secondary observation supplies no evidence of an extra Top 10 hit.

The three middle score columns count Top 10 hits over the whole repository intake. A dash in the last column means no primary report.

| Repository | Intake | Initialized | Context | Flow | Primary flow |
|---|---:|---:|---:|---:|---:|
| ant-ivy | 9 | 2 | 3 | 3 | 1 / 2 |
| any23 | 3 | 2 | 2 | 2 | — |
| chemistry-opencmis | 1 | 0 | 0 | 0 | — |
| commons-jcs | 3 | 2 | 1 | 1 | — |
| creadur-rat | 4 | 2 | 1 | 1 | — |
| db-jdo | 3 | 0 | 0 | 0 | 0 / 1 |
| httpcomponents-client | 14 | 3 | 3 | 3 | 2 / 4 |
| httpcomponents-core | 8 | 1 | 1 | 1 | — |
| jackrabbit-filevault | 20 | 8 | 8 | 8 | — |
| mina-ftpserver | 3 | 1 | 1 | 1 | — |
| orc | 5 | 2 | 2 | 2 | — |
| parquet-java | 8 | 1 | 1 | 1 | 0 / 1 |
| tinkerpop | 10 | 4 | 4 | 4 | 1 / 1 |

## Where evidence runs out

The [input screen](../thirteenth-inputs.md) started with 6,234 fixed Jira bugs across 17 prefixes. Of 263 descriptions with recognized logs, 130 had a unique link and 129 passed chronology. The production-change rule retained 91 distinct parents across 13 repositories. HTTPCLIENT-1498 and HTTPCORE-353 shared normalized log tokens and remain only in the full intake. Nine of the 89 clean cases passed strict off-stack eligibility. All nine passed the internal repeat check.

* **Labels.** The 91 reports provided 235 pre-fix edited methods on 84 reports. All 235 mapped uniquely to declarations containing expressions. The historical pool retrieved 151 of them. Expansion retained all 85,485 historical candidates, added 511,984 methods and had zero unmatched historical entries. All seven reports without a label remain in the denominator. The old-line rule misses new methods or constructors in JCRVLT-55, ORC-677 and PARQUET-1741, initializers in IVY-64, RAT-512 and JCRVLT-489, and Maven parameter metadata in JDO-731. [ORC-677](https://github.com/apache/orc/commit/b36b0911f4a24d36409e8aee6b640cafd4265cde) adds a compatibility constructor. [RAT-512](https://github.com/apache/creadur-rat/commit/d1dd3d8196cdb08e0352d62bb21aea2006ade27b) changes a PDF mapping in a static initializer.
* **Observations.** The descriptions yielded 904 accepted log lines, 784 distinct within their reports. Of 45 reports containing an ERROR or FATAL, six had accepted lines on both sides of the first such message and two had timed lines on both sides with the error itself timed. No accepted line exceeded the ingestion limit of 2,000 characters. These counts describe the available text. They cannot establish completeness, execution order or request identity.
* **Seeds.** A logging method matched in 33 reports and a stack method in 34. In 41 reports neither matched. Raw frame lines added input in two of those 41, leaving 39 with no observation of any of the three kinds. Neither extra report acquired a receiver seed. An exact-line traversal and a receiver traversal use different roots.
* **Reachability.** Among 84 labelled reports, 35 lacked receiver seeds, seven more had seeds but no receiver route at any depth, one had only a longer route and 41 had a route within 24 edges. The longer route belongs to HTTPCORE-353, already excluded from the clean group. Six of seven unlabelled reports also lacked seeds. The hard receiver filter left only 17 reports with an eligible edit in the expanded view and found 12 in the first ten, gaining one and losing 17 against initialized.

### Same graph, expanded observations

The prior view takes the first six matched loggers and ten matched stack methods. The all view adds all matches and raw frame positions. Inputs expanded in 37 reports. The log or frame-call node counts changed in 15. The paired graphs have the same digest, method identities, manifest and compiler fingerprint for every parent.

| Measure | Prior roots | Expanded roots |
|---|---:|---:|
| Log nodes | 265 | 348 |
| Frame calls | 3,171 | 4,030 |
| Exact frame nodes | 0 | 508 |
| Reports reaching an edit via exact traversal | 20 | 31 |
| Reports / edits reached via values | 39 / 72 | 40 / 75 |
| Reports / edits reached via receiver | 40 / 79 | 41 / 82 |
| Reports / edits reached via unbounded receiver | 42 / 88 | 42 / 90 |
| Primary Top 10 with hard filtering | 3 | 4 |

For the primary group the number of reached receiver edits rose from 5 to 8, across four then five reports. None of the six soft diagnostics changed Top 10 membership there. Additional exact-line evidence can identify reachable code without resolving which upstream value was wrong.

[Inputs](results/thirteenth/inputs.csv) · [Coverage](results/thirteenth/coverage.csv) · [Expanded evidence](results/thirteenth/expanded-inputs.csv) · [Paired comparisons](results/thirteenth/paired.csv) · [Group gate totals](results/thirteenth/thirteenth-gate.csv)

## Compiler and variable coverage

Each view processed all 65,278 regular Java file occurrences in the 91 parent trees. Counts include repeated source across parents. Each view contained 597,469 method declarations, 560,895 with bindings, 13,409,686 nodes and 18,149,154 edges. All 91 builds completed in each view. These are source-analysis completions. A complete parse inventory can contain diagnostics.

The 74 syntax diagnostics all occurred in ten TinkerPop trees. A separate parse-only pass matched every diagnostic to a Maven archetype resource with the literal package placeholder `package ${package}`. All files were retained. Another 1,108,728 diagnostics arose during attribution with an empty dependency classpath. Source-only attribution leaves many names and dependencies unresolved. No evaluated repository code ran.

### Representation checks

* Excluding `src/it` from the production mask left all 40 method occurrences under that path in the candidate pool. Four changed production status relative to the legacy predicate. No report was removed after freezing eligibility.
* The expanded `logInfo` vocabulary matched zero extra calls here. One matched logger method in FTPSERVER-169 lacked a recognized call.
* Of 3,699,272 explicit invocation and construction sites, 1,750,699 resolved to source, 938,601 had another executable symbol and 1,009,972 remained uncertain. Every site was visited. Of 31,533 recovered visits, 31,532 came from initializers and one from an enclosing expression. They comprised 20,244 method calls and 11,289 constructions. One bound to source and 31,532 remained uncertain. These are coverage counters. The ranking comparison holds the corrected representation fixed.

[Duplicate diagnostics](results/thirteenth/diagnostics.csv) occurred in 39 parents. Those same 39 had unbound methods and variables. The 52 others still contributed 470,406 uncertain calls. To distinguish co-occurrence from actual file overlap, a [separate probe](../atlas/thirteenth_losses.py) collected conflicting top-level types in the three JDO parents. It retained original file order and reproduced the published graph digests.

| JDO parent | Conflicting types | Unbound methods in conflict files / total | Recovered visits in conflict files / total | Uncertain calls in conflict files / total |
|---|---:|---:|---:|---:|
| JDO-246 | 1,017 | 10,270 / 10,270 | 9,307 / 9,307 | 47,436 / 49,214 |
| JDO-700 | 1,719 | 25,432 / 25,432 | 21,486 / 21,486 | 117,527 / 117,948 |
| JDO-731 | 31 | 369 / 369 | 7 / 7 | 7 / 1,543 |

These [three parents](results/thirteenth/jdo.csv) account for 30,800 of 31,533 recovered calls. JDO-700 includes four copies of javax.jdo.PersistenceManager under api, api11, api2-legacy and api2. Combining multiple source layouts in one compiler task makes declarations compete. File overlap does not determine the deployed module or prove why JDO-246 missed.

### Declaration and path checks

| Syntax scope | Parsed declarations | Mapped to own node | No indexed element |
|---|---:|---:|---:|
| Local | 638,368 | 608,034 | 30,334 |
| Parameter | 588,879 | 552,151 | 36,728 |
| Field | 251,786 | 217,714 | 34,072 |
| Total | 1,479,033 | 1,377,899 | 101,134 |

Zero trees had ambiguous elements or an indexed element without its graph node. Mapped fields split into 78,700 static and 139,014 instance fields. An additional 1,801 parameter nodes had no one-to-one syntax match. The graph recorded 4,011,814 bound accesses and 184,252 unbound accesses (142,542 reads and 41,710 writes). This cannot count references omitted before node creation.

The audit checked 940 edit and traversal records (235 edits × two views × two modes). Of the 82 expanded receiver witnesses, 39 pass a parameter node, 18 an instance field, eight a local and none a static field. These counts can overlap. A shortest witness can bypass a declaration node or contain an unresolved receiver transfer. Fifteen included such a transfer. A witness establishes a possible path under this model.

The separate loop observer added 26,580 carry and 10,912 skip links for its diagnostic walk only. Across all methods it newly reached nine and shortened 24 routes in the prior view, then newly reached ten and shortened 25 in the expanded view. **None of the 470 edited-method comparisons changed.** The 48 executions of the laboratory loop model include a blocked case whose apparent skip route is infeasible at the tested inputs. Loop distances never entered either fitted model.

[Declaration counts](results/thirteenth/variable-census/cases.csv) · [Path witnesses](results/thirteenth/variable-census/paths.csv) · [Loop comparisons](results/thirteenth/variable-census/loops.csv) · [Five programs](results/thirteenth/variable-census/controls.csv) · [24 paired loop trials](results/thirteenth/variable-census/loop-controls.csv)

## Reproduction

The cloud run used JDK 21.0.13 with annotation processing disabled and one numerical thread. The [input protocol](../thirteenth-inputs.md) describes the mirrors and extraction. In each view the worker verified Java manifests and Git blob identities. Both the extraction and the independent replay checked 1,274 diagnostic ranks. A second fit with PYTHONHASHSEED 8317 reproduced all four output files byte for byte against seed 0. The Perl reader checked the 91 memberships, 2,730 published scores and 126 group rows. The [full-pool check](thirteenth_choice_check.py) reconstructed the scores from the published coefficients, used cumulative tie counts and verified the complete Top 10 membership across every candidate.

From graph-atlas, with the numerical environment from the protocol, the published results can be checked without rebuilding project graphs.

```sh
set -eu
perl atlas/ninth_gate.pl --thirteenth whole/results/thirteenth prior all | cmp - whole/results/thirteenth/thirteenth-gate.csv
perl atlas/choice_check.pl thirteenth
(cd whole && python -B ninth_replay.py --thirteenth && python -B thirteenth_choice_check.py)
```

With the cloud mirrors, graph streams, W, RUN and WHOLE_CLASSES retained, the diagnostics can also be regenerated. Use ATLAS_INTAKE=thirteenth, PYTHONHASHSEED=0 and the unmodified compiler order.

```sh
python -Bm atlas.thirteenth_losses "$W" diagnostics | cmp - whole/results/thirteenth/diagnostics.csv
python -Bm atlas.thirteenth_losses "$W" jdo | cmp - whole/results/thirteenth/jdo.csv
```

[Graph fingerprints](results/thirteenth/graphs.csv) · [Method matrix](results/thirteenth/methods.tsv.xz) · [Edited methods](results/thirteenth/targets.tsv.gz) · [Prior audit](results/thirteenth/prior-audit.csv) · [Expanded audit](results/thirteenth/all-audit.csv)
