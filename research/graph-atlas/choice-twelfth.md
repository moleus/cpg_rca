# What did the additional data paths change?

[Protocol](thirteenth-project.md) · [Ranks](whole/results/choice/twelfth/cases.csv) · [Paired outcomes](results/choice-twelfth.csv) · [Published candidates](whole/results/choice/twelfth/top.tsv) · [Checks](atlas/choice_check.pl)

This is a retrospective replay. Fit on 118 off-stack reports in the ninth through eleventh waves. Evaluate on the full twelfth intake with the eligibility frozen at f9eecea. The later thirteenth study is the prospective test. None of the following comparisons changes its endpoint.

| Model | Top 1 | Top 3 | Top 10 of 26 | MRR through 30, estimate |
|---|---:|---:|---:|---:|
| Initialized | 1 | 3 | 8 | 0.127 |
| Context | 0 | 3 | 10 | 0.115 |
| Flow | 0 | 2 | 11 | 0.106 |
| Supplied | 1 | 5 | 11 | 0.162 |

The target is 21 hits. Flow adds three hits at ranks 7, 9 and 10. The secondary supplied rule ties the count and does better on the early ranks. For the 24 outside cases the first three models hit 6, 8 and 9 respectively. Removing [MRELEASE-232](stack-repairs.md) leaves 8, 10 and 11 of 25.

| Report | Initialized | Context | Flow | Supplied | What changed |
|---|---:|---:|---:|---:|---|
| CONTINUUM-1105 | 13 | 7 | 7 | 13 | The project mapper has no bounded receiver path. Context alone promotes it. |
| CONTINUUM-1988 | 23 | 16 | 33 | 2 | Flow misses the [two queue producers](whole/COVERAGE.md). Supplied puts both in the first ten. |
| PHOENIX-4289 | 52 | 11 | 9 | 2 | Only flow crosses the cutoff relative to context. See the patch check below. |
| PHOENIX-4960 | 13 | 8 | 10 | 5 | Both models select updateIndexState. The added features move the edit two positions lower. |

## Did the only gain over context identify the fault?

[PHOENIX-4289](https://issues.apache.org/jira/browse/PHOENIX-4289) concerns absent local index statistics after updating table and index statistics. Flow credits a single edited method, [createTableInternal](https://github.com/apache/phoenix/blob/754201cfb982ae9ec7f0e2cb0a0e3ecb8d1ca4a7/phoenix-core/src/main/java/org/apache/phoenix/schema/MetaDataClient.java#L1978-L1987), at rank nine with a 22-edge receiver route. Its changed block selects a parallelism default and applies an override. The [patch](https://github.com/apache/phoenix/commit/f5131945c75d85108887c49ed5c294a01a28e095) changes the decision about whether to collect local statistics in updateStatistics and updateStatisticsInternal. Neither method appears in the flow Top 10. Preserve the hit against the specified edit proxy. There is no demonstrated gain over context on this specific causal mechanism.

The [parent](https://github.com/apache/phoenix/blob/754201cfb982ae9ec7f0e2cb0a0e3ecb8d1ca4a7/phoenix-core/src/main/java/org/apache/phoenix/schema/MetaDataClient.java#L1082-L1165) uses the same physical table for the table and local families. The freshness lookup tests for a null column family. If the table pass publishes a recent timestamp, the following local pass can read that timestamp and skip collection. The patch passes false for the freshness check on local families. This interaction depends on external state and operation order. A field in the Java heap alone cannot encode it.

The [small control](atlas/stats_check.pl) verifies both source blobs and the credited method. It then models only the time predicate, with a threshold of ten abstract time units. Assume a successful table pass writes the shared timestamp. Of the [24 local scenarios](results/stats-control.csv), the parent suppresses six, including five after a table request and one with a pre-existing recent timestamp. The changed guard permits all 24, including the latter case, so repeated work is possible. The 24 controls that retain the guard agree on both sides. These are conditional outcomes of a model. No Phoenix service, clock trace or production database was observed.

## Verification

Two cloud runs with different hash seeds produced identical files. A separate reader verified the 178 memberships, all 5,338 published scores from the recorded features and coefficients, the tie ranks inside the published lists, the credited edits and 112 group rows. A truncated list alone cannot certify omitted candidates. The [full replay](whole/choice.py) computes the ranks over the entire pool.

```sh
prove atlas/choice_check.t
perl atlas/choice_check.pl twelfth | cmp - results/choice-twelfth.csv
perl atlas/stats_check.pl "$W/twelfth/phoenix.git" | cmp - results/stats-control.csv
```
