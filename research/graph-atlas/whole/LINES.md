# Do reached expressions intersect the change itself?

The peer reports that shortest witnesses can lead to unchanged statements inside a target method. Before examining ninth ranking results, extend the diagnostic to **all** reached expression locations in both 24-step receiver traversals on the 215 new reports. The earlier alignment comparison and eligibility counts are known. Keep the primary baseline and all scores frozen.

Use the zero-context Git diff between the direct parent and fix for evaluation only. Count deleted and replaced old-side lines, intersect each hunk with the mapped method span, and separately count pure insertions with an attachment at the preceding line or just before the declaration. No old-side line can be credited for an insertion. Require an unambiguous exact target ID and a positive receiver distance. Count the expression nearest the roots, and separately any reached non-root read, write, operation, literal, local or call within that method. Resolve nesting by the smallest enclosing explicit method. Record ambiguous ownership and skip those points. Keep the source expression start line. This check can miss multiline changes. Multiple expressions and other edits can share a line.

As a diagnostic for broad methods and large patches, circularly shift all changed old-side lines together within each target's inclusive textual span. The fraction of offsets yielding overlap is computed exactly. This includes nonexecutable lines. It is an artificial baseline for area, not a significance test and not a model of where developers make edits. Report counts for all 215 and the predefined 32 and 30 subsets. Count observations within a report separately from the number of reports. No diff enters the graph, root selection or any scorer.

## Comparison with all edited lines

[Per-target locations](results/ninth/edit-sites.csv) · [Graph identities](results/ninth/edit-index.csv) · [Checks and totals](results/ninth/edit-summary.csv)

The primary 32 reports contain 212 changed methods. Old-side edits are present in 188. The remaining 24 only have associated insertions under this rule. Among 34 reachable targets in 14 reports, 22 have an old-side edit in ten reports. A single shortest witness intersects the edit for nine targets in four reports. Considering all reached expression start lines yields 12 targets in six reports. The six are LENS-296, ODE-176, ODE-194, ZEPPELIN-135, ZEPPELIN-2515 and ZEPPELIN-4072. Their presence does not identify a causal statement. The circular offset comparison expects 4.89 overlapping targets, using even nonexecutable lines. The wider root list gives identical primary counts.

Across all 215 reports the original search reaches 289 targets in 144 reports. All reached sites intersect edits for 179 targets in 110 reports against 69 in 43 for the nearest witness. The shifted baseline expects 133.99 target overlaps. This group includes cases directly mentioned in the observations. With the wider root list, all reached sites intersect edits in 183 methods across 112 reports. The earliest location in a method is often a poor guide to the rest of the traversal.

```sh
python3 -B line_audit.py --work "$W" --pairs ../results/ninth-pairs.csv
python3 -B line_audit.py
```

The second command is an offline consistency check. It recomputes intersections and offset counts from the published line sets. Re-extraction also checks the Git parent and target labels.
