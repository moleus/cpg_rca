# Complete Java graphs and held-out method rankings

The [plan](twentieth-inputs.md) fixes the two orders and the primary population. See [acquisition and overlap](twentieth-acquisition.md) for all 43 repositories. Of the 39 linked reports from 16 projects, 28 come from 11 separate projects after the family audit. Counts below describe pre-fix snapshots. Overlap between successive revisions makes file and access counts unsuitable as independent observations.

## Coverage before evaluation

The [graph receipts](https://github.com/moleus/cpg_rca/commit/c628fcd73a58447ee34ce6cfaff8446fcfb51eba) precede the [sealed predictions](https://github.com/moleus/cpg_rca/commit/00f301fe99b4b5592bf61db535314d85e5d2043c). Both views have identical topology, declaration and access counts and graph digests on every snapshot. The prior view restricts observed log and frame anchors. Both keep every source path and method. The ranking input contains 1,556,961 candidates per order over 39 reports. The distant policy promotes 1,125,414 rows and retains the rest in the pool.

* The [file inventory](results/twentieth-inventory.csv) covers 334,227 entries. All 12 symlinks resolve. There are 135,937 regular Java paths, 14,720 native, 848 additional JVM, 25,038 scripts and 157,672 other files. The [file graph](whole/results/twentieth/file-graph.csv) ties each snapshot to its Java graph. Non-Java file membership alone establishes no executable edge across languages.
* In [both Java views](results/twentieth-graph-stages.csv), each of the 135,937 Java paths is accounted for, including tests and examples. There are 1,556,961 method declarations, 1,549,117 bound methods, 35,301,046 nodes and 48,640,669 edges per view. The frontend recorded 665 parse diagnostics and 936,774 attribution diagnostics. Method identity and binding remain separate checks.
* All 8,492,007 explicit invocation sites were visited. 3,910,273 resolved to a method in the graph, 3,793,833 to another executable symbol and 787,901 remained uncertain. Missing bindings can hide possible paths.
* The broader view locates 34 log methods and 224 frame methods, with 127 log calls, 3,643 calls or throws in frame methods and 491 expression nodes on exact frame lines. There are [17 reports without either kind of root](type-anchors.md). A large number of locations in a single stack cannot repair a different report.

## Variables and values

| Declaration kind | Graph nodes | Bound reads | Bound writes |
| --- | ---: | ---: | ---: |
| Local | 1,669,222 | 4,491,296 | 513,281 |
| Parameter | 1,434,228 | 2,275,722 | 30,619 |
| Instance field | 383,976 | 2,097,091 | 564,614 |
| Static field | 273,831 | 965,914 | 285,941 |

These are compiler symbols and explicit access nodes. For example, a local initializer can create an assignment edge without a separate write node. The syntax census counts 3,762,205 declarations before attribution. The census found 6,052 local, 5,687 parameter and 1,975 field declarations without symbols. The graph's 1,434,228 parameter nodes include 1,421,462 matched to pre-attribution declarations and 12,766 counted separately by the compiler overlay. The syntax inventory contains 1,427,149 parameter declarations. Extra nodes cannot compensate for a missing binding. Every uniquely attributed source variable in this census had a graph node.

There are 11,224,478 bound accesses and 804,704 without a declaration, including 718,866 reads and 85,838 writes. The [initializer recovery](whole/Coverage.java) emits one unbound write for each of 6,431 initializers without a symbol. It keeps the incoming value while the outgoing declaration link is missing. The other producer, [variable access](runtime/VariableGraph.java), can emit an unbound write when a variable symbol is available but its declaration is absent from the source index. The three NetBeans revisions account for 84,337 unbound writes, of which 5,400 were recovered initializers. Counts of accesses require a separate check of variable identity and the methods that actually read the value.

The graph contains 2,987,631 assignment, 3,935,415 argument, 3,063,005 load, 850,555 store, 4,501,555 receiver and 3,496,929 return edges. A local variable can reach another method via a parameter, a returned value, a captured reference or mutation of a shared object. Static state is one possibility. A receiver path can include imprecise aliases, and a static path cannot identify the input, ordering or values in the incident.

## Rank and retention

Both orders missed the [predeclared threshold](twentieth-inputs.md). The [paired scores](whole/results/twentieth/evaluation/summary.csv) count the best direct edit at the worst position of its tie, including misses for reports with no label. The blind replay reproduced all 78 receipts before grading. The three primary reports come from two projects. This sample is too small to estimate generalization reliably.

| Population | Reports | Registered hits | Distant hits | Hits required for 80% |
| --- | ---: | ---: | ---: | ---: |
| Difficult, separate, strict, off stack | 3 | 1 | 1 | 3 |
| Separate, strict, off stack | 5 | 2 | 1 | 4 |
| All audited separate projects | 28 | 10 | 8 | 23 |
| Related projects | 11 | 3 | 1 | 9 |
| All linked reports | 39 | 13 | 9 | 32 |

All three difficult reports had a positive call distance of at least three. There were no primary reports without such a path. Removing within-project repeats and applying the earlier ownership rule each left the primary result unchanged. No report crossed into the first ten. AXIS-1966, AXIS-2033, GUACAMOLE-1146 and GUACAMOLE-67 left it. The rule promotes by source role and graph distance, which are available before evaluation. Actual difficulty depends on the unknown answer. The rule cannot safely assume every incident is distant.

| Primary case | Edited methods | Nearest call distance | Nearest receiver-aware distance | Registered rank | Distant rank |
| --- | ---: | ---: | ---: | ---: | ---: |
| GUACAMOLE-942 | 1 | 6 | absent | 185 | 178 |
| GUACAMOLE-944 | 7 | 4 | absent | 25 | 25 |
| HAWQ-1215 | 3 | 4 | 3 | 1 | 1 |

All eleven edits received priority. In the two misses, 3,283 of 3,347 and 3,351 of 3,516 methods shared that priority. Filtering by a receiver path would eliminate both answers. HAWQ-1215 changes how column types travel through fragment metadata into the reader. Two edits have instance-field store/load paths. One ends at an operand and the other relies on an unresolved receiver. The third has no receiver path. Neither a ranking hit nor the existence of these static routes identifies the production value.

The [stage table](results/twentieth-losses.csv) separates report counts from edit counts. All 111 direct edits in 34 reports resolve to unique declarations with expressions and appear in both full rankings. Five reports have no pre-existing directly edited method. These include an added constructor in JXPATH-85, documentation in CODEC-207 and a dependency/import correction in HAWQ-1427. The historical retrieval step retained 80 edits in 22 reports. Intersecting that pool with a receiver path of at most 24 steps retained 11 edits in five reports. Applying this intersection would remove every correct candidate in 29 otherwise mapped reports. The full pool preserves all of them.

## Which paths exist

Call distance uses a mixed walk along callers and callees from the observed methods. It does not reconstruct a single feasible thread. The receiver-aware walk starts at log calls and frame activity and follows incoming value and control edges, including receiver approximations. It does not prove a particular value was read. [The search](whole/Extra.java) only reports **positive** distances. A seed method is already visited at zero and lacks a positive call distance. Counting these seeds as disconnected would misclassify 16 of the 17 apparent data-only edits.

| Direct edits | Count |
| --- | ---: |
| Observed method itself | 17 |
| Outside the roots, both positive paths | 13 |
| Outside the roots, call only | 40 |
| Outside the roots, receiver-aware only | 1 |
| Outside the roots, neither | 40 |

The single receiver-only off-root edit is GUACAMOLE-2052, ID 2943, at four steps and ranks 233 and 177. It is outside the difficult primary panel. Of 30 positive receiver-aware paths in the full view, 16 are one step long. Twelve include an unresolved receiver. Seven contain a parameter declaration and seven an instance field. The recorded shortest paths contain no local or static declaration nodes. This is a property of the selected witnesses. The inventory above includes both. Removing receiver edges leaves 27 positive paths. A first-log-only cut retains a route to an edited method in just 3 reports, a stack-only cut in 14 and all roots in 16. The [witness checks](atlas/twentieth_losses.t) reconcile path lengths and transfers across 444 records and check the distance distribution against the graded rows.

### Where the data paths start

[Changing only the starting observations](whole/results/twentieth/context/edits.csv) reproduces the combined minimum distance for every edit in five pairs of views. Of 94 edits outside the original roots, 13 in seven reports are reachable from stack frames alone. One additional edit, MYRIAD-135 method 405, has a path from the logs alone. Neither ERROR/FATAL alone nor the first or last accepted line alone reaches any of those 94 edits. A broader bracket parser reaches NETBEANS-586 method 290638 at depth 24, already reachable from the stack at depth seven. The only off-root edit with a data path and no call path, GUACAMOLE-2052 method 2943, is reached from the stack. These are counts of static possibilities within 24 edges. The original ranks stay fixed.

Among 13 registered hits, a [method-level join](whole/results/twentieth/context/overlap-summary.csv) finds six reports with a data path to any edit but only four with a path to the exact edit ranked in the first ten. The stack alone covers all four. Logs alone reach none of the 18 edited methods in the registered top tens. Therefore a mandatory positive data path would lose existing hits.

For production candidates outside the roots, the [depth sweep](whole/results/twentieth/context/depth-curve.csv) reaches 59,061 methods at depth 12 and 166,614 at depth 24, with the same 14 edits in eight reports. When control methods are matched within a report on role, production status and call distance, their expected number of reports with a path at depth 24 is approximately 7.55. All 120 simultaneous intervals include zero. These controls give little support for promoting every reachable writer or excluding everything beyond a chosen depth.

## What the patches change

The [patch ledger](results/twentieth-mechanisms.csv) records a possible mechanism from the pinned change in 32 reports. Seven remain unassessed. These notes were made after predictions were frozen. They describe interventions, with no causal ground truth from a production trace. The [body check](whole/results/twentieth/substance.csv) found 100 earlier bodies absent from the changed file, six preserved bodies with changed declarations and five unchanged declarations under token normalization. All top-ten label hits in both orders passed the body-absence check.

Three controlled [fragment tests](atlas/storage_trial.py) separate missing keys in local state, stale reads of shared state and a missing destination in a copy constructor. They replay the same synthetic inputs on each side of the change and do not enter the ranking. The live-view case fixes the ordinary listing branch and varies when the sole entry is removed relative to reading the view and collecting IDs. The recorded query size is a sentinel for an attempted call. No database or project service is run.

## A diagnostic lost during log extraction

[Scanning the pinned fields](results/continuations.csv) of 337 reports (228 earlier, 70 in panel 19 and 39 here) found one report with a contiguous block of nonempty `###` diagnostics after an accepted log line. GUACAMOLE-942 has six such lines. Its accepted error line identifies a generic handler. The continuation identifies `ConnectionMapper.xml`. This is a retrospective check of a miss, with no change to the original input or score.

The [source check](atlas/mapper_path.t) at `f00f6d6935a62797751cc77c95bf5dd624f8932b` matches all three database variants of the resource, the Java mapper interface and its inherited `selectReadable` declaration. Each statement uses the named identifiers collection. In `AbstractGuacamoleTunnelService.java` the method reads the instance field through a live values view on line 627, checks for emptiness on 628, collects identifiers on 639 and passes them to the mapper on 643–644. The evidence supports a possible route from shared state through a local collection to a mapped statement. No trace identifies the executed statement, the timing of a concurrent removal or an exception path back to that handler. One match cannot establish a general ranking benefit.

## Reproduction

Run from the atlas root with the archived inputs in W. The stage checks reconcile the syntax, symbol, call, access and file totals independently for each report.

```sh
set -o pipefail
shasum -a 256 -c results/twentieth-lock.sha256
shasum -a 256 -c whole/results/twentieth/seal.sha256
perl atlas/file_graph.pl --twentieth "$W/twentieth" | cmp - whole/results/twentieth/file-graph.csv
perl atlas/graph_stages.pl | cmp - results/twentieth-graph-stages.csv
perl atlas/twentieth_losses.pl | cmp - results/twentieth-losses.csv
perl atlas/twentieth_losses.pl details | cmp - results/twentieth-losses-cases.csv
prove atlas/twentieth_losses.t
perl atlas/continuations.pl "$W" | cmp - results/continuations.csv
TWENTIETH_INPUTS="$W/twentieth" prove atlas/mapper_path.t
```
