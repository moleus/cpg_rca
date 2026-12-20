# Does Java source order change attribution?

In the [original corpus](ORIGINAL.md), all 229 revisions with missed syntax have unbound methods. Neither of the other two Flink revisions nor any of the 40 ZooKeeper revisions has either symptom. The FLINK-22820 parent has 15 pairs of identical path suffixes after the last /java/ directory. File names alone cannot establish duplicate types or causality.

The [probe](../atlas/order_probe.py) runs the full [coverage overlay](COVERAGE.md) twice. The first run must reproduce the published digest, file and method inventory, bound count, source call count and recovered site count. Collect package plus declared top-level type from the syntax trees. For every set of files sharing such a type, reverse their slots in the compiler input. Merge overlapping sets first. All other slots, all bytes, all observations and the JDK stay fixed. No cap or deletion. The positive control has duplicate p.A declarations and an outside caller. The negative control moves one A to package q.

Match calls across runs by path, start and end offsets and syntax kind. Record every call in conflicting files, every recovered call and every call resolving to a method in a conflicting file. Track both gains and losses of method bindings by path, line range and name with multiplicity. A recovered site outside a conflict that leaves this capture set is unobserved, never assumed bound. Counts for a file in the paths table repeat if it declares several conflicting types. The changed-source count covers only captured sites with a source declaration on both sides. A switch of method owner in an unrelated file would make the original single-target edge unreliable. A different input order alone cannot determine which module was loaded in production.

Run from graph-atlas in the original cloud workspace using the same JDK and environment as the coverage replay. The runner writes under `$O/order-checkpoints`, isolated from the frozen build.

```sh
python -Bm atlas.order_probe "$O" FLINK-22820 FLINK-16626 ZOOKEEPER-1319
```

This diagnostic does not change any ranking or eligibility rule.

## What changed when only declaration order changed

**The order selects a declaration even for callers in other files.** In the three Flink parents with missed visits, all 874 unbound methods and all 2,024 recovered calls were in files with conflicting top-level types. Only 10,952 of 192,098 uncertain calls were there (5.70%). A different mechanism is needed to explain most uncertain targets.

[Case counts](results/order/cases.csv) · [Declarations and paths](results/order/paths.csv) · [Reference counts](results/coverage/cases.csv)

| Parent | Duplicate types / files | Unbound methods before → after | Missed by original traversal before → after | Old misses now bound to source / other / unknown | Outside sites with a different source method |
|---|---:|---:|---:|---:|---:|
| FLINK-22820 | 15 / 30 | 570 → 571 | 1,572 → 1,596 | 332 / 295 / 945 | 87 |
| FLINK-16626 | 19 / 40 | 302 → 423 | 420 → 525 | 136 / 176 / 108 | 283 |
| ZOOKEEPER-1319 | 0 / 0 | 0 → 0 | 0 → 0 | 0 / 0 / 0 | 0 |
| FLINK-1453 | 2 / 4 | 2 → 6 | 32 → 42 | 22 / 8 / 2 | 0 |
| FLINK-1115 | 1 / 2 | 0 → 0 | 0 → 0 | 0 / 0 / 0 | 0 |

The two extra parents are the smallest Flink trees with and without misses by Java file count. Counts refer to occurrences in each parent. Each of the 37 conflict groups crossed module boundaries as measured by the closest ancestor directory containing a tracked pom.xml. Two groups in FLINK-16626 contained three declarations each, explaining its 21 duplicate diagnostics for 19 types. Across the four Flink parents, ten groups had identical Git blob IDs throughout the group. In FLINK-1115 the only conflict was the empty quickstart Dummy class in Java and Scala examples. A duplicate diagnostic alone does not imply a missing method.

In FLINK-22820 the two SqlValidatorImpl declarations are in flink-table-planner and flink-table-planner-blink. Before reversal, the planner file had 264 unbound methods and 774 missed calls. After reversal, those counts were zero and the blink file had 264 and 774. Across the three affected parents, 845 formerly unbound methods acquired bindings while 971 others lost theirs. Of the 2,024 original misses, 490 became source calls, 479 obtained other executable symbols and 1,055 remained unknown. Only 53 sites remained in the recovered set under both orders. The reversed input produced 2,163 misses in total. The overlay visited every explicit site in both orders.

### Calls outside the conflicting files

| Affected parent | Outside calls | Unknown before → after | Switched source | Gained source | Lost source |
|---|---:|---:|---:|---:|---:|
| FLINK-22820 | 583,033 | 95,192 → 95,192 | 87 | 0 | 0 |
| FLINK-16626 | 446,772 | 73,354 → 73,381 | 283 | 7 | 34 |
| FLINK-1453 | 94,170 | 12,600 → 12,600 | 0 | 0 | 0 |

Across 1,123,975 outside calls, 411 changed recorded binding. Of these, 370 kept a source target but changed its path, line range or method name. Changes between two external symbols are invisible because both are encoded as other. A path change can point to identical code in a different module. No runtime owner or change in ranking can be inferred from this diagnostic.

### Validation and replay

The first run stopped on SafeRexVisitor.INSTANCE in RexSimplify.java, line 1149 of FLINK-22820. JDK 21.0.13 represents the bare enum constant as a constructor with an absent end offset. The probe now requires the same initializer object in the enclosing enum member and uses the member's valid end position in that case. The unique call key and strict positive length checks still apply. An additional duplicate-enum fixture exercises both positions in both orders. The two original controls retain their expected results. The positive control switches one outside caller. The distinct-package control changes none.

For the published tables, repeat the diagnostic with complete capture enabled. The ordinary capture and full capture were checked independently on all five parents. Each initial digest matched the frozen coverage result. The full pass requires the same call keys in both orders and reconciles all three binding categories with compiler totals. It contributes the inside and outside counts. The enum columns count uses of the declaration span among captured calls. In total 1,241,012 explicit sites matched one-to-one. The run analysed source with annotation processing disabled. No Apache program was executed.

```sh
ATLAS_ORDER_ALL=1 python -Bm atlas.order_probe "$O" FLINK-22820 FLINK-16626 ZOOKEEPER-1319 FLINK-1453 FLINK-1115
```
