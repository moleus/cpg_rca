# Whole-source graph replay

This directory contains the cloud builds, numerical projections, tests and independent rank checks. An issue report links observations to a pre-fix Git tree and a subsequent code change. It need not contain the complete application log or identify a single request. A source route can include unexecuted statements. The primary metric counts a report once when an edited method ranks in the first ten. The initializer includes earlier graph features, so the comparisons below measure the additional effect of this whole-source traversal.

| Comparison | Inputs | Purpose |
|---|---:|---|
| [Historical](HISTORICAL.md) |313|Selected files, production files and all sources with fixed candidates|
| [Eighth](EIGHTH.md) |28|Full source, example proof and [additional edges](DETAIL.md)|
| [Ninth](NINTH.md) |215 including 32 primary|Prespecified transfer rule over all methods|
| [Tenth](TENTH.md) |180 including 41 primary|Separate prespecified distance rule on 11 more projects|
| [Eleventh](ELEVENTH.md) |313 including 45 primary|Evidence from pre-existing tests|
| [Twelfth](TWELFTH.md) |178 including 26 primary|Source terms, data paths and input coverage|

New intakes use the complete list of matched methods in the all projection. The prior projection preserves the first six matched log methods and ten stack methods for comparison. Neither projection limits the Java file list. The [frozen datasets](../atlas/legacy-production.txt) keep their original logging vocabulary. For new intakes the graph worker also recognizes logInfo within matched methods. It records the number of these calls, matched declarations owning at least one recognized call, and matched declarations owning none. Multiple matches in one declaration count once in the last two measurements. A matching name alone gives no proof the call ran.

