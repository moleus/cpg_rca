# Which misses could better path ranking repair?

On the 228 previously scored reports, the registered baseline hits 75. **64 more reports have a return-consistent path to an edit, 75 have only the call channel of those two, and 14 have neither.** These three groups partition the misses. The 157 reports from projects outside the archive have 53 baseline hits, 34 misses with consistent paths, 57 with only the call channel and 13 with neither. The call channel here allows either direction and changes of direction. It does not assert a real stack or even a data transfer.

The [report table](results/target-families.csv) retains each earlier patch hypothesis. The [grouping script](atlas/target_families.pl) combines related hypotheses for a retrospective comparison. It adds dispatch for FREEMARKER-42, initialization for MARMOTTA-298 and planning for MARMOTTA-657 from the [three source reviews](sixteenth-review.md). Patch details and these groups stay out of scoring. The groups are a guide to investigation. They do not prove the cause of an individual failure.

## Where the losses differ

Each cell counts reports with at least one target at that stage. Paths use the receiver-inclusive data graph with unlimited depth. The last column counts baseline misses for which at least one such path passes the [return check](return-coverage.md). Hard and baseline are separate Top 10 decisions over the same original reports.

| Review group | Reports | Retrieved | Mixed calls | Path | Consistent | Hard | Baseline | Miss with consistent path |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Conversion, representation and buffers | 58 | 47 | 52 | 32 | 23 | 7 | 21 | 14 |
| Validation and configuration | 36 | 36 | 34 | 22 | 18 | 10 | 12 | 11 |
| State and context | 32 | 31 | 28 | 15 | 12 | 4 | 11 | 8 |
| Resource lifetime and retries | 27 | 25 | 25 | 15 | 14 | 7 | 11 | 6 |
| Concurrency and coordination | 20 | 17 | 20 | 12 | 11 | 3 | 7 | 7 |
| Planning, ordering and generated code | 20 | 12 | 19 | 15 | 13 | 2 | 4 | 10 |
| Failure handling and diagnostics | 16 | 15 | 14 | 8 | 6 | 4 | 7 | 3 |
| Dispatch, dependencies and tools | 9 | 7 | 9 | 7 | 6 | 0 | 2 | 5 |
| Uncertain patch link | 8 | 4 | 4 | 1 | 0 | 0 | 0 | 0 |
| No production method under current rules | 2 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| All | 228 | 195 | 206 | 128 | 103 | 37 | 75 | 64 |

All ten potentially recoverable planning misses are in Pig (seven) or Drill (three). Only three planning reports are in the archive-disjoint group. A gain in this group needs a test in other projects.

For conversion and representation, 16 of 37 archive-disjoint reports are baseline misses with a mixed call path but no consistent data path. In NUTCH-2386 the patch changes which characters are escaped during URL normalization. In SUREFIRE-2063 it changes whitespace handling after property interpolation. The value a formatter emits may be used by a different component before an error appears. A useful additional test would link a failing value fragment to its possible transformations and check the same match rate on unrelated methods.

## Does the older path convention change the result?

Rechecking all 1,027 target paths against [current production exclusions](atlas/ApacheFields.pm) leaves 1,021 methods in 226 reports. Four labels were under src/it and two were in TCK tests. PHOENIX-1005 moves from 27 to 225 and PHOENIX-4289 stays at four. [PHOENIX-4171](twelfth-review.md) changed a static default outside a method. [JDO-246](thirteenth-review.md) changed test expectations. Both lose all method labels. Keeping the original denominator and counting both as misses still gives 75/228. Restricting to reports with a current production label gives 75/226. Every report has the same number of targets with a consistent path under either definition.

These checks address path conventions only. For MARMOTTA-298, the graph reaches the edited constructor through an output field, while the actual missing assignment involves a different field. Even a Top 10 hit with a consistent path needs a check on the specific variable.

```sh
set -eo pipefail
perl atlas/target_families.pl | cmp - results/target-families.csv
prove atlas/target_families.t
```
