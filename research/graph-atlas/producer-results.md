# Independent test of producer ranking

**The frozen model found 19 of 98 remote off-stack fixes, an estimated 19.4%.** The [freeze](https://github.com/moleus/cpg_rca/commit/288a174c38493927a317caa29e560ce86d256f19) precedes external scoring. Both batches used the same four training projects. The [pooled table](results/pooled.csv) includes intermediate counts, controls, wins, losses and denominators. A clean replay from numerical archives reproduced both producer ZIPs and seven result tables byte for byte.

## Where the algorithm lost cases

* Of 472 reports with logs, 172 have a mapped change outside the logging files and direct typed edges. Of those, 98 have no changed method in a resolved frame. The stricter subset outside every resolved frame file has 13/77 hits. The broader remote set has 89/172. Neither figure replaces the primary result.
* Of the 98, 21 have zero matching candidates. On 58 others at least one match was retrieved but ranked below ten. Just 59 retain **all** mapped targets in the pool. Reaching 80% requires 79 hits, above the 77-case ceiling for a perfect ordering of this pool. This is a limit of the current selection stage. It says nothing about an uncapped index.
* Pure log ranking gives 11/98 and adding log paths gives 8/98. Frozen v1 gives 19/98. On the common expanded candidate set, routes gives 17 and producers gives 19. The latter adds TEZ-2798, OAK-11899 and IOTDB-4448 and loses BOOKKEEPER-182. The exact two-sided comparison has p = 0.625. The held-out evidence does not establish an improvement.
* The slices reach a changed target on 18 tickets. Nine of those are hits. Field evidence reaches a target on ten, including seven hits. Argument evidence reaches eight, including two hits. Categories overlap and are conditional on finding a target. IOTDB-4448 improved without a witness. Selecting a model by this diagnostic after seeing the answers would leak labels.
* The exploratory hidden model hits 25/98 and falls to 37/172 across all remote cases. It suppresses stack-visible candidates, so its benefit depends on which question is asked. It remains exploratory. No post-hoc model switch is credited to the primary.
* The broader sensitivity including unresolved and unmapped cases gives 161/316, or 160/314 after excluding the two normalized duplicates. Both duplicate reports lack anchors. Their removal leaves the primary unchanged. javac agrees with the index on 2,001 touched pre-fix spans. There are two diagnostics and 1,289 of 4,646 hunks outside method spans.

## Failure mechanisms

The [98 post-test reviews](reserve-reviews.csv) use summary and patch evidence. Each ticket has one working hypothesis. These are interpretations of historical reports, without independent adjudication or certainty that a changed method was the cause. The evaluation pipeline keeps this information out of prediction. IOTDB-3572 remains uncertain because the linked change focuses on fill handling and the reported symptom concerns altering a series.

| Mechanism | Retained at least one | Top 10 | Example of the missing relation |
| --- | ---: | ---: | --- |
| Conversion and schema | 16/21 | 3/21 | IOTDB-3379 maps a serialized discriminator to a different plan node |
| Validation and configuration | 15/18 | 7/18 | TEZ-2364 needs a resolved property when serializing settings |
| Coordination | 8/12 | 1/12 | TEZ-898 needs an explicit readiness signal even with zero inputs |
| Resource lifetime | 9/12 | 1/12 | ATLAS-4272 needs import-scoped cache cleanup across two invocations |
| Checkpoint and state | 9/11 | 3/11 | OAK-10814 updates the segment cache on write |
| Network and retry | 7/7 | 1/7 | FLUME-286 passes a timeout when constructing the transport |
| Concurrency | 4/5 | 1/5 | IOTDB-2943 must release a monitor while waiting |
| Failure handling | 3/4 | 1/4 | TEZ-1929 distinguishes internal preemption from task failure |
| Observability | 3/4 | 0/4 | TEZ-1851 keeps the file system identity in a displayed counter |
| Build and dependency | 3/3 | 1/3 | FLUME-515 loads plugins at master startup |
| Uncertain | 0/1 | 0/1 | IOTDB-3572 requires manual link adjudication |

See [systems](results/stages-systems.csv) and [storage](results/stages-storage.csv) for each loss and [the ranking code](atlas/experiment.py) for all variants.

## Runtime check on a retrieval miss

[FLINK-20615](https://issues.apache.org/jira/browse/FLINK-20615) ends with a closed stream during recovery. The matched log sites point to backend restoration. The patch also changes how a network client factory caches a failed future. Neither target entered the candidate set. We tested the factory mechanism in isolation.

[RetryProbe](runtime/RetryProbe.java) runs the unmodified pre-fix and fixed factory sources with a scripted transport, identity keys, stubbed clients and logging. The JDK map and future are real. No outgoing connections or production data are used. With one injected failure and zero internal retries, requests A, A, B, A yield error, error, success, error before the fix. Only two transport calls occur. The cache keeps the failed entry for A. After the fix the first failure leaves zero entries, the second A initiates a call and succeeds, and all later requests succeed. Healthy and one-retry controls succeed in both revisions. With permanent failure, the old code attempts twice and the new code four times. Three fresh JVMs per revision agree on all [32 rows](results/retry.csv).

A helpful pre-deployment record would include the factory, a per-run opaque key, operation order, completion status, removal and actual transport attempts. A call graph alone cannot distinguish a reused failed future from a second failed transport. This test reproduces a fault in the factory. It does not prove that the reported recovery failure followed that path. The probe was built after inspecting the patch and contributes no ranking credit.

## Further independent data

The original archive already contains 39 Pig issues. The overlap guard caught that conflict and the new collector rejects a reused archive project prefix before linking. Pig is excluded altogether. [Five more projects](next.json) yield 374 eligible pairs from 9,104 reports and 4,176 strict links. [Cross-project checks](results/next-overlap.csv) cover 2,236 records and find no exact log, normalized word-sequence or parent blob overlap involving these 374. Cross-project dependencies can still exist. The six scored projects are now development data for any later iteration.