The [twelfth diagnostic](TWELFTH.md#two-checks-of-data-quality) found eight reports with matched logger methods but zero logging calls. Its isolated replay recovered 37 starting nodes. Rebuild with `sh whole/build.sh` in a fresh cloud RUN and execute `python -Bm unittest test_whole` in whole. The paired test checks the legacy vocabulary, exact name, method scope, producer reachability and stable graph digest.

The 15 Sqoop examples are included in the 28. The [89 project-balanced controls](SAMPLE.md) are included in the 313. Do not pool overlapping groups. [Build limitations](RECOVERY.md), [depth and feasibility](EXTENDED.md), [site shuffles](PLACEBO.md), [edge ablations](EDGE.md), [line alignment](VERSIONS.md), [evidence loss](OBSERVATIONS.md), [unobserved roots](ROOTS.md), [patch lines](LINES.md), [learned rankers](CALIBRATION.md), [paired inference](INFERENCE.md) and [method inventory](PACKS.md) address separate questions.

[Source census and three missing semantic distinctions](INVENTORY.md) · [Observed context in 395 Jira descriptions](CAPTURE.md) · [Matched windows](WINDOWS.md) · [Exact file and method controls](CHANCE.md)

For 736 different Git snapshots the Java manifests account for 1,071,190 file occurrences. Graph completeness is limited by the compiler's environment and the recorded relationships. Neither the ninth primary transfer test (11 to 11 of 32) nor the tenth primary distance test (12 to 11 of 41) establishes an improvement. The input controls distinguish error-only messages from all available evidence. These snapshots are not guaranteed deployed versions.

## Quick checks

Use Python 3.13 for the numerical checks. The complete run uses NumPy 2.3.5. No network, external Git clones, JDK, fitted model or original Jira text is required for the numerical checks. A full replay from source uses JDK 21, the parent atlas dependencies and the cached inputs described in each protocol. Use Python with assertions enabled.

```sh
python3 -B audit_dump.py
python3 -B offline.py --full
python3 -B report.py /tmp/whole-graph.html --tenth
```

Use --jobs 4 to run independent checks concurrently. Omit --full when NumPy is unavailable. The standard library mode checks the historical inputs, method projection bundles, published rank tables, heuristic scores and path and line checks, and reads the summarized controls. Full mode additionally recomputes distance, rank and tie metrics for all original and randomized ninth projections and checks the matched learning tables. It does not retrain the models. The checker works in a temporary copy and can use around 800 MB of scratch space. It verifies regenerated result tables, comparing the decoded streams for compressed tabular output. Report generation embeds data locally. Links to the external source browsers require a connection.

To export a clean Git revision, use bundle.py with a destination zip and the generated HTML file as arguments. The default bundle includes the code, atlas reference tables, numerical projections, report, revision and checksums. The --compact flag includes the report and the whole CSV tables only. External project code, raw Jira records and build inputs from previous project stages are excluded. The complete example below is the one published full graph. The rest are compressed method and path projections, with the original graph digests and scripts to rebuild them.

## First source checkpoint

[Plan](PLAN.md) · [Sqoop build checks](results/sqoop-build.csv) · [Method ranks](results/sqoop-ranks.csv) · [Paired results](results/sqoop-summary.csv) · [Paths](results/sqoop-paths.tsv.gz) · [Features](results/sqoop-features.tsv.gz) · [Evaluation targets](results/sqoop-targets.tsv.gz)

First checkpoint, 15 Sqoop parents in the eighth cohort. All 8,483 Java blobs across the snapshots were read and parsed. They contain 66,801 explicit methods, 1,602,626 value nodes and 2,047,086 expression edges. There are also 136,281 source call edges between explicit methods. Counts repeat files shared by parents. Of 372,201 syntax call sites, 136,788 resolved to an explicit project method, 138,885 resolved to other executable elements and 96,528 did not resolve to an executable element. The 114,658 attribution diagnostics include missing dependencies. No syntax errors or unvisited call sites in this subset. This verifies source scope, not semantic completeness.

**Sqoop.** The selected lists contain a mapped target in 5/15 cases. Full production and all Java map targets in 15/15. Backward traversal with receivers reaches targets in 1/15 on selected files and 5/15 on production or all Java. Initialized and the graph additions each score 4/15 in Top-10. Undirected calls reach targets in 14 cases including two outside the candidate set. They do not prove data dependence.

For [SQOOP-1400](https://issues.apache.org/jira/browse/SQOOP-1400), the compiler originally lacked MySQLManager. The full graph exposes a ten-edge path from initOptionDefaults at line 70 through the setFetchSize parameter, the write to SqoopOptions.fetchSize, the getter, the call at SqlManager:759 and the return to execute at SqlManager:269. The target moves from 248 to 184. This is a potential explanation. A field declaration is shared across possible instances. The trace does not establish a runtime object identity.

## Reproduction

Use JDK 21, the atlas Python environment and the previous numerical cache from [file context](../file-context.md), including the eighth features. From this directory set ATLAS to the absolute path of graph-atlas, W to the numerical cache and RUN to a new scratch directory.

```sh
export RUN ATLAS W
export PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
mkdir -p "$RUN"/{classes,checks,output,trees,log,input}
python3 -B prepare.py "$W"
python3 -B source.py new
sh build.sh
python3 -Bm unittest test_whole
python3 -B run.py --projects sqoop --out main
python3 -B score.py --projects sqoop
```

Source retrieval reads public GitHub Git trees and codeload archives by immutable revision. It recomputes all tree IDs, verifies Java blob IDs and never unpacks archive paths onto disk. Java sees source bytes, logger and frame roots, and the selected files for the comparison. No annotation processing, repository builds or bytecode execution. Module descriptors are inventoried and parsed separately. The compiler shares a single classpath-free source scope across modules. External libraries, generated build outputs absent from Git, precise aliasing and runtime dispatch are incomplete. Path counts can include nonproduction bridges. The production flag uses the historic file predicate. Generated and test indicators are heuristics and may overlap.

The unchanged VariableGraph visitor is subclassed by removing only its final class modifier at compilation. The subclass indexes all declarations, scopes local definitions by method, records call sites and streams counters, shortest path trees and a digest over method, node and edge records. Use --dump with a fresh --out directory to retain every graph record. Default outputs are projections. A separate full dump of SQOOP-1400 is included for independent inspection. An invocation may resolve even when there is no explicit source method for its enclosing initializer. Compiler-added invocations are counted separately.

Features contain one row per issue, scope and exact candidate ID. Missing mappings receive no bonus. Method IDs use file, inclusive lines and source name. Equal IDs are treated as ambiguous. Distances of -1 mean no positive route in 24 hops. Values uses dependence edges without receiver edges. Receiver adds typed and unresolved receiver links. Wide uses all calls and throws in both anchor sets. Log keeps logger calls only. Exact supplements logger calls with the available matching frame lines in the eighth wave. Calls, backcall and bothcall traverse method calls, their reverse and the union. Neither receiver mutation heuristics nor earlier virtual augmentation are assumed. Scores use the plan's fixed formula. Ranks of zero indicate absence. The hard control restricts to receiver-reachable candidates. The shuffled control reassigns the receiver bonus within each issue. Timings are descriptive warm worker measurements. Numeric labels and paths to the targets are separate evaluation artifacts.

## Standalone audits

* [Complete example graph, SQOOP-1400](results/SQOOP-1400.all.tsv.gz) and [independent verifier](audit_dump.py). Run `python3 -B audit_dump.py` without any other packages. The separate one-case cold build produced the same digest as the batch. The verifier checks the 621 files, 4,955 method records, 122,882 nodes, 158,686 expression edges and 10,508 explicit call links. It reconstructs the receiver roots and backward search in Python, verifies all 7,343 reached nodes, then follows each edge of the example. Compare [initialization](https://github.com/apache/sqoop/blob/159e924d4f34357d776ec9a5030e141c665ab347/src/java/org/apache/sqoop/manager/MySQLManager.java#L66-L80), [the shared field](https://github.com/apache/sqoop/blob/159e924d4f34357d776ec9a5030e141c665ab347/src/java/org/apache/sqoop/SqoopOptions.java#L1817-L1823) and [its consumer](https://github.com/apache/sqoop/blob/159e924d4f34357d776ec9a5030e141c665ab347/src/java/org/apache/sqoop/manager/SqlManager.java#L758-L760). Rebuild with `python3 -B run.py --issues SQOOP-1400 --scopes all --out proof --dump`. The dump is in RUN/proof.
* Run `python3 -B verify.py sqoop` to recheck all 495 ranks across 45 projections from the numerical tables. The verification reads a separate target table, retains ties, and checks paths, counts, paired outcomes and summary metrics. No download is needed.
* [External dependency control](DEPENDENCIES.md) tests whether the compiler diagnostics explain the null ranking result. Only 48 additional links between explicit source methods appeared when 93,241 additional site resolutions became available.
