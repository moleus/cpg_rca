# When an identical log line belongs to different fixes

**In 40 pairs with a common message from the severity onward, none shares an edited Java path and method name.** One pair shares an edited file. The same incident state can be reported by a central component for unrelated failures. Keep the event as a possible observation point. Do not copy the other incident's fix into the candidate list or rule out alternative explanations based on that event.

[Pair ledger](results/event-reuse.csv) · [Extraction](atlas/explicit_types.pl) · [Comparison](atlas/EventReuse.pm) · [Independent edit intersection checks](atlas/event_reuse.t)

## Population and definitions

The retrospective comparison starts with 60 difficult original cases and 243 later primary cases through collection 16. It leaves out the 14 unassessed entries in the failure ledger and QPID-8477. The remaining 288 reports cover 48 repositories. All unordered pairs within each repository give 2,728 comparisons across 34 repositories. The 14 singletons have no comparison partner. Pairs sharing reports are dependent, and large projects contribute more pairs. These counts do not estimate the odds of a future fix.

Use [recognized observations](atlas/ReportChannels.pm) from the checked descriptions. Start each accepted log line at the first severity and trim trailing whitespace. “Shape” additionally collapses whitespace and replaces canonical UUIDs, hexadecimal literals and runs of digits. The category heuristic reads a qualified name near the severity. Header matching uses the shape of recognized exception headers except suppressed lines. Frame matching uses the qualified method spelling without the source position. The sequence check compares the entire nonempty list of shaped log lines in order with duplicates. The combined check adds ordered shaped headers and frames, separately per channel, without joining wrapped frames. It does not cover the additional continuation channel used in later ranking. File overlap requires the same full path. Method overlap also requires the same method name, ignoring line shifts and overloads. Moves and renames can hide a relationship. Co-edits and overloads can inflate apparent agreement.

| Shared evidence | Pairs | Reports involved | Same edited file | Same file and method |
|---|---:|---:|---:|---:|
| Line from the severity |40|49|1|0|
| Shaped line |62|61|1|0|
| Shaped ERROR or FATAL |12|20|0|0|
| Logger category |309|102|7|3|
| Shaped header |15|14|1|1|
| Frame method |561|128|7|2|
| All distinct shaped lines of either report |9|14|0|0|
| Entire log sequence |1|2|0|0|
| Entire combined observation |0|0|0|0|
| Any edited file |33|52|33|11|
| Any edited method |11|21|11|11|

## Two checks on the mechanism

DRILL-2197 and DRILL-3245 have just one accepted line each. Both show Foreman changing from RUNNING to FAILED and share four frame methods. The first header reports an incompatible constructor or method call. The [first fix](https://github.com/apache/drill/commit/1ceddff66d4d81344417af6563a09e756b34d9eb) adjusts conversion of MAP inputs in the hash join. The second reports unsupported Boolean aggregation. The [second fix](https://github.com/apache/drill/commit/287f52db0bd0125e0ad1b3408f22775224ee9494) changes diagnostics in aggregate functions. The [throw-site study](whole/THROW-SITES.md) found the latter from the exception. Both the source revisions and the exception headers differ. This is a counterexample to identifying a cause by matching only the message. It establishes no general upper bound for a graph using all observations.

DRILL-2590 and DRILL-3554 share a schema failure header and ten frame methods. Their logs have no common shaped line. Both change the same method that initializes [a static conversion table](variable-witnesses.md). One removes the reverse mapping while the other adds the requested conversion. Even agreement on a method leaves the direction of the correction unresolved.

## Replay

Run from the atlas directory with the earlier issue caches. The public ledger contains counts and identifiers only. No ranking or eligibility changes.

```sh
perl atlas/explicit_types.pl "$W" --pairs > "$W/repeated.csv"
cmp "$W/repeated.csv" results/event-reuse.csv
prove atlas/event_reuse.t
```
