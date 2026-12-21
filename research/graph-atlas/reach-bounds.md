# Which changes in evidence could reach the threshold?

[Per-group counts](results/reach-bounds.csv) · [Reconstruction](atlas/reach_bounds.pl) · [Fourteenth results](whole/FOURTEENTH.md) · [Patch review](fourteenth-review.md)

**Adding single-direction call bonuses within 24 edges to unbounded receiver evidence still falls short.** On the 79 new reports the ceiling increases from 62 to 63. We need 64. In the 153 earlier reports it increases from 97 to 98. We need 123. These are counts of reports with an opportunity for a hit. They assume an oracle can promote the right methods and never penalize an existing hit.

## First applicable source of evidence

Count each report once. First take the initialized Top-10 hits. On the misses, record the first row in which any mapped edit is reachable. All graphs use the expanded roots and candidate inventory.

| First applicable row | Earlier 153 | New 79 |
| --- | ---: | ---: |
| Initialized hit | 46 | 22 |
| Value path within 24 | 30 | 19 |
| Receiver needed within 24 | 6 | 7 |
| Longer receiver-inclusive path | 15 | 14 |
| Follow calls from an observation within 24 | 1 | 1 |
| Follow callers within 24 | 0 | 0 |
| Mix both directions within 24 | 42 | 14 |
| Longer undirected call path only | 0 | 0 |
| No remaining connection in these searches | 13 | 2 |

The [two directed searches](whole/Whole.java#L274-L304) stop at 24. A longer directed path could still exist in a row labelled mixed. Switching directions can connect independent callers of a common utility. A path in the undirected graph is insufficient to establish a call sequence or causal influence.

A positive bonus only improves the rank of an edited method if some edit receives it. When no edit gets a bonus, every candidate formerly ahead of or tied with the best edit stays ahead or tied. This proves the bound for a fixed prior, fixed graph and nonnegative additions to reachable methods. Changing those assumptions changes the bound.

With arbitrary mixed call paths, the opportunity counts reach 140 and 77. Hard pruning actually retains edits in only 55 and 31 reports, removes all edits on 23 and nine prior hits and scores 28 and 13 hits respectively. None of these diagnostics replace the [registered result](whole/FOURTEENTH.md) of 23/79.

## The two disconnected cases

The [exception header audit](exception-headers.md) measures how often the first observation is available outside these examples.

These probes were developed after viewing the fixes. The [checks](atlas/drill_projection.pl) inspect the registered Jira fields, the two pre-fix files and the fixes. No new Top-10 hits are claimed.

**DRILL-3245.** The cause header in the report matches the exact thrown message in [two setup methods](https://github.com/apache/drill/blob/09e46df0dada514aeca16cf80a71fa7179f1d8ce/exec/java-exec/src/main/java/org/apache/drill/exec/expr/fn/impl/AggregateErrorFunctions.java#L31-L69) on lines 40 and 67. The classes have different input holders. Both expose the aggregate name SUM by annotation. The [fix](https://github.com/apache/drill/commit/287f52db0bd0125e0ad1b3408f22775224ee9494) removes this literal throw from both locations. The message identifies neither the selected class nor the runtime argument type. We have checked those two throw sites only. Other emitters in the same project may exist.

**DRILL-6764.** The error records the two logical projections passed to a merge rule. The consumer uses column indices 2 and 3. The input projection emits three expressions, for source columns 0, 1 and 3. Its valid **output** indices are 0, 1 and 2. The reported failing index and size are both 3. The [pre-fix visitor](https://github.com/apache/drill/blob/2bd26ffe34108f876184c63188122f2d49db4c4a/exec/java-exec/src/main/java/org/apache/drill/exec/planner/sql/handlers/ComplexUnnestVisitor.java#L76-L99) appends one right-hand expression for a left or inner join.

The [fix](https://github.com/apache/drill/commit/778e043f284921792403f6dc595050793a47ee02) enumerates all right-hand fields and accounts for the extra internal column. With two left and two right outputs the original projection emits three expressions, the new projection four. The reported reference to output 3 then becomes valid. This is a reconstruction of column counts. The log does not establish that this visitor constructed this particular plan.

The [reader](atlas/DrillProjection.pm) accepts adjacent simple projection operands of a MergeProjectRule in the same line. It counts only direct field references and requires the same failing index and size in an exception in the report. An expression involving a function is left undecoded. Repeated messages need not denote separate failures. Of [130 Drill reports](results/drill-projection.csv), this one contains both matching records. No other report matched the rule header. This evidence is too sparse to justify generalizing a ranking benefit.

## Reproduce

From the atlas directory use the published tables, cached Jira pages and the pre-fix and fix Git blobs for the two Drill examples. The accounting validates the original per-report primary decisions. The fourteenth family rows use retrospective patch tags. Blank checked cells mean this score was outside that comparison.

```sh
prove atlas/reach_bounds.t atlas/drill_projection.t
perl atlas/reach_bounds.pl | cmp - results/reach-bounds.csv
perl atlas/drill_projection.pl "$W/fourteenth" | cmp - results/drill-projection.csv
```
