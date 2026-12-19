# How much of a changed name is in the recorded symptom?

[73 per-report checks](results/report-channels.csv) · [Channel parser](atlas/ReportChannels.pm) · [Control pairing](atlas/project_channels.pl) · [Stage audit](path-diagnosis.md)

Across the 73 difficult reports the parser reproduced all 436 recognized log lines. Twenty-nine reports had one line. The additional parser found a qualified exception header in 43 reports and a Java source frame starting on its own line in 44. Neither check requires a corresponding project declaration.

For each edited method, split its name and Java file stem separately into lowercase words. Require two distinct non-stop words of length three or more and all such words from one name somewhere in the query. A name can match across lines. The stem may represent an outer type. A match does not require the exact symbol or package. Each row accumulates sources from the previous row.

| Available text | Method | File stem | Either | Either among 50 prior misses | Either among 63 outside frame files |
|---|---:|---:|---:|---:|---:|
| Recognized logs | 4 | 10 | 12 | 4 | 10 |
| Add qualified exception headers | 4 | 10 | 12 | 4 | 10 |
| Add stack frames | 5 | 20 | 22 | 10 | 13 |
| Entire description, diagnostic only | 22 | 32 | 40 | 22 | 30 |

The counts are reports, not rank predictions. Adding frames gives six more prior misses with a matching name. All six are within recognized frame files. The 63 outside-file reports include just four prior misses with a match before or after adding frames. The whole description can include commands, configuration, hypotheses, a proposed fix or text edited later. Keep it separate from automated observations.

For 68 reports there was another report in the same project. Keep the target methods fixed and substitute every other query in that project. Across 650 ordered substitutions, the four rows give 49, 51, 82 and 116 matches. Giving each target report equal weight, the expected counts under substitution are approximately 6.64, 6.84, 10.26 and 13.88 of 68. With their own queries the counts are 10, 10, 19 and 37. Five singletons are excluded only from this comparison. Common vocabulary, repeated incidents and shared classes can all give control matches.

In [BROOKLYN-108](https://issues.apache.org/jira/browse/BROOKLYN-108), the captured logger reports an SSH task failure and status 126. The author separately names an installation directory while discussing a restart. The [change](https://github.com/apache/brooklyn-server/commit/33d0f6ad507e462ab9419250c49fcfa2df941c45) concerns reuse of stored directories. Neither the path value nor the previous state can be inferred from that logger alone. The result motivates capturing the resolved path and configuration source at launch and rebind. It does not justify giving the ranker the author's diagnosis.

## Replay

The program verifies Jira field digests, the original log counts where published and every primary target count. The output contains counts only. The method, class and either columns count edited methods in that report. A positive value counts as one report above. The placebo column counts other queries yielding any match.

```sh
prove atlas/report_channels.t
perl atlas/project_channels.pl "$W" ninth tenth | cmp - results/report-channels.csv
```
