# Where method localization loses fixes

The [frozen protocol](https://github.com/moleus/cpg_rca/commit/d9b468e) found a changed parent method in ten suggestions for **107 of 363** held-out tickets. Estimated recall was **29.5%**. The requested 80% requires at least 291 hits. A patch can include unrelated changes, and the actual cause may lie elsewhere. This measures patch localization from log lines.

[Reproduce](reproduction.md) · [Counts](results/metrics.csv) · [Stage audit](results/stages.csv) · [Frozen predictions](https://github.com/moleus/cpg_rca/commit/8564d4b)

## Data lineage

The [Apache export](https://github.com/moleus/cpg_rca/tree/4c10f7baa668937ce9f713f319784e390c38e898/research/rca-evidence/apache) includes 56,516 reports in the primary and validation exports. Its 25,308 strict pairs link fixed Jira bugs to a single qualifying non-merge commit with a modified production Java file. There are 2,956 pairs with log lines. The export evaluates files. We constructed method labels separately from zero-context parent diffs. The Jira description can change after the fix. Log lines may come from tests or contain explicit hints. We cannot establish what an operator saw at incident time.

The [overlap audit](results/overlap.csv) compares keys and revision IDs. Of the 2,956 cases, 453 keys appeared in the atlas and 43 in the order study. There are 495 matching fix SHAs. Hadoop and Cassandra appeared in the original corpus. Hive, HBase and Kafka appeared in the order study. We used Kafka for development. ZooKeeper and Flink had zero matching keys, parents or fixes. All seven projects are thereby accounted for. The two test projects had appeared in file-level work. Independence applies to model development for this method experiment.

For all 603 cases we matched the digest of four public Jira fields, the extracted log count, the pinned Git history, fix subject, single parent, production file count and exact modified paths. The [input audit](results/signals.csv) found no complete query shared across projects, including after lowercasing and normalizing digit runs and whitespace. No extracted line from Kafka matched either test project. Three test tickets shared at least one line across the two test projects. The extractor truncates lines at 2,000 characters. These checks cannot exclude semantically similar reports.

## Why the archive lost 486 cases

The 1,018 cases belong to the original 1,482. We instrumented the archived selector and replayed the parent trees for seven projects. The symmetric difference between saved and reconstructed capped IDs was empty on every ticket. [Reconstruction](results/reconstruction.csv) records the pool digest and both counts per case.

| Stage | Tickets with any target | Target IDs |
|---|---:|---:|
| Original parser | 1,017 | 3,570 |
| Reserved lists only | 384 | 572 |
| Expanded before cap | 601 | 1,206 |
| After cap and serialization | 532 | 970 |
| Repaired full inventory | 1,018 | 3,572 |

The first loss occurred during parsing on one ticket, before the cap on 416 and at the cap on 69. AMBARI-10918 retained all 55 proposals and missed both methods. AMBARI-12045 had a target among 740 proposals and lost it when retaining 282. Changing the cap alone cannot repair the first example.

DRILL-6530 contained FreeMarker directives in Java. Masking template syntax while keeping line numbers recovered two methods. The [new inventory](results/universe.csv) unions recovered declarations with the original index, excludes archived logging anchors under the old label convention and retains even zero-score methods in a tied tail. Across revisions this adds 34,654 declaration occurrences. Their precision has not been independently established. The replay verifies all labeled IDs survived. The old ranking hit 223 tickets at ten, lexical retrieval hit 107 and rank fusion hit 202. Full retention alone did not improve ranking.

## Frozen method comparison

All figures below are ticket counts. The first matching method receives the worst rank in its score tie. Missing labels count as misses. Kafka results are five-fold out-of-fold development estimates.

| Project | Tickets | BM25 | Local | Call graph | Rotated | Context | Plain | Learned | Primary blend |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Kafka | 240 | 62 | 67 | 69 | 67 | 73 | 72 | 77 | 79 |
| ZooKeeper | 62 | 21 | 24 | 26 | 24 | 28 | 30 | 31 | 30 |
| Flink | 301 | 60 | 68 | 74 | 69 | 69 | 78 | 80 | 77 |
| Transfer | 363 | 81 | 92 | 100 | 93 | 97 | 108 | 111 | 107 |

The blend hit 43 at one and 84 at five. Against BM25 it gained 38 tickets and lost 12. The two-sided exact paired sign test gives nominal p = 0.000306 if tickets are independent. There are only two project clusters. The plain model shares candidate selection and some call features. Its 108 hits and the rotated controls give no firm basis for attributing the improvement to graph propagation. Selecting learned after seeing 111 would change the endpoint.

On [FLINK-41247](https://github.com/apache/flink/commit/d8af3821bd9f62717a87c22aa84c146ad4bacfe3), the first target moved from rank 236 to 3. On [FLINK-38585](https://github.com/apache/flink/commit/97dd9f672f72b2c0e585ee13dc9dec8f5d174174), it dropped from 1 to 12. See [Flink labels and anchors](results/flink.jsonl) and [predictions](results/flink-learned.csv).

## Stage limits

Tree-sitter and javac agreed on 18,327 declaration spans with bodies across 774 modified file occurrences in transfer, including 1,303 labeled spans. Of 3,111 patch hunks, 971 had no matching parent method. Additions outside existing methods and field edits can fall outside this definition. Nested declarations can both count. There were 1,145 file occurrences with parse diagnostics across the full trees, zero among the modified files checked. This comparison cannot establish global parsing completeness.

| First outcome | ZooKeeper | Flink | Total |
|---|---:|---:|---:|
| No mapped method | 1 | 15 | 16 |
| Mapped but outside promoted set | 11 | 139 | 150 |
| Promoted but below ten | 20 | 70 | 90 |
| Hit | 30 | 77 | 107 |

The full inventory retained 1,303 of 1,303 mapped targets. The union of five top-150 lists retained 485 across 197 tickets. Even perfect ordering inside that pool caps recall at an estimated 54.3%. Across all mapped cases the label ceiling is 347/363. Neither bound proves that 80% is impossible for a different retrieval system.

The blend found 68/76 tickets where a target was among the ten probable logging anchors. Excluding those and unmapped cases leaves **39/271** versus 23/271 for BM25. This diagnostic uses labels and cannot route live queries. Even choosing the best of eleven recorded frozen orderings separately for every ticket with hindsight gives only 137 hits. A new weighted average could reorder candidates beyond that union of top tens.

## Graph evidence and conservative pruning

The primary graph connects candidate callers and callees by method name and arity. This admits unrelated overloads and misses dynamic dispatch, reflection, callbacks, generated code and cross-service flow. In the archived order study, both unrestricted and ordered variants reached a target on 21/359 cases. That tiny coverage gives little support for a global path filter.

In the transfer audit, 1,918 of 22,363 site pairs occupy opposing branches of the same conditional. The only hypothesis eliminated is that both arms ran in one evaluation of that conditional. For 467 of those pairs, different log lines shared at least two tokens with each site. This weak match cannot establish that the lines came from the same invocation, iteration, thread or request. No global method was deleted. The path audit does not change primary scores. Complete static edge or runtime path coverage remains unverified.

The exploratory typed traversal considered calls, arguments, guards, field and value flow and handlers. It saved 2,840 static witnesses across 342 transfer tickets. Calls reached a target on 97 tickets and slices on 88. Adding their scores gained 9 hits and lost 26, yielding 90 versus 107 before reranking and 84 under score rotation. Static witnesses explain candidate generation without establishing execution. See [Flink paths](results/flink-proofs.jsonl) and [ZooKeeper paths](results/zookeeper-proofs.jsonl).

In [ten training controls](results/negative.csv), randomly permuting labels within each Kafka ticket preserved prevalence and the candidate pool. Transfer blend hits ranged from 11 to 46. The experiment checks dependence on useful training labels. It cannot rule out every kind of leakage.

## Exhaustive scoring and chronology

[Scoring all methods](results/exhaustive.csv) ran the same fitted classifiers on 13,999,064 method occurrences across the 363 parent revisions. Restricting the recomputed scores back to the promoted pool reproduced every original model rank. The unrestricted blend gained zero tickets and lost zero. Plain dropped to 101 and learned stayed at 111. All five rank features are censored at 151 outside the promoted set, and training used only promoted candidates. Removing the cutoff cannot teach the fitted model to discriminate the tail. These follow-ups are exploratory.

The [updated companion study](https://github.com/moleus/cpg_rca/tree/fe7030a783fc118dc6bc416abf22dc6f304d0abc/research/rca-evidence/deep) kept the same Apache input tree. Its 2,242 sample rows have no common repository, key, parent or fix with our 603. We did not pool the studies.

[Git chronology](results/chronology.csv) shows only 9/363 transfer parents with committer time strictly before Jira creation. The blend hit 2 of those 9. All fix committer times were at or after creation, but ten Flink author timestamps predated it. Git timestamps do not identify the deployed version. The experiment is retrospective and assumes access to the precise pre-fix tree.

## What would change the conclusion

For the next comparison, collect the incident build SHA and request or trace identifiers, reconstruct issue text as of observation and include negatives from outside retrieval during training. Measure reachability against runtime traces before rejecting paths across calls. Preserve the full fallback inventory and run the stage checks on each change. A new independent test needs additional untouched projects or a prospectively frozen cohort. Reusing these two projects for model selection would consume the independence of that comparison.
