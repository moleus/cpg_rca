# Eighth cohort, 28 parents across seven repositories

All 38,444 Java entries were visited. They represent 492,233 explicit methods, 9,570,579 value nodes, 12,202,773 expression edges and 937,693 calls between source methods. Repeated files across snapshots count again. Source coverage is complete within the parent Git trees. Semantic coverage is partial. There were 27 syntax and 804,802 attribution diagnostics. Of 2,161,870 syntax call sites, 960,394 matched an explicit source method, 663,964 another executable element, 536,158 lacked an executable element and 1,354 were missed by the value visitor.

|Scope|Files|Issues with mapped fix|Value path with receivers|Exact lines plus logs|Connected by calls, either direction|Top-10 with receivers|Hard filter Top-10|
|---|---:|---:|---:|---:|---:|---:|---:|
|Previously selected|442|9|1|0|3|8|1|
|Production predicate|26,153|28|9|8|26|8|4|
|All Java|38,444|28|9|8|26|8|4|

The initialized ranking has 8 hits. The full receiver score gains and loses zero Top-10 hits. Hard filtering gains one and loses five. Two of the 26 call-connected cases have no connected fix inside the candidate set. The ranking is conditional on the frozen pool. Inspect [summary](results/new-summary.csv), [per-issue results](results/new-ranks.csv), [build coverage](results/new-build.csv), [compiler errors](results/new-errors.csv), [paths](results/new-paths.tsv.gz) and [candidate features](results/new-features.tsv.gz). Evaluation labels are separate in [targets](results/new-targets.tsv.gz). A distance of -1 indicates missing evidence. The exact column retains the log anchors and narrows frame roots.

Run the commands in [README](README.md) with no project filter, then run `python3 -B verify.py new`. That check recomputes 924 rankings and checks 583 paths in 84 projections without a compiler or downloads. The 15 Sqoop snapshots are included in these 28.

[All explicit method records](results/new-methods/inventory.csv) for the independent expanded ranking include every R record, the values predecessor tree P0, the method count and the original graph digest. Regenerate from main via `python3 -B release.py new`. This projection intentionally omits the other seven predecessor trees. Confirmed identical predictions, byte for byte, on SQOOP-1400 with the expanded ranker at 13d1490.

```sh
perl ../atlas/project_rank.pl results/new-methods results/new SQOOP-1400 /tmp/sqoop-1400.tsv
```
