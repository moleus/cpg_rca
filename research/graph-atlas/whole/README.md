# Whole-source graph replay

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

The unchanged VariableGraph visitor is subclassed by removing only its final class modifier at compilation. The subclass indexes all declarations, scopes local definitions by method, records call sites and streams counters, shortest path trees and a digest over method, node and edge records. Use --dump with a fresh --out directory to retain every graph record. Default outputs are projections. No full graph is uploaded. An invocation may resolve even when there is no explicit source method for its enclosing initializer. Compiler-added invocations are counted separately.

Features contain one row per issue, scope and exact candidate ID. Missing mappings receive no bonus. Method IDs use file, inclusive lines and source name. Equal IDs are treated as ambiguous. Distances of -1 mean no positive route in 24 hops. Values uses dependence edges without receiver edges. Receiver adds typed and unresolved receiver links. Wide uses all calls and throws in both anchor sets. Log keeps logger calls only. Exact supplements logger calls with the available matching frame lines in the eighth wave. Calls, backcall and bothcall traverse method calls, their reverse and the union. Neither receiver mutation heuristics nor earlier virtual augmentation are assumed. Scores use the plan's fixed formula. Ranks of zero indicate absence. The hard control restricts to receiver-reachable candidates. The shuffled control reassigns the receiver bonus within each issue. Timings are descriptive warm worker measurements. Numeric labels and paths to the targets are separate evaluation artifacts.

## Standalone audits

* [Complete example graph, SQOOP-1400](results/SQOOP-1400.all.tsv.gz) and [independent verifier](audit_dump.py). Run `python3 -B audit_dump.py` without any other packages. The separate one-case cold build produced the same digest as the batch. The verifier checks the 621 files, 4,955 method records, 122,882 nodes, 158,686 expression edges and 10,508 explicit call links. It reconstructs the receiver roots and backward search in Python, verifies all 7,343 reached nodes, then follows each edge of the example. Compare [initialization](https://github.com/apache/sqoop/blob/159e924d4f34357d776ec9a5030e141c665ab347/src/java/org/apache/sqoop/manager/MySQLManager.java#L66-L80), [the shared field](https://github.com/apache/sqoop/blob/159e924d4f34357d776ec9a5030e141c665ab347/src/java/org/apache/sqoop/SqoopOptions.java#L1817-L1823) and [its consumer](https://github.com/apache/sqoop/blob/159e924d4f34357d776ec9a5030e141c665ab347/src/java/org/apache/sqoop/manager/SqlManager.java#L758-L760). Rebuild with `python3 -B run.py --issues SQOOP-1400 --scopes all --out proof --dump`. The dump is in RUN/proof.
* Run `python3 -B verify.py sqoop` to recheck all 495 ranks across 45 projections from the numerical tables. The verification reads a separate target table, retains ties, and checks paths, counts, paired outcomes and summary metrics. No download is needed.
* [External dependency control](DEPENDENCIES.md) tests whether the compiler diagnostics explain the null ranking result. Only 48 additional links between explicit source methods appeared when 93,241 additional site resolutions became available.
