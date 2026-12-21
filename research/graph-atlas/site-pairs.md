# What an adjacent stack pair identifies

[Population](results/site-population.csv) · [271 reports](results/caller-lines.tsv) · [Six additional intakes](results/site-pairs.tsv.gz) · [Extraction](atlas/caller_lines.pl)

A pair requires two consecutive, unambiguous `at` frames in the Jira description after [repairing line wraps](stack-repairs.md). Save the lower frame's file stem, normalized method and positive line, plus the upper frame's method name. Preserve multiplicity. A break in the text ends the adjacency. The records omit package identity and argument types. Repetition can come from repeated text or recursion.

| Population | Reports | With pairs | Distinct tuples | Caller positions with multiple callee names |
| --- | ---: | ---: | ---: | ---: |
| Original | 271 | 143 | 2,788 | 22 |
| Original strict | 60 | 33 | 618 | 8 |
| Primary in intakes 9–13 | 153 | 81 | 1,892 | 4 |
| Intake 14 before scoring | 466 | 248 | 5,300 | 26 |

## Check against the original graph

Compare each reported position to all [frame roots](whole/results/original-witness/roots.csv.gz) for its report with the same file stem and method name. Among 143 reports with pairs, 132 have such an owner somewhere, 128 have a line within a matching span and 80 have a line outside all matching spans for at least one such position. Only four have a matching owner but no in-span position anywhere. Two have a line inside multiple matching spans. These are overlapping report counts. Missing overloads, unrelated libraries, alternate code versions and synthetic frames can all affect this comparison. It cannot measure version drift alone.

In the 60 strict reports, 33 have pairs, 30 have an in-span position and 16 have an out-of-span position. Resolving every discrepancy in these pairs would still leave reports without a pair. This motivates keeping other observation roots and the entire method inventory.

## Two observed ambiguities

* [FLINK-15308](https://github.com/apache/flink/blob/444a54437070870c0217d73656566274414e72fa/flink-clients/src/main/java/org/apache/flink/client/cli/CliFrontend.java#L967-L968). The raw stack distinguishes `lambda$main$10` calling `parseParameters` and `main` calling `runSecured`. Both appear on line 968. The normalization maps both callers to main. The receiver expression for runSecured starts on 967. [The current graph](runtime/VariableGraph.java#L28-L35) takes the expression start. Test the method selector's final character as a second position and retain the original coordinate.
* [DRILL-1058](https://github.com/apache/drill/blob/48229ec90359226638e3f7c274c7adadfc95952d/exec/java-exec/src/main/java/org/apache/drill/exec/physical/impl/ImplCreator.java#L58-L63). In the parent, visitOp calls getChildren as an argument to getBatch on 62. The adjacent callee on 62 is getChildren three times and getBatch once. A different branch on 59 also calls getChildren. Either the line or the name alone loses information. This example uses the reported stack and the parent only.

## Replay

Run from the atlas directory with the cached issue pages under `$W`. The six-intake extractor verifies the registered fields of every report before writing. No changed method names enter extraction. The population summary uses the historical eligibility flags and omits the fourteenth primary breakdown.

```sh
perl atlas/caller_lines.pl "$W" > /tmp/atlas-original-pairs.tsv
cmp /tmp/atlas-original-pairs.tsv results/caller-lines.tsv
perl atlas/caller_lines.pl "$W" ninth tenth eleventh twelfth thirteenth fourteenth > /tmp/atlas-calls.tsv
gzip -dc results/site-pairs.tsv.gz | cmp - /tmp/atlas-calls.tsv
perl atlas/site_population.pl | cmp - results/site-population.csv
prove atlas/witness_hunks.t
```
