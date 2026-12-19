# Missing operations did not generalize

The [frozen model](https://github.com/moleus/cpg_rca/commit/e509121f6d06767a88df0561b4ad9b692f742f62) found **5 of 38** hard cases, an estimated 13.2% Top-10 recall. At least 31 were required. All five also passed the stricter check excluding every decoded frame file (5/36). The [protocol](gaps-protocol.md) specifies worst-tie rank, project separation and the independent endpoint. Do not select the best column post hoc.

## What reached the ranker

The [population audit](results/gaps-population.csv) starts with 225 linked reports. Three duplicate symptoms were unresolved. The 222 remaining cases include 11 with no mapped method and 104 with no exact anchor. Another 26 touch the logger, seven touch its file and three touch a graph neighbor. Of 71 remote cases, 33 expose an answer on a decoded stack. The strict 38 are identical before and after the overlap check. This conditional estimate does not describe the 115 unknown cases.

Javac matched all 807 changed spans on the 225 raw cases. Of 1,974 Java diff hunks, 627 fell outside method spans. In [WICKET-685](https://issues.apache.org/jira/browse/WICKET-685) the mapped methods have unchanged non-comment tokens. The only promoted method in the strict population occurred in this ticket and missed the proxy. The patch for [KYLIN-3541](https://issues.apache.org/jira/browse/KYLIN-3541) changes the reported test and an apparently unrelated production log. Neither issue was removed. Manual [patch observations](fourth-reviews.csv) are hypotheses assigned after scoring and can be revised independently of the models.

| Project | Hard | In pool | All labels in pool | Top 10 |
|---|---:|---:|---:|---:|
| Curator | 2 | 2 | 2 | 0 |
| Kylin | 11 | 10 | 10 | 3 |
| OpenJPA | 0 | 0 | 0 | 0 |
| Tajo | 11 | 8 | 3 | 1 |
| Wicket | 14 | 12 | 9 | 1 |
| Total | 38 | 32 | 24 | 5 |

The first two pools reach 30 cases. The property and lexical expansion raises this to 32. [Six cases](results/gaps-audit.csv) still have rank zero. TAJO-1183, TAJO-1610, TAJO-1781, KYLIN-3403, WICKET-3194 and WICKET-4780 need a retrieval change. Another 27 have an answer outside ten. Restricting the search to possible state handoffs would retain evidence for just six cases. Neither the 61 candidate key matches nor the one explicit promotion points at a labeled method.

## What helped

[Paired comparisons](results/gaps-contrasts.csv) show one win over the earlier mixed model and no losses (two-sided exact p = 1). The win is WICKET-4258, where the model found a feedback panel method at rank six. The simpler names control also found it and picked up TAJO-1056, ranked twelfth by state. The [full results](results/gaps-summary.csv) show no hit gained or lost from promoting missing writes and overrides. The two controlled mechanism tests from development remain valid for their specific inputs. They do not predict how often this signature occurs.

Only 1/13 conversion cases reached ten. Examples range from a missing line break in a generated script (KYLIN-1912, rank three) to date conversion routed through a type factory (KYLIN-3403, absent) and nested path handling (TAJO-1752, present but below ten). A graph tracing only object fields cannot connect all these changes to their eventual symptoms. Two of three state cases were found, too few for a reliable estimate.

## Three successive tests

The [per-incident ledger](results/sequence.csv) keeps the model frozen before each test. The [breakdown](results/sequence-summary.csv) totals **39/208** across 15 projects contributing hard cases. It records 37 missing candidates, 132 ranking misses, 137 complete pools and 32/178 hits outside all frame files. The largest class is conversion and schema (8/58), followed by validation and configuration (10/35) and lifecycle (3/27). No class reached 80%. The aggregate estimates sequential performance of three different procedures. It cannot certify a single trained model on all 208 cases. All these cases are now development evidence.

Run the [replay](gaps-protocol.md) followed by the commands below. The offline check reproduced all three ranking CSVs, all three numeric ZIPs and the four gaps reports byte for byte. The early ZIP is regenerated from the larger training archive.

```sh
python3 -Bm atlas.gap_report
python3 -Bm atlas.sequence
```
