# Call-site results: 2026-12-10

Call-site counts expose the changed call path inside `BucketCollectorProcessor`. The existing blind interaction scores still give this processor zero. The same scores now put `BestBucketsDeferringCollector.java` first among the same 62 files used by the method-entry comparison.

The [replay run](https://github.com/moleus/cpg_rca/actions/runs/48567821812) tested commit `9b1d712e1b9eeb98e4fe5c924066f8a576bf3fae`. Both suspect and fixed jobs passed. The [protocol](CALL_SITES.md) describes the scope, scores, and controls.

## The processor changes its calls, not its entry count

The four columns below use the original query order. Each value is suspect → fixed. The same counts repeat in all three rounds.

| Observation | Breadth | Breadth + min | Depth | Depth + min |
|---|---:|---:|---:|---:|
| Entries into `processPostCollection` from the earlier run | 1 → 1 | 1 → 1 | 1 → 1 | 1 → 1 |
| Calls from that method to `BucketCollector.postCollection` | 1 → 1 | **3 → 2** | 1 → 1 | **3 → 2** |

The [upstream fix](https://github.com/opensearch-project/OpenSearch/commit/9b2ebbdb49621f25ff4bcb7736ce8ce2d281395a) moves this call under the `Aggregator` type check. It removes the call on the `MultiBucketCollector` wrapper before processing its children. The declared bytecode callee remains `BucketCollector.postCollection()V`.

The new probe measures call attempts at the instruction. It does not record the receiver class. The receiver explanation comes from the source diff and the earlier method-entry control.

Both `[1, 3, 1, 3]` and `[1, 2, 1, 2]` have zero absolute and ratio interaction. The extra call occurs in both sibling-query shapes. Thus the fixed comparison diagnoses the changed path, but the suspect-only ranker cannot select the processor from this signal.

## File ranking

This table uses the **worst position in a tie**. The baseline report is in [baselines.json](results/baselines.json). Its original sources are the [coverage run](https://github.com/moleus/cpg_rca/actions/runs/46624162669) and the [method-entry run](https://github.com/moleus/cpg_rca/actions/runs/46625967289).

| Score and projection | Candidate files | Processor | Deferrer |
|---|---:|---:|---:|
| BM25 on all server source | 4,153 | 415 | 338 |
| BM25 within failure-hit source files | 301 / 306 / 306 | 75 | 66 |
| Line Ochiai, maximum per file | 301 / 306 / 306 | 33 / 42 / 44 | 33 / 42 / 44 |
| Method-entry ratio, maximum per file | 62 | Zero score | 5 |
| Call-site ratio, maximum per file | 62 | Zero score | **1** |
| Call-site absolute interaction, maximum per file | 62 | Zero score | **1** |

The 62 file names match exactly between method-entry and call-site ranking. The deferrer's full ratio rank changes from `[4, 5]` to `[1, 1]`. The BM25 and Ochiai rows have different candidate scopes; their rank numbers do not have the same denominator. The raw Ochiai ties are `[2, 33]`, `[11, 42]`, and `[2, 44]`. The last idle-removed tie is `[2, 33]`.

The new signal comes from a loop inside `prepareSelectedBuckets([J)V`. Three sites at source lines 208, 209, and 210 call `PackedLongValues.Iterator.next()` twice and `LongHash.find()` once. Each site has counts `[226, 452, 0, 0]`. Each gets absolute score `226` and ratio score `226/227`.

Those sites tie at `[1, 3]` among 1,218 observed sites. Their caller and source file each have a unique first rank after maximum projection. Method-entry counts for `prepareSelectedBuckets` are `[1, 1, 0, 0]`, which miss the doubled loop work. This is a signal of repeated processing in the correct file. It does not identify a changed statement: `prepareSelectedBuckets` itself is not a patched method.

## Method ranking on a common candidate set

The earlier run observed 483 methods. The new probe observed calls from 365 of those methods. Methods with no observed invocation cannot be caller candidates. Comparing ranks over 483 and 365 would mix score changes with a smaller candidate set.

The following table recalculates both ratio rankings on the same 365 caller methods. Intervals include all ties.

| Caller | Method-entry | Maximum call-site score |
|---|---:|---:|
| `BestBucketsDeferringCollector.postCollection` | [4, 9] | [5, 10] |
| `BestBucketsDeferringCollector.finishLeaf` | [12, 15] | [5, 10] |
| `BestBucketsDeferringCollector.prepareSelectedBuckets` | Zero score | **[1, 1]** |
| `BucketCollectorProcessor.processPostCollection` | Zero score | Zero score |

The original unfiltered method-entry intervals remain `[6, 11]` and `[14, 18]` for the two patched deferrer methods. There is no uniform improvement across methods. The stronger file result comes from evidence inside a method that had a stable entry count.

## Probe integrity

| Measurement | Suspect | Fixed |
|---|---:|---:|
| Registered sites | 16,760 | 16,764 |
| Observed sites per round | 1,218 | 1,217 |
| Observed callers per round | 365 | 364 |
| Observed source files per round | 62 | 62 |
| Attempts in Breadth | 7,260 | 7,260 |
| Attempts in Breadth + min | 9,910 | 7,675 |
| Attempts in Depth | 7,078 | 7,078 |
| Attempts in Depth + min | 7,502 | 7,493 |

All three rounds agree. All six idle windows have zero observed sites. There are no transformation errors. The suspect build returns 172 and 104 for the failing child buckets. The fixed build returns 86 and 52. All passing query shapes retain their correct output.

An independent calculation checked both ZIP digests and all 30 TSV hashes, counts, and site metadata. It also checked every site score, caller/file projection, target rank, and full top tie. All values match the saved reports. The earlier method-entry ranks were also recalculated from raw counters. The Ochiai values are taken from the saved JaCoCo report; its 15 raw dump hashes were verified.

On the fixed build, every absolute score is zero. The ratio formula still gives positive scores to nine sites in three callers and three files. Both target files have zero score. A positive interaction score is not a defect label.

## Measured overhead

The [extended overhead run](https://github.com/moleus/cpg_rca/actions/runs/48569034648) tested commit `1ea59f3e3c6dc96425c30cf566d013417f9300f6`. It used nine fresh JVMs on one runner, with three JVMs per mode. Each JVM received 6,000 warmup requests and 12,000 measured requests. All modes used the same suspect server JAR, image, heap settings, and fixture. The total measured workload was 108,000 requests.

These are **fixed-warmup measurements**. Each value below is the median of three comparisons with no-agent in the same round. Brackets show the minimum and maximum of those comparisons, not a confidence interval.

| Metric | Method-entry | Call sites |
|---|---:|---:|
| HTTP p50 | +5.08% [4.07, 6.98] | +5.77% [2.58, 13.31] |
| HTTP p95 | +11.29% [1.71, 13.35] | +14.10% [8.93, 15.88] |
| Server CPU per request | +6.62% [4.95, 13.04] | +13.46% [13.12, 16.25] |
| Time for the measured block | +7.75% [3.49, 9.08] | +6.86% [5.07, 12.89] |
| RSS after the block | +20.15 MiB [−0.75, 49.66] | +19.82 MiB [−5.55, 19.93] |

The median absolute p50 across JVMs was 0.525 ms without an agent, 0.546 ms with method-entry, and 0.555 ms with call sites. RSS includes heap, JIT code, and other memory. Its range crosses zero, so it does not isolate probe memory. The counter arrays themselves use 512 KiB and 2 MiB, respectively, before metadata and transformed code.

The measured blocks lasted 6.4–7.25 seconds. Latency still fell by 12–28% from the first to the last quarter of each block. Thus this run does **not** establish steady-state overhead. CPU includes remaining JIT work and server background activity. The call-site CPU increase was positive in all three pairs, but it is not an estimate of the cost of one atomic increment or of concurrent production traffic.

The initial pilot used only 400 warmup requests and 1,200 measured requests per JVM. Its blocks lasted 1.7–1.8 seconds and had 18–34% p50 drift. Its CPU results changed sign between repeats. The pilot is retained as `overhead-pilot.json.gz`; the table above uses only the longer run. The ranker and correctness replay did not change between runs.

### Snapshot cost

| Measurement | Method-entry | Call sites |
|---|---:|---:|
| Bytes in a populated snapshot | 81,880 | 521,757 |
| Median time to export it | 112.9 ms | 127.9 ms |
| Events accumulated per measured JVM | 48,663,000 | 95,250,000 |

Export time includes Docker exec and startup of the client JVM. It is outside query timing. Every one of the 483 method counters and 1,218 call-site counters equals the correctness replay count multiplied by 3,000. Two further snapshots after each export contain zero events. The independent audit also recomputed every percentile, CPU delta, paired percentage, fixture hash, and snapshot byte count. All checks passed. [Compact overhead data](results/overhead-summary.json)

## Local and CI checks

The new experiment has 22 Python tests. All passed locally and in Actions. The Java fixture passed with `-Xverify:all` on local Java 21 and CI Java 17. It checks all invocation opcodes, wide arguments, constructors, recursion, exceptions, stable IDs, reset, concurrency, scope filters, missing debug data, and capacity failure.

The complete local pytest run had 97 passing tests and two setup errors. Both errors need the existing `logsynthfsm` package at `eval/comparison/baselines/LogSynthFSM-KDD-2026`, which is absent from this checkout. The new experiment does not import it. The two replay jobs and the overhead job passed in Actions.

## Saved data and limits

The `results` directory retains compressed full JSON reports, baseline evidence, and a compact summary. [manifest.json](results/manifest.json) records compressed and original hashes. The reports contain raw counts and site metadata, so analysis does not depend on Actions artifact retention.

To rebuild the suspect report:

```bash
gzip -dc experiments/aggregation-coverage/results/callsite-suspect.json.gz > /tmp/callsite-suspect.json
python3 experiments/aggregation-coverage/call_site_replay.py \
  --analyze /tmp/callsite-suspect.json --output /tmp/callsite-recalculated.json
```

This experiment covers one historical regression and a two-file fix applied as a unit. The aggregation package and query shapes were already chosen for this case. It does not establish accuracy on unseen incidents, the sufficiency of either individual source change, or probe cost under concurrent production load.
