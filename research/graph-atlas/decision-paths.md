# Follow the condition that caused an error to be reported

**Historical replay on 28 reports found eight hits with every rule. No report crossed the Top 10 boundary.** In [the late validation example](seventeenth-review.md#a-second-hit-on-the-wrong-path) one edited method really does determine whether a guard fires. That observation motivated this check.

## How to read the graph

[DecisionSource](atlas/DecisionSource.pm) reads the saved shortest paths. From a throw or an error, fatal, warn, warning or log call, go backwards along a control edge to an if guard and then its condition. Follow transforms and local assignments or uses. On reaching a source call, the return edge identifies its method result. Continue across a yield and another return for a method whose value comes from a second call. The argument control starts instead with an operand of the logging call. It uses the same return test. Every selected result must map uniquely to a declaration by path, start line and method name. The reader counts missing and ambiguous lookups. A result can correspond to a declaration without a body.

An accepted path indicates a possible dependency. The graph records control in both branches of an if. It does not record which branch ran, the selected return statement, the receiver identity or concrete argument values. A saved search tree retains only one shortest predecessor. Another root in the same method can hide the relevant edge. A path through two returns can also traverse work in a substantial method. It need not indicate a simple wrapper.

## Check against the original edges

On [the complete SQOOP-1400 graph](whole/results/SQOOP-1400.all.tsv.gz) the logger at node 67173 is controlled by guard 67168. The negated test reaches a call to runMergeJob and the result node 37931. That method returns a call to runJob at 38091, whose result node 37881 belongs to method 1894. [Tests](atlas/decision_paths.t) verify all returned paths against the original edges and owning methods, and compare the compact and complete values trees.

The fix in SQOOP-1400 changes [the default fetch size](project-scope.md). Following the guard finds the job reporting failure. It does not reach that default. The best edit falls from 248 to 251 under the predicate rule.

## Historical development replay

The [earlier release](whole/EIGHTH.md) keeps the values tree P0 for all 28 graphs. That tree starts at matched log calls as well as calls and throws in matched frame methods. The [replay](atlas/decision_history.pl) checks each compressed file, graph identity, tree size and method inventory. It retains all methods and promotes marked production methods outside the matched roots as a single tier. It breaks ties by the prior score with the worst rank in each remaining tie. The prior agrees with [the published full pools](results/project-new.csv) in every case.

All 492,233 declarations and 228 edit keys participate. The 89,014 visited nodes include 2,891 result nodes reached through returns. There are 23 qualifying paths in ten reports, with no missing or ambiguous declaration matches among them.

| Rule | Promoted methods | Reports with promotions | Hits in 28 | Better ranks | Worse ranks |
|---|---:|---:|---:|---:|---:|
| Initialized |0|0|8|0|0|
| Predicate |21|9|8|0|8|
| Predicate with two or more returns |5|5|8|0|4|
| Message argument |2|2|8|0|2|

[All ranks](results/decision-history.csv). This is an exploratory test on previously inspected projects. The 28 reports are separate from the 228-report transfer group. The numerical coincidence with the number of edit keys is incidental.

## Fixed follow-up on stored streams

Use all ten reports from intake 17 as development and the 228 non-original rows from [typed observations](results/typed-observations.csv) as historical transfer. Verify every all-roots stream against its previously published receipt. Use [the same reader](atlas/decision_paths.pl) on P3 (logs) and P4 (logs plus exact frame lines). In P4 a throw has to be present as a root to count. The main rule is the union of predicate marks from both modes. Keep both modes separately, the two-return rule across both and the argument control across both. Restrict promotions to production methods with zero all-view role. Apply one tier above the initialized order, then separately above the locked intake 16 order if all scores are available. Keep all candidates and the worst tie rule. Count visits, recognized paths, ambiguous results, promoted methods and gains and losses at ten. Keep empty sets and errors visible. Preserve the any-edit metric and report the behavior-only sensitivity separately on the ten. No change to the prospective measurements.

The script accepts one uncompressed Whole stream. The S row contains graph digest, method count, result occurrences, missing, ambiguous and accepted occurrences. Each W row contains mode, method ID, result node, kind, root, guard (zero for argument), return count and remaining node IDs from condition or operand to result. The enclosing replay must check the archived stream checksum separately.

```sh
prove atlas/decision_paths.t
gzip -dc whole/results/SQOOP-1400.all.tsv.gz | perl atlas/decision_paths.pl
perl atlas/decision_history.pl > "$W/decision-history.csv" &&
cmp "$W/decision-history.csv" results/decision-history.csv
```
