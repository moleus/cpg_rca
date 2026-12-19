# Which files should enter the data-flow graph?

This diagnostic is separate from the [eighth scoring freeze](receivers-protocol.md). It uses the same feature snapshots and the full eligible method list. Its variants are exploratory. They do not replace any first-time score.

For each report use the actual javac input list from [313 earlier reports](receiver-files.tsv) or the [eighth bundle](eighth-files.tsv). The earlier manifest has one issue and one file per tab-separated line, in compiler order from the corresponding vars/receiver/ISSUE/paths. Source tests and human explanations do not enter the file selector.

The [audit](atlas/file_budget.py) verifies the original initialized rank, exact target count, candidate count for labeled methods and graph membership before scoring any alternative. It partitions reports by the first failed condition.

1. Does the complete candidate list include any changed method?
2. Does a retrieved changed method belong to a file in the actual compiler input?
3. Can the widest graph reach a retrieved changed method from any call or throw in a frame or logging method, or an observed expression?
4. Is a retrieved changed method reachable on the receiver graph from the observed roots?
5. The remaining cases pass all four checks.

The first two questions use the same method identifiers throughout. The mapped column includes all annotations with eligible expression nodes, even if a method did not enter the ranker. Mapping or reachability is never inferred from the filename. A compiled method may have no modeled expression or path.

## Interventions

Keep every current file. Rank additional files by the maximum initialized score of their methods. Break file ties by repository-relative path, then add the first 5, 10, 20 or 40 distinct files. Measure only whether a retrieved target's source would be available. Each union column gives the number of cases with either a current Top-10 hit or the corresponding coverage condition. Even an oracle that could rescue every miss satisfying that condition and preserve all current hits could do no better if only those candidates can be promoted. File selection by itself cannot establish a path or a gain in ranking.

Independently, test competition among methods from the same file. Spread divides a method's score by one plus a quarter of the number of strictly better scores in its file. One per file places all file leaders, including ties, before the remaining methods. Support adds one fifth of the best other score in the same file, or zero for a singleton. All variants retain every candidate, group by full path, preserve equal scores within a file and count the worst position of a tie. Gains and losses compare each variant with initialized within the same replay.

## Replay

Follow [the cloud instructions](eighth-replay.md) including the numerical replay of the earlier cases. Keep the previous directory produced by the past command. The new cohort also requires the receiver test archive and the eighth reports. Run from this directory.

```sh
python3 -Bm unittest atlas.test_file_budget
python3 -Bm atlas.file_budget "$W"
```
