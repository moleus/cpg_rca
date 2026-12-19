# Ranking every source declaration

[Per-report ranks](results/project-new.csv) · [Graph projections](whole/results/new-methods/inventory.csv) · [Fixed-pool scores](whole/results/new-ranks.csv) · [Ranker](atlas/project_rank.pl) · [Batch check](atlas/project_batch.pl) · [Path selectivity experiment](project-calibration.md)

These 28 difficult reports in seven repositories have been examined before. They are development evidence for this change. A hit means a method touched by the fix reached the first ten. It does not certify the explanation.

The union contains 492,233 explicit methods, 418,483 added to 73,750 earlier candidates. All 228 target IDs map unambiguously, including 152 outside the old pool. A method without a prior or graph signal receives zero and stays in the tie at the bottom. For AIRAVATA-2822 the old 20,532 becomes 87,988, tied at the last position. SQOOP-2779 and SQOOP-2864 return to the inventory but remain unhelpful in the 24-step search.

| Fixed variant | Hits / 28 | Gains | Losses | Without SQOOP-1400 and 2787, hits / 26 | Outside Sqoop, hits / 13 |
|---|---:|---:|---:|---:|---:|
| Unchanged prior | 8 | 0 | 0 | 8 | 4 |
| Receiver distance | 8 | 0 | 0 | 8 | 4 |
| Store followed by load | 10 | 2 | 0 | 9 | 5 |
| Argument supplying the store | 11 | 3 | 0 | 10 | 5 |
| Constant at the source | 9 | 2 | 1 | 7 | 4 |
| Combined | 9 | 2 | 1 | 7 | 4 |

There are 4,955 eligible store witnesses, 2,043 argument witnesses and 454 constant witnesses, counted across methods and snapshots. The combined score gains precisely the example used to develop it and a related fix to the same method. It loses SQOOP-2349. The prospective primary rule remains combined. Selecting the best row after seeing these data requires fresh evidence for that row. The strongest observed control still falls short of the 23 hits required here.

## Check the routes against the fixes

The [path table](whole/results/new-paths.tsv.gz) separates expression witnesses from the call graph. Choose scope all and mode values. The code review below used patches after scoring.

* [SQOOP-2787](https://github.com/apache/sqoop/commit/b84ebf1e8475946dad2e9e2a83d58280d715ef1c) moves from 77 to 2 with combined. At line 70 MySQLManager supplies MIN_VALUE via a setter. The witness passes through fetchSize and the getter. The fix sets zero for export and retains the old default elsewhere. This is the same default and method as the design example.
* [SQOOP-2349](https://github.com/apache/sqoop/commit/b0b7b4779c13101930f402fe3c7d832ea0a503f2) falls from 5 to 16. The pre-fix isolation level travels by a two-edge return from a constant. The change replaces it with an option read. The new heuristic rewards arguments stored in fields, missing this more direct mechanism. Other edited methods have paths through conf and connectString. Neither variable is the changed isolation level.
* [SQOOP-482](https://github.com/apache/sqoop/commit/32a9d56eadc0f6e32d3c9cee0707287c90541cb7) moves from 142 to 7 with the argument control. Both 22-edge witnesses reach PerfCounters.bytes via addBytes. The edited mapper methods wrote a record in pieces and inflated the record count. The patch collapses output into a single write while retaining the byte updates. This is a method hit with a misleading explanation.
* [CAY-2318](https://github.com/apache/cayenne/commit/584ed2892558b91ac300cd78bbe820db6f7fedf8) moves from 128 to 7 with the argument control. startCompoundEdit passes an adapter into TextCompoundEdit. The stored adapter is checked before updateModel. The patch gates edit registration on a key event. The path identifies the affected lifecycle but does not establish a missing keyboard event. Nineteen edited methods qualify as targets here.

This separates a shared-state mechanism, a return-value mechanism and changes in event order or multiplicity. For the latter, checking which method executed and how often can matter more than following the values passed in each invocation.

## Replay

From the atlas directory, set W to an existing scratch directory. The batch validates the projection checksums, graph IDs and declared counts against the build table. It separates scores from targets and calls the same ranker per report. The optional ATLAS_PACE_MS setting inserts a pause per thousand rows. It changes no score.

```sh
prove atlas/project_rank.t &&
perl atlas/project_batch.pl whole/results/new-methods whole/results/new "$W" > "$W/new-union.csv" &&
diff -u results/project-new.csv "$W/new-union.csv"
perl atlas/project_rank.pl whole/results/new-methods whole/results/new SQOOP-1400 "$W/example.tsv" > "$W/example.csv" &&
diff -u results/project-1400.csv "$W/example.csv" &&
gzip -dc results/project-1400.tsv.gz | cmp - "$W/example.tsv"
```
