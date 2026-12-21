# Which fixes are actually being found in collection 17?

**4 of 10 reports in three new projects, with 8 required.** Initialization, fusion, the earlier registered ordering, three individual compiler rules and the production union all find the same four reports. The registered union misses six. Outside source files named by recognized frames it finds 3 of 9. Two compiler screens fire but none of the three rules promotes any method. Recovering a missing assignment does not handle overwriting a valid field with a nullable parameter.

[Registration and independence](seventeenth-inputs.md) · [Cohort](https://github.com/moleus/cpg_rca/commit/daba6e6) · [Predictions](https://github.com/moleus/cpg_rca/commit/1a997ae93b5ef282374dd4ff6af7bd542da79bd8) · [Assessment](https://github.com/moleus/cpg_rca/commit/535a17fb9ee7c8c29ce83a552ea232ac9f236920) · [All cases](whole/results/seventeenth/evaluation/cases.csv) · [Ties](whole/results/seventeenth/evaluation/ranks.csv)

The [fixed sample](whole/results/seventeenth/eligibility.csv) uses the remote definition and the three projects that supplied eligible cases. The earlier initialization and selection labels were visible before the score receipts were published. The 70 new score receipts precede evaluation. Each best edited method under the union has a tie size of one. No hit depends on the order of tied candidates. The analysis below was done after predictions were frozen. These projects have now been studied.

## Coverage in the larger observation view

[All stages](results/seventeenth-stages.csv) · [Graph totals](whole/results/seventeenth/coverage.csv) · [Checked variable and path counts](results/seventeenth-witness.csv) · [File and frame sensitivity](results/frame-seventeenth.csv)

| Measurement | All 81 reports | 10 primary |
|---|---:|---:|
| Java paths per projection |74,413|9,535|
| Method declarations |685,784|84,150|
| Compiler-bound methods |683,719|84,059|
| Candidates before expansion |100,156|12,816|
| Candidates added |585,628|71,334|
| Edited methods initially retrieved |149 of 260|18 of 24|
| Edited methods declared, with expressions and mapped |260|24|
| Edits reached via values within 24 steps |153|11|
| Edits reached including receivers within 24 steps |176|16|
| Edits reached including receivers without a step limit |193|16|
| Edits retained by the hard filter |97|13|
| Reports with at least one edit left by that filter |26|7|
| Top 10 before and after the hard filter |16 → 10|4 → 3|

All 81 parent trees were projected twice. The manifest includes tests and examples. The earlier view uses at most six matched log methods and ten matched frame methods. The second uses every recognized location. Graph structure matches within each pair. The 13,701,028 nodes and 18,771,513 edges per view include 752,724 local declarations, 683,190 parameters, 201,773 instance fields and 125,385 static fields. The syntax inventory has 1,888 unbound locals, 3,353 unbound parameters and 701 unbound fields. There are 120,451 unbound accesses. All 3,014,712 explicit calls were visited. Of these, 1,449,293 resolve in the tree, 952,621 fall into the other category and 612,798 remain uncertain. Full file coverage gives no guarantee that these transitions are complete.

The earlier pool reached any edit in 40 reports, including 9 primary. Expansion covers all 74 labelled reports. The other seven have no edited method label. Among all 81, 32 have both a matched logger and stack method, 18 only a logger, 16 only a stack method and 15 neither. The hard filter would remove every labelled candidate for EAGLE-471, SLIDER-1236 and SLIDER-399. Even a perfect reranking of the survivors cannot meet the threshold of 8. The registered ordering keeps all methods. [Removing direct file names in headers or logs as well as frames](results/seventeenth-groups.csv) leaves two hits in eight reports. This is a retrospective restriction.

## Source and patch review

Each row gives the worst rank of the best labelled method. A label means that the method overlaps a change. The links go to the actual fixing commits. [Per-method data](results/seventeenth-edits.csv) separate the primary defect from other edits. The [checks](atlas/seventeenth_source.t) cover all 18 modified production Java files in the ten reports and the two Python files for SLIDER-1236.

| Report | Initial → union | What the patch changes |
|---|---:|---|
| [CARBONDATA-2016](https://github.com/apache/carbondata/commit/a597c2f9ba5213afd17fec223b5b5a4609c564bf) |860 → 611|A Long cannot be cast to Integer. The shared SHORT, INT and LONG branch of getMeasureDefaultValue parses all three as Long. The fix separates them. The diagnostic flags two other methods. A formatting change in getDictionaryDefaultValue also counted as a target.|
| [CARBONDATA-2646](https://github.com/apache/carbondata/commit/ca201604a89c1f1b73f02f160505c2c94d185095) |1 → 1|The sorter changes ERROR to WARN in the very method emitting the event. The report concatenates several timestamped log entries. This hit does not demonstrate localization beyond the logger.|
| [CARBONDATA-3371](https://github.com/apache/carbondata/commit/24753a924d8b6a4e01dfaff4f57db25626ba636d) |57 → 18|Compaction sees a byte-length mismatch and an invalid array index. The fix preserves column order and chooses a different iterator when columns drift. A saved path traverses static DataTypeUtil.converter from a call at line 629. The changes to ordering are at 608 and 619. That path does not isolate the cause.|
| [CARBONDATA-94](https://github.com/apache/carbondata/commit/4cff504cfb538fb7a3ebf3755df2ea968eb79b8b) |3 → 3|A header mismatch follows splitting on a delimiter interpreted as a regular expression. Both split sites gain escaping for special characters including the pipe.|
| [EAGLE-471](https://github.com/apache/eagle/commit/2cd17cbfa2a5788e9514a441c90d0e7076ca17ba) |39 → 45|The runtime names a nonserializable ThreadPoolExecutor. A pool created in an instance field at line 103 moves to a shared accessor inside execute. The earlier field initializer lies outside both method spans. The second label includes deleted blank lines.|
| [EAGLE-491](https://github.com/apache/eagle/commit/4b891ba01328ccc02a7d2d80dbbd7e4bc46e1284) |5 → 5|The initializer ranked fifth by the prior only corrects spelling in an unrelated error. The constructor ranked 18th needs to preserve a list when configuration is absent. See below.|
| [EAGLE-851](https://github.com/apache/eagle/commit/3523480c458b475763bf27c21c9f65929abeb478) |432 → 70|An overlong policy name reaches persistence. The request boundary gains validation and the field gains a length limit. A whitespace change in equals is also labelled.|
| [SLIDER-1236](https://github.com/apache/incubator-retired-slider/commit/9b6deb38efe44cd4e5cff26613e318383613d4be) |8,333 → 1,793|The old pool has no edit. Initialization places the sole Java label in a 7,583-way tie. Its only change is logging syntax for deleting a package. The startup delay is fixed in Controller.py and NetUtil.py by separating the initial wait from the idle interval. A Java method ranking cannot return that Python statement.|
| [SLIDER-399](https://github.com/apache/incubator-retired-slider/commit/4c808204d749f1504b768b12a98bf64f583e49d3) |1 → 1|The command includes agent.out. The patch stops treating multiple log directories as one path and uses the launcher placeholder. No receiver path reaches the labelled method, even without the step limit.|
| [SLIDER-905](https://github.com/apache/incubator-retired-slider/commit/7a8f39f46a140f560efb5ced8cf344f7b6b87327) |40 → 12|An external validator rejects node labels with host or rack restrictions. The request builder passes both, and escalation reuses the issued request. The patch keeps the label separately and omits it for host-specific requests. A spacing change on cancellation is the third label.|

## Which value actually failed?

In [DefaultDeduplicator](https://github.com/apache/eagle/blob/71f253c919afbcafbf2d125c56daeab6eec7abaf/eagle-core/eagle-alert-parent/eagle-alert/alert-engine/src/main/java/org/apache/eagle/alert/engine/publisher/impl/DefaultDeduplicator.java#L36-L114), the list has an initializer at line 36. The constructor overwrites it with a parameter at line 60. The observed enhanced for loop at line 114 reads that field. The patch guards the assignment against null. The normal [frame roots](whole/Whole.java#L209-L223) only use explicit calls and throws in the method. The loop's implicit iterator access is absent from that set. Reading the field is visible to the [exact line projection](whole/Extra.java#L18-L49). The constructor has distance two in that projection. The call-based and unbounded receiver projections both have no path to it. The saved ordinary path reaches a different field named deduplicator in AbstractPublishPlugin, six source lines away from its spelling fix.

A [post hoc replay](atlas/line_only.pl) uses all 84,150 candidates and keeps ties within each tier. First promote production methods at distance two in the exact-line projection. Then try the narrower rule that additionally requires no path in either the raw method projection or the unlimited receiver projection. Both comparisons use initialization as the secondary score. Neither rule sees labels during scoring. The narrower rule promotes one method across these reports. [Constructor rank changes from 18 to 4 with the broad rule and to 1 with the narrower rule](results/seventeenth-lines.csv). The initializer moves from 5 to 2 and 6 respectively. Each variant still gives four hits in ten by the any-edit metric. These are development results. They need a transfer check and do not count as another independent experiment.

The [joined-entry probe](atlas/JoinedLogs.pm) splits only accepted lines with repeated date, clock, severity and category prefixes. It preserves every character and keeps the original 2,000-character limit. The [298-report check](results/joined-entries.csv) finds just CARBONDATA-2646. The original entry starts with INFO from DataLoadExecutor. It contains eight recognized event prefixes, four of which expose the exact ERROR category and the changed message. Source and fix differ only in level. That first INFO severity is enough to prevent the old severity matcher from matching this ERROR call. There can be other reasons for missing a location. These boundaries establish no ordering across requests.

## Which score survives a stricter reading of the fix?

The [review ledger](results/seventeenth-roles.csv) records a judgment and the supporting edit for every label. It was written after inspecting the ranks. [Replay by report](results/seventeenth-reviewed.csv) keeps every candidate, score and tie in place and changes only what counts as a hit. It keeps empty target sets visible. All columns below retain ten reports as the denominator, even where an incident has no remaining Java target.

| Accepted changes | Reports with targets | Methods | Retrieved | Unlimited values | With receivers | Exact line | Initial hits | Two steps | Narrower rule |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Any edit |10|24|18|11|16|13|4|4|4|
| Drop formatting and unrelated changes |9|18|15|10|13|11|3|4|4|
| Retain only behavior changes relevant to the remote failure |8|12|10|5|7|7|1|2|2|

The last row additionally excludes a severity change in the emitter, a related fix on a later execution path and four supporting API or refactoring changes. The counts under values, receivers and exact line are methods. Exact line is a separate projection. The narrower rule finds SLIDER-399 and EAGLE-491 among the eight reports with such targets. Receiver paths reach a retained target in only five of those eight reports. Two of the other three have neither a receiver path nor an exact-line path to a retained target. They are EAGLE-471 and SLIDER-399.

These are developer judgments about plausible remedies. A single patch can contain several plausible causes, as in CARBONDATA-3371. Moving acquisition into execute in EAGLE-471 and enabling validation in EAGLE-851 are operational remedies even though the old field declarations sit outside method spans. We have no failing runtime replay or separate blinded adjudication. Keep the four registered hits and use the sensitivity rows only for diagnosis.

### A second hit on the wrong path

In CARBONDATA-94 the report names [validateCSV at line 139](https://github.com/apache/carbondata/blob/154a4d388b96f5a338d17290f67a09345aebbc7a/processing/src/main/java/org/carbondata/processing/csvload/DataGraphExecuter.java#L125-L150). The caller at 534 supplies the delimiter. The condition at 131 negates a boolean returned through the wrapper at 93. The underlying [header comparison](https://github.com/apache/carbondata/blob/154a4d388b96f5a338d17290f67a09345aebbc7a/processing/src/main/java/org/carbondata/processing/csvload/GraphExecutionUtil.java#L286-L312) splits the header at 292 and compares counts at 308. The saved shortest value path begins on the fallback return at 311, which also produces false. Path length alone cannot tell which return ran.

The header comparison is initially 18th. The method in third place has the same delimiter bug in a different operation. The observed validation runs at 148 before execution at 150. An exception there prevents that invocation from continuing into CSV input setup. A ranker could follow the branch guarding the observed error through its boolean forwarding methods, keeping other paths available for other invocations. This is a hypothesis for transfer testing.

## Replay

Run in the atlas directory after [input collection](seventeenth-inputs.md). The optional source checks require the old and new blobs of the modified production Java files in the ten selected commits, the old DataGraphExecuter.java in CARBONDATA-94 and both versions of Controller.py and NetUtil.py in SLIDER-1236. The tests disable automatic fetching. They read the sources without executing them.

```sh
prove atlas/checkpoints.t atlas/seventeenth_review.t atlas/seventeenth_source.t atlas/reviewed_roles.t
perl atlas/reviewed_roles.pl | cmp - results/seventeenth-reviewed.csv
SEVENTEENTH_INPUTS="$W/seventeenth" prove atlas/seventeenth_source.t
perl atlas/explicit_types.pl "$W" --seventeenth | cmp - results/seventeenth-types.csv
perl atlas/typed_observations.pl "$W" --joined | cmp - results/joined-entries.csv
perl atlas/line_only.pl seventeenth | cmp - results/seventeenth-lines.csv
```
