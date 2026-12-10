# OpenSearch aggregation count regression

The fixture for [#14000](https://github.com/opensearch-project/OpenSearch/issues/14000) loads 226 documents and sends four equivalent count queries. On OpenSearch 2.14.0, the `breadth_first` query with a sibling `min` reports child bucket counts of 172 and 104 instead of 86 and 52.

## JVM coverage

JaCoCo instruments `org.opensearch.*`. The ranker reads the main server JAR and compares the passing and failing spectra from three rounds. Each measurement follows two complete fixture warmups and a probe reset. An idle window checks background activity. Ranking uses worst ranks within ties.

| Method | Candidates | `BucketCollectorProcessor.java` | `BestBucketsDeferringCollector.java` |
|---|---:|---:|---:|
| BM25 on 2.14.0 server source | 4,153 | 415 | 338 |
| BM25 within failure-hit files | 301–306 | 75 | 66 |
| Line-level Ochiai, max per file | 301–306 | 33 / 42 / 44 | 33 / 42 / 44 |

Every failed-query method and line in the two files also ran in at least one passing query. The line-level signal follows differences among the query shapes. [Coverage run and raw dumps](https://github.com/moleus/cpg_rca/actions/runs/46624162669)

## Method calls

Both jobs run on the identical 2.14.0 image and recompile the same two production files. The fixed job applies only those files' changes from [#14015](https://github.com/opensearch-project/OpenSearch/pull/14015). The agent counts entries of every method with bytecode in the server's `org.opensearch.search.aggregations.*` package. It reports 5,094 instrumented methods. Of these, 483 ran in measured queries in the suspect job and 482 in the fixed job.

| Method, chosen from the patch | Breadth | Breadth + min | Depth | Depth + min |
|---|---:|---:|---:|---:|
| `BucketCollectorProcessor.processPostCollection` | 1 → 1 | 1 → 1 | 1 → 1 | 1 → 1 |
| `MultiBucketCollector.postCollection` | 0 → 0 | 1 → 0 | 0 → 0 | 1 → 0 |
| `BestBucketsDeferringCollector.postCollection` | 1 → 1 | **2 → 1** | 0 → 0 | 0 → 0 |
| `BestBucketsDeferringCollector.finishLeaf` | 2 → 2 | **3 → 2** | 0 → 0 | 0 → 0 |

Counts are suspect → fixed. The patched build returns 86 and 52 in all variants. The table repeats across all three rounds, with zero observed aggregation calls in idle windows.

The blind ranking scores all observed methods using the suspect job alone. The absolute interaction `|(BreadthMin - Breadth) - (DepthMin - Depth)|` yields worst rank 24 for each deferrer method. The ratio `max(r, 1/r) - 1`, with `r = (BreadthMin+1)(Depth+1)/((Breadth+1)(DepthMin+1))`, gives worst ranks 11 and 18. The methods that process excess document hits also rank highly. The processor's count stays at one, so method-entry counts leave its internal dispatch change unranked. This single case tests a two-file fix as a unit. [Method-entry run and raw counters](https://github.com/moleus/cpg_rca/actions/runs/46625967289)

## Reproduce

On Linux with Docker, Java 17 and Python 3.11 or newer, check out the experiment branch and the OpenSearch source SHA listed in the workflow into `release`. Execute the `Replay on instrumented OpenSearch 2.14.0` step with its environment. For method entries, run each matrix variant in its own clean checkout and container. The Actions artifacts hold the fixture outcomes, hashes, raw snapshots and ranks.

- [JaCoCo workflow](../../.github/workflows/aggregation-coverage.yml)
- [Method-entry workflow](../../.github/workflows/aggregation-method-entry.yml)

## Call sites and overhead

The [call-site experiment](CALL_SITES.md) adds invocation counters across the same aggregation package. It separates detection of the patched call path from blind ranking on suspect counts. A separate job compares no-agent, original method-entry, and call-site modes on the same suspect server JAR.

The [measured results](RESULTS.md) give the deferrer file a unique rank 1 among the same 62 files. Calls inside `prepareSelectedBuckets` expose doubled loop work that its entry count misses. The processor's call to `postCollection` changes from `[1, 3, 1, 3]` to `[1, 2, 1, 2]`, but its blind interaction score remains zero.

Across three paired runs after fixed warmup, call-site overhead has medians of +5.77% HTTP p50, +14.10% HTTP p95, and +13.46% server CPU per request. Latency still drifts within each block, so these are not verified steady-state costs. The report retains ranges, raw data, snapshot cost, and the shorter pilot.
