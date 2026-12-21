# Following local assignments past an earlier call in the same frame

The [statement audit](witness-contact.md) found two routes in FLINK-22966 that stop before a null dereference. The [new local analysis](atlas/NullableReturn.pm) recovers both producers in this development case. It adds **zero** hits to the previous 153 hard reports across other projects.

## One paired change

A rescaled subtask takes a branch in [StateAssignmentOperation](https://github.com/apache/flink/blob/aef798d7c85b397a96bd20b2ecec9ab105177551/flink-runtime/src/main/java/org/apache/flink/runtime/checkpoint/StateAssignmentOperation.java#L280-L304) that assigns two call results to locals. When no subtask has state, neither producer assigns a value inside its loop. Both return null. The caller tests isEmpty at the exact reported line. With both results null, evaluation fails on the first receiver. Without runtime data the general rule promotes both. A method hit for either one cannot establish which dereference failed.

The [previous matcher](project-returns.md) expected one simple assignment. Here each variable can be assigned on several arms and one call contains another call. We now balance nested arguments, find same-file producers on all earlier direct assignments to a receiver at the failure line and flag a literal null return or a returned local initialized to null with only nested writes. We reject ambiguous producer definitions and several explicit non-null guards. A primitive lexical check cannot prove which definition reaches a use. It can miss overloads, wrapped frames, multiple scopes and cross-file aliases. Both false negatives and false positives are possible.

[Before and after](results/nullable/paired.csv), both producer definitions remain visible. In the parent the new rule proposes the two edited accessors at 519 and 553. The earlier rule proposes neither. In the [fixed source](https://github.com/apache/flink/blob/649b5c9e6c077f268c339ba28eb3efe71c44164e/flink-runtime/src/main/java/org/apache/flink/runtime/checkpoint/StateAssignmentOperation.java#L519-L576) both return expressions substitute an empty list. Both flags disappear. This is a source comparison. No runtime execution of the incident is assumed.

## Check coverage before treating this as a ranking improvement

[Replay](results/nullable/audit.csv) across the complete 271 reports finds 24 with a recognized adjacent null-exception frame, 23 with a source stem and one with flagged producers. On the strict 60, the counts are 3, 3 and 1. Put all flagged producers first as a tie and retain the rest of the receiver-distance order. On FLINK-22966 the two edits have distance two, no closer candidate and 79 candidates through that tie. Their pessimistic rank becomes two. This raises receiver-distance Top-10 from 0 to 1 of 60. The same issue is in the 55 reports with no prior edited-method frame. We designed the rule using this case.

On the [historical hard set](mechanism-scores.md), 16 of 153 reports have the required exception and frame. A production source stem exists in 15. No producer passes even the assignment check. The prior stays at 46/153. On the larger cohorts the rule also flags ZEPPELIN-2471 and SCB-753. Neither proposed method is an edit. These misses remain in the tables.

Freeze the same secondary rule for intake fourteen before scoring. The source inventory for those reports has already been prepared. Compare with initialized. Preserve all original candidates. If a promotion contains no edit, a baseline hit can drop by at most the number of promoted methods. Report lower and upper hit counts until the exact ranks are known. Check method name, path and the declaration line inside the edited span only after extracting proposals. A tie containing an edit counts only when the entire promoted set fits in ten.

## Reproduce

Use the [original](original-graph.md) and [later caches](fourteenth-inputs.md) with the pinned Jira pages and Git snapshots. The reader disables on-demand fetching. For a partial mirror, pass an output path followed by `--inventory` to enumerate the required blobs first. It checks every input description or field digest. Frame selection limits this auxiliary signal to eligible receiver sites. Graph construction and ranking retain the full file and candidate inventories.

```sh
prove atlas/nullable_return.t
for w in original ninth tenth eleventh twelfth thirteenth
do
  perl atlas/nullable_audit.pl "$CACHE" "$w" "$OUT/$w-null.tsv" > "$OUT/$w-null.csv"
done
perl atlas/nullable_scores.pl "$OUT" original ninth tenth eleventh twelfth thirteenth | cmp - results/nullable/audit.csv
perl atlas/return_pair.pl "$CACHE" | cmp - results/nullable/paired.csv
```

## Fourteenth input check

With the rule frozen at [af15053](https://github.com/moleus/cpg_rca/commit/af1505349b170dd872c14fe1a54b84a8afd5a836), the [466 reports](results/nullable/fourteenth-null.csv) yield 47 adjacent null-exception traces at report level. A production source stem is present in 34 reports. One [candidate assignment](results/nullable/fourteenth-null.tsv) appears in PDFBOX-1049. It has neither recognized null-return pattern. The rule cannot change any score in this intake. No selection using edit labels was needed to establish that negative result.
