# When source vocabulary helps and when the data path stops

[Individual ranks](whole/results/transfer/development.csv) · [Cross-check](atlas/body_gaps.pl) · [Groups](results/body-gaps.csv) · [Reach definitions](reach-bounds.md)

The five lexical channels in [the body experiment](whole/BODY-SIGNAL.md) give some positive score to an edited method in 76 of the 79 known reports. Only 16 have an edit in the first ten of any individual channel. The trained boundary score combines several features including the prior. It finds 24. The historical fusion selects 25 and remains fixed for the next experiment.

| First available evidence after an initialized miss | Reports | Any lexical match to an edit | Any one channel hits | Body boundary hits |
|---|---:|---:|---:|---:|
| Value path within 24 steps | 19 | 19 | 2 | 1 |
| Receiver path within 24 steps | 7 | 6 | 0 | 1 |
| Only longer receiver-inclusive paths | 14 | 13 | 0 | 0 |
| Only mixed call connectivity | 15 | 14 | 2 | 1 |
| Neither kind of connection | 2 | 2 | 1 | 1 |

The body model also lost two initialized hits. Among reports previously tagged as shared state it rose from one to three of seven. In planning it stayed at one of fourteen even though all fourteen had a positive term match. These retrospective patch tags do not enter the ranking. The overlaps can be with different edits in the same report. A lexical overlap alone gives no direction of information flow.

## DRILL-4964 and the missing callback

[Report](https://issues.apache.org/jira/browse/DRILL-4964) · [Parent source](https://github.com/apache/drill/blob/03e8f9f3e01c56a9411bb4333e4851c92db6e410/contrib/storage-hive/core/src/main/java/org/apache/drill/exec/store/hive/DrillHiveMetaStoreClient.java#L433-L484) · [Fix](https://github.com/apache/drill/commit/ca3733e38197f77c6bd7f8b7e03cdd9f5dd87f18)

The frame names HiveClientWithCaching.getDatabases at line 415. Line 415 in the parent belongs to a different handler. The matching override reads the cache at 441. The report includes LocalCache.Segment.loadSync, LocalLoadingCache.get, ExecutionException and a MetaException cause. The unbounded receiver search reaches neither edited helper. The prior best rank was 5, supplied 18, body boundary 11 and fusion 11.

1. The constructor writes the instance field `databases` at line 172 using `cacheBuilder.build(new DatabaseLoader())`. The same builder creates **three** caches. Matching the builder alone conflates their loaders.
2. On a load, the cache forwards the key to `DatabaseLoader.load`. This callback checks the literal key and passes the enclosing client to `getDatabasesHelper` at 481. The table-name cache uses a different field and callback. A warm read can skip both callbacks.
3. The helper receives the client in a parameter. The old code rethrows MetaException before reaching the reconnect branch. The patch retries MetaException once. A different TException can now propagate. A transport error wrapped by the metastore and a raw transport error therefore need separate tests.

This is a candidate explanation of the path in the parent. There is no global variable requirement. The assignment, later read, cache miss, callback, enclosing instance and parameter are separate facts. The static code alone does not establish a miss. The recorded load frame is extra evidence for one.

## Controls for the proposed path

The [harness](atlas/loader_probe.py) pins the first parent, both complete source digests and [Guava 18.0](https://repo.maven.apache.org/maven2/com/google/guava/guava/18.0/guava-18.0.jar) from the stack. It extracts the two versions of the helper, the loader and the reader. A [small fixture](runtime/LoaderProbe.java.in) supplies a cache, an in-memory client and stand-in exception classes. Its client observes the live JVM stack during a fetch. Compare a warm read with a cold read, one wrapped failure, two wrapped failures and a raw failure. The experiment tests callback order and exception handling in isolation. It cannot establish the state of the reported deployment.

```sh
perl atlas/body_gaps.pl > "$W/body-gaps.csv" && cmp results/body-gaps.csv "$W/body-gaps.csv"
python3 -Bm atlas.loader_probe "$W/fourteenth/drill.git" "$GUAVA18"
```

The [ten isolated runs](results/loader-probe.csv) distinguish the two paths. With a warm cache both versions returned successfully without a client call. In all eight cold trials the client observed the helper, the loader and Guava's synchronous load frame together. The original code let the wrapped failure escape on the first attempt and recovered from a single raw failure by closing, reconnecting and fetching again. The patch reversed those two outcomes. Two wrapped failures still propagated after the retry. This supports a conditional callback edge tied to the cache field. It also shows why the outer exception alone is a poor guide to recovery. The client and exception types were simulated. No live metastore or original incident was replayed.

## Two different kinds of evidence

In [DRILL-405](https://github.com/apache/drill/commit/fefda25e71da4f764a8559cf511441392b2258a8) setup stores its output parameter in an instance field and initializes a schema. The fix adds a call clearing all output fields. The mutation channel ranks the method third even with 2,589 positive candidates. The trained boundary rank is 1, the prior 16 and fusion 11. The report also includes a failed directory open. The patch alone cannot prove that the open failure was caused by stale field state.

For [PIG-1739](https://github.com/apache/pig/commit/c2e42190c558dc15b3a70f18c95d58878b62df8f), the edited guard includes temporary output statistics when a job fails. This concerns reporting a failure. The job's underlying error may persist. The value path is seven edges, the supplied rank 2 and the body boundary rank 14. Method recall measures agreement with an edited method. It cannot decide which of these two failure mechanisms a production operator meant.
