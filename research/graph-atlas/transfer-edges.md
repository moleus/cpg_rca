# Which writes actually lead to a read in the graph?

Two shortest paths carry a local across a method boundary in source. Neither requires a global variable. In both cases an anonymous class captures the local. Neither path passes an edited line in the old source. The fixes illustrate two different reasons a real binding can be a poor explanation.

* In [FLINK-19740](https://github.com/apache/flink/blob/b45ee1f3101df32828e2b8b2ef691f22d3f2f3b3/flink-python/src/main/java/org/apache/flink/table/runtime/arrow/ArrowUtils.java#L630-L656), the assignment to `appendOnlyResults` at 635 and the anonymous iterator's read at 655 resolve to declaration 785720 in the parent graph. The read is the receiver of `next()`. The stack coordinate matches the line, but the selected callee differs. The [fix](https://github.com/apache/flink/commit/c7154214cd4996472178ed7091ee8cf4be864816) changes lines 651–652 to convert a schema time attribute. The code at 633 can also supply the iterator. This graph cannot decide which branch ran.
* In [FLINK-9684](https://github.com/apache/flink/blob/6f7dfc595bec03ecba5955e58a22f3da44445ca1/flink-runtime-web/src/main/java/org/apache/flink/runtime/webmonitor/history/HistoryServer.java#L101-L141), `flinkConfig` at 104 reaches the read inside `Callable.call` at 113 through declaration 582107. The path then traverses two constructor parameters and a condition to a log at 141. The [fix](https://github.com/apache/flink/commit/c2808986c5b5b75a17516e62ed98edb65cf39c73) inserts filesystem initialization after line 105. The missing call has no node in the original code. A configuration path to another consumer can explain why the method is a candidate without identifying what was missing.

Both are outside the strict group. These are source checks at the exact first parents in [the pair list](results/original-pairs.csv). The graph uses the method owning the syntax. It does not expose a JVM's internal representation of a captured local or prove that a callback ran.

## A read alone counts for less than a transfer

[Per-event data](results/transfer-edges.csv) · [Both search modes](results/transfer-summary.csv) · [Original census and warnings](whole/ORIGINAL-WITNESSES.md) · [Diff contact](witness-contact.md)

Recheck the ordinary shortest path for each of the 972 edits in 271 reports in each mode. Set aside the same 122 direct roots, even if they also have a positive-distance path. Of the 850 other edits, 366 have a values path within 24 edges and 389 have a path when receivers are included. Keep unreachable paths in the denominator. This audit describes those two original searches, including their depth limit. It does not measure all possible bindings or alter the ranking.

| Receiver mode | Transfer events | Edits | Reports | Reports crossing methods | After checking call pairing | Also touches an old line |
|---|---:|---:|---:|---:|---:|---:|
| Local | 52 | 46 | 31 | 2 | 15 | 7 |
| Parameter | 651 | 317 | 98 | 98 | 51 | 18 |
| Instance field | 259 | 223 | 87 | 85 | 55 | 24 |
| Static field | 16 | 16 | 4 | 1 | 1 | 1 |

The crossing column is a separate check on the whole row. The last two columns filter reports with transfers of that kind on a single path, independently of crossing. A report can contribute to multiple rows. For example, 44 local events follow an assignment edge, six follow control and two start at the binding. All 52 resolve to a read of the same declaration. Counting any local reference gives a different answer. A control edge alone does not establish a value. Of 16 static events, 15 carry method ID zero at the write, so their crossing status stays unknown.

For the 60 strict reports the receiver search has 129 witnesses among 239 off-root edits. Explicit transfers occur in 13 reports for locals, 39 for parameters, 33 for instance fields and zero for static fields. Alternative static routes are covered by the [separate existence check](whole/ORIGINAL-WITNESSES.md#existence-within-the-same-depth-budget). On the ordinary witnesses, seven distinct strict reports have a transfer between known different methods that passes call pairing and touches an edited old line somewhere along the path. Six involve parameters and five instance fields. Neither local capture occurs in this group. Even this intersection does not require the write itself to be changed, the receiver identities to coincide or the observation to match the exact failing call.

## Replay

Run from the atlas directory. No source download or code execution from Apache projects is needed to audit the saved edges.

```sh
prove atlas/transfer_edges.t &&
perl atlas/transfer_edges.pl "$W/transfer-summary.csv" > "$W/transfer-edges.csv" &&
cmp results/transfer-edges.csv "$W/transfer-edges.csv" &&
cmp results/transfer-summary.csv "$W/transfer-summary.csv" &&
awk -F, '$3=="receiver" && $4==1 && $9=="different" && $14==1 && $15==1 {
  seen[$1]=1
  if ($6=="instance") fields[$1]=1
  if ($6=="parameter") arguments[$1]=1
} END { print length(seen),length(arguments),length(fields) }' results/transfer-edges.csv
```

Local and parameter events require a `use` edge from a declaration or explicit write to the same binding's read. For arguments, compare the actual expression's owner with the formal read's owner. Compare an explicit field write with the read after consecutive `store` and `load` edges through the matching declaration ID. Check kind, name and ID within the graph. The same field declaration can stand for several objects. Missing owner IDs remain unknown. Patch contact is blank for unassessed reports. Call compatibility excludes observed mismatches and ambiguous pairs. It allows unrelated unresolved calls and gaps across field transfers.
