# Does Java source order change attribution?

In the [original corpus](ORIGINAL.md), all 229 revisions with missed syntax have unbound methods. Neither of the other two Flink revisions nor any of the 40 ZooKeeper revisions has either symptom. The FLINK-22820 parent has 15 pairs of identical path suffixes after the last /java/ directory. File names alone cannot establish duplicate types or causality.

The [probe](../atlas/order_probe.py) runs the full [coverage overlay](COVERAGE.md) twice. The first run must reproduce the published digest, file and method inventory, bound count, source call count and recovered site count. Collect package plus declared top-level type from the syntax trees. For every set of files sharing such a type, reverse their slots in the compiler input. Merge overlapping sets first. All other slots, all bytes, all observations and the JDK stay fixed. No cap or deletion. The positive control has duplicate p.A declarations and an outside caller. The negative control moves one A to package q.

Match calls across runs by path, start and end offsets and syntax kind. Record every call in conflicting files, every recovered call and every call resolving to a method in a conflicting file. Track both gains and losses of method bindings by path, line range and name with multiplicity. A recovered site outside a conflict that leaves this capture set is unobserved, never assumed bound. Counts for a file in the paths table repeat if it declares several conflicting types. The changed-source count covers only captured sites with a source declaration on both sides. A switch of method owner in an unrelated file would make the original single-target edge unreliable. A different input order alone cannot determine which module was loaded in production.

Run from graph-atlas in the original cloud workspace using the same JDK and environment as the coverage replay. The runner writes under `$O/order-checkpoints`, isolated from the frozen build.

```sh
python -Bm atlas.order_probe "$O" FLINK-22820 FLINK-16626 ZOOKEEPER-1319
```

This diagnostic does not change any ranking or eligibility rule.
