# Which paths through local and shared values survive the return check?

A local variable can carry the result of a call into a log long after the called method returned. Two examples below are from historical projects. We checked their source and recorded log fields against the parent and issue hashes in the [pair table](results/fourteenth-pairs.csv). The [saved steps](whole/results/fourteenth/variable-census/paths.csv) distinguish the symbol, call site and expression. A field in this table means an instance field or a static field. Being static does not imply a write was observed during the incident.

## PIG-3552, a size of minus one

The [old URI check](https://github.com/apache/pig/blob/0ae7f1d024767140d97e8f17fbf35dec14a4b384/src/org/apache/pig/impl/util/UriUtil.java#L33-L41) returns false at line 40 for an unrecognized scheme. Its caller [tests the result at line 113](https://github.com/apache/pig/blob/0ae7f1d024767140d97e8f17fbf35dec14a4b384/src/org/apache/pig/backend/hadoop/executionengine/mapReduceLayer/InputSizeReducerEstimator.java#L99-L126). Inside that branch the size increases at line 119 and foundSize becomes true at 120. The caller of this calculation saves the returned size in a local at [line 80 and logs it at 82–83](https://github.com/apache/pig/blob/0ae7f1d024767140d97e8f17fbf35dec14a4b384/src/org/apache/pig/backend/hadoop/executionengine/mapReduceLayer/InputSizeReducerEstimator.java#L80-L86).

The 12-edge route to the log passes the return check. It includes the conditional size update, two returns, a local and no field. The recorded size was -1. The conditional expression at 126 explicitly returns -1 when foundSize stays false. That branch can be taken precisely when a write did **not** happen. The [extractor](runtime/VariableGraph.java#L266-L271) emits a control edge and gives both alternatives the same option label. A search following the update cannot tell which arm supplied the logged value. A value-aware diagnostic should retain the predicate, the constant branch and the checks that could prevent a write. A matching constant alone cannot rule out other ways to obtain the value.

The [change](https://github.com/apache/pig/commit/56f26f1f15b3869b411e9ffcf099ae533f5f45d9) adds the viewfs scheme to both URI tests. The scheme appears in the issue description and in none of the three recognized logs. Using it as an input would change the experiment. The best registered rank was 550.

## PDFBOX-1595, a zero offset

The [parser](https://github.com/apache/pdfbox/blob/6149cc070bd6e1fd394ed85b8f234ed8cb6f4234/pdfbox/src/main/java/org/apache/pdfbox/pdfparser/NonSequentialPDFParser.java#L482) passes startXrefOffset to [setStartxref](https://github.com/apache/pdfbox/blob/6149cc070bd6e1fd394ed85b8f234ed8cb6f4234/pdfbox/src/main/java/org/apache/pdfbox/pdfparser/XrefTrailerResolver.java#L227-L244). The graph reproduces the argument, parameter read, string concatenation and warning in four edges. The recorded warning reports position zero. The first method ranked first. The value in the message alone cannot establish why the lookup failed. Even here, the code checks a separate map before emitting the warning.

## Verification across intakes 13–16

Of 350 targets in the 92 historical reports with the required exports, 82 had a saved receiver-inclusive path within 24 edges. The types below describe that first witness only. They overlap. An alternative can use different symbols.

| First witness | Count | Passes | Alternative within 24 | Alternative beyond 24 only | None consistent |
|---|---:|---:|---:|---:|---:|
| All | 82 | 49 | 8 | 12 | 13 |
| Local | 21 | 8 | 4 | 8 | 1 |
| Parameter | 65 | 32 | 8 | 12 | 13 |
| Instance | 51 | 38 | 4 | 7 | 2 |
| Static | 2 | 0 | 0 | 2 | 0 |
| Local or parameter without field | 23 | 5 | 4 | 3 | 11 |

Both static examples in [Drill](variable-witnesses.md) fail at 24 edges and reach the same target at 26. The alternative distance does not establish that the alternative visits the same static field or the changed map entries. For the 23 first paths with a local or parameter but no field, the audit also checks the absence of storage edges. Five pass without any replacement. These include the two examples above.

The [per-method table](results/variable-returns.csv) includes a separate 32 edits from intakes 17–18. Earlier intakes lack comparable variable exports. A missing short path carries no symbol evidence in this table. It can still have a positive distance in the unlimited search.

```sh
set -eo pipefail
perl atlas/variable_returns.pl | cmp - results/variable-returns.csv
prove atlas/variable_returns.t
```
