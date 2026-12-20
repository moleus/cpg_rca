# Following an empty map across a queue

[Primary selection](whole/results/twelfth/eligibility.csv) · [Review notes](twelfth-reviews.csv) · [Checked inputs](results/queue-inputs.csv) · [Control program](whole/QueueControl.java)

The review covers 26 off-stack reports in seven repositories. Nineteen have observations from production Java diffs. Seven are retained without a causal assessment. These notes are retrospective. Neither patch text nor review categories enter the ranker.

## CONTINUUM-1988

The [incident](https://issues.apache.org/jira/browse/CONTINUUM-1988) reports a missing projectScmRoot key when finishing a queued build. The producer's best baseline edit ranks 23 across 12 labels. The following trace checks a specific cause through the pre-fix code.

1. [Two entry points](https://github.com/apache/continuum/blob/22035efa348f5009e135c16d3b6e66ca9fd2b661/continuum-core/src/main/java/org/apache/maven/continuum/DefaultContinuum.java#L929-L981) give project and build identifiers to the two-argument HashMap constructor. For positive identifiers they specify capacity and load factor. The map contains no entries. [Enqueue](https://github.com/apache/continuum/blob/22035efa348f5009e135c16d3b6e66ca9fd2b661/continuum-core/src/main/java/org/apache/maven/continuum/DefaultContinuum.java#L3369-L3376) passes the map into [a task field](https://github.com/apache/continuum/blob/22035efa348f5009e135c16d3b6e66ca9fd2b661/continuum-core/src/main/java/org/apache/maven/continuum/scm/queue/PrepareBuildProjectsTask.java#L10-L29).
2. The [consumer](https://github.com/apache/continuum/blob/22035efa348f5009e135c16d3b6e66ca9fd2b661/continuum-core/src/main/java/org/apache/maven/continuum/scm/queue/PrepareBuildProjectsTaskExecutor.java#L73-L135) initializes an empty local context. Its loop over the key set never runs. The outer finally still calls endPrepareBuild. [Line 250](https://github.com/apache/continuum/blob/22035efa348f5009e135c16d3b6e66ca9fd2b661/continuum-core/src/main/java/org/apache/maven/continuum/scm/queue/PrepareBuildProjectsTaskExecutor.java#L247-L251) reads the required key through [getProjectScmRoot](https://github.com/apache/continuum/blob/22035efa348f5009e135c16d3b6e66ca9fd2b661/continuum-core/src/main/java/org/apache/maven/continuum/core/action/AbstractContinuumAction.java#L214-L217) and [getObject](https://github.com/apache/continuum/blob/22035efa348f5009e135c16d3b6e66ca9fd2b661/continuum-core/src/main/java/org/apache/maven/continuum/core/action/AbstractContinuumAction.java#L262-L267). This agrees with all four frames at 131, 250, 216 and 266.
3. The [fix](https://github.com/apache/continuum/commit/8443ee859a233b7ef5f27ee309a19b3c30fd0547) explicitly inserts the identifiers. The task, executor and context accessor have identical blobs on both sides. A [second condition](https://github.com/apache/continuum/blob/22035efa348f5009e135c16d3b6e66ca9fd2b661/continuum-core/src/main/java/org/apache/maven/continuum/scm/queue/PrepareBuildProjectsTaskExecutor.java#L148-L158) remains. The project URL must contain a configured SCM root for the context to gain that key. An initialization event and a missing key can therefore coexist. A log excerpt may also omit the event.

The missing state depends on an absent insertion and a loop that does not run. A backward chain of successful writes alone cannot recover that explanation. The producer is off the consumer stack, and no global variable is necessary. For an execution trace, record the task identity, map size at handoff, number of loop iterations, root match and presence of the key on entry to finalization. Values and repository URLs can stay private.

The [source check](atlas/queue_inputs.pl) verifies ordered expressions and object IDs in both pinned trees. Run `perl atlas/queue_inputs.pl MIRROR_ROOT | cmp - results/queue-inputs.csv` with continuum.git in MIRROR_ROOT. The isolated Java 21 model uses a real blocking queue and a worker thread. It records lookup outcomes in place of throwing, keeping the start and end observations separately. It assumes valid positive identifiers, one task, no intervening map mutations and a successful lookup of the project itself. It is not a replay of a deployed instance.

### Results

The [16 cloud controls](results/queue-control.csv) cover two positive project IDs, two positive definition IDs and both root-match outcomes per version. All eight parent runs skip the loop and fail the end lookup. All eight fixed runs initialize once. Four with matching roots pass both reads. Four with mismatched roots fail both. This separates failure to enqueue any entry from a failed lookup for a populated entry.

The [per-method ranks](whole/results/twelfth/continuum-1988.csv) show why the first changed method alone is insufficient. The supplied score rewards a path starting with an argument and containing a store and later load. It ranks the two empty-map producers sixth and eighth. Both are nine edges from a matched observation. The best edit under supplied is the seven-edge handoff, which merely carries the map.

| DefaultContinuum lines | Initialized | Distance | Store then load | Supplied |
|---|---:|---:|---:|---:|
| 930–953 | 185 | 131 | 12 | 8 |
| 955–982 | 149 | 116 | 11 | 6 |
| 3369–3381 | 56 | 37 | 5 | 2 |

This score identifies plausible producers. It does not derive map cardinality. The independent [twelfth comparison](whole/TWELFTH.md) treats supplied as a secondary control. Reproduce the model with Java 21 in the worker using `java whole/QueueControl.java | cmp - results/queue-control.csv`.

## Label boundary

[PHOENIX-4171](https://github.com/apache/phoenix/commit/28aebd6af3b635c98c8f1782295ea6c85167d659) changes a comment and the value of DEFAULT_ENABLE_SERVER_UPSERT_SELECT at line 333 of QueryServicesOptions. The next constructor starts at line 337. Its sole [historical target](whole/results/twelfth/targets.tsv.gz) is PhoenixServerRpcIT.testIndexQos under src/it. This integration test cannot establish localization of a production method. Keep the case and report field-only changes independently in future label versions.

The [target inventory](results/target-inventory.csv) finds 70 integration-test methods under src/it across 17 reports, with five reports losing every method label under the new rule. Four labels in three primary reports are affected. All 57 remaining labels in that group stay in the graph. The three reports were misses under both initialized and joint ranks, so removing credit for test edits alone leaves their Top 10 totals unchanged. PHOENIX-1005 illustrates the rank bias. Its best joint match at 29 is a test. The changed production method PMetaDataImpl.removeTable is at 156.

The [old path rule](atlas/ApacheFields.pm) recognizes src/test and itest directories but missed src/it. [Frozen datasets](atlas/legacy-production.txt) retain the original behavior. New intakes drop only that directory pattern from production eligibility, target extraction and production flags. All Java files remain graph inputs. Check both implementations with `perl atlas/target_inventory.pl | cmp - results/target-inventory.csv` and `python -Bm atlas.test_target_paths`. The latter also checks that a package named it stays eligible under src/main/java.

## Reproducing the source review

For a partial Git mirror, check selected blob IDs with lazy fetching disabled. In this run ordinary fetch of the listed IDs twice left the first selected blob missing. Using `git fetch --refetch --filter=blob:none --no-tags --no-write-fetch-head --stdin origin` with only the missing blob IDs populated all 58 objects from five mirrors. The same procedure populated the three unchanged consumer classes. The durable check is that an offline `git cat-file --batch-check` returns the expected blob type for every requested object and the source check reproduces the ledger.
