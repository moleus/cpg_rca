# Exact frame lines and two compiler hypotheses

## Plan before analysis

The [seventeenth review](../seventeenth-review.md), its two line rules, the [per-edit sensitivity](results/seventeenth/sensitivity/edits.csv) and historical measurements are known. The ten latest reports are development. The transfer group is exactly the 228 rows other than original in [the typed observation index](../results/typed-observations.csv). It is historical and partly involved in fitting or model selection. Use the same frozen weights as intake 16 everywhere, including intake 14. Do not select a model or change the 4/10 result. Retain all reports and failures. Also show transfer after removing any [archive overlap](../results/archive-cases.csv), including projects shared with an archive. Show per-wave counts. No new projects or builds.

### Evidence and candidates

Check every pre-fix Java tree and content against Git object IDs, manifest, file count and published candidate inventory including non-production methods. Read one snapshot at a time. Use only logs, exception headers, frames and recovered diagnostic fragments from the frozen extractor and the previously published pre-fix features. Routing uses IDs outside the scorer. Never pass narrative, labels, edit roles, fix revisions, outcome or issue names to a detector. Save hashes for ordered candidates, evidence, scores and promotions before joining targets. Recheck the published 17th score receipts and the pre-existing 24 × 7 ranks by reference and digest. Keep all existing files and weights fixed. For an unavailable computation record its failure and withhold that prediction. Count missing rankings as misses and disclose affected denominators. No substitution of a different model.

### Fixed arms

Use both the archived initialization and the intake 16 registered score (frozen future fusion, then the recovered error tier without distance preference). Prioritize one binary tier of production methods, preserving the base order and all ties within each tier. No hard pruning. Compare each arm separately to both bases. For no trigger or no accepted mark carry the original order through. Evaluate these arms without fitting.

* **line_two** and **line_only** replicate [the Perl implementation](../atlas/line_only.pl). Require all_raw_exact equal to two. The latter also requires negative all_raw_methods and all_deep_receiver. For the available ninth-wave relocation control replace only raw_exact with the archived moved_exact, leaving all other columns and both scores fixed. Report the affected subset separately. The existing relocation is a text alignment control, not a random perturbation.
* **loop** requires a NullPointerException and a uniquely located Java application frame with a line on the expression or header of an enhanced for loop. Resolve the direct iterable expression to a nonstatic instance field with a non-null initializer (new object, new array or non-null literal). In the same declaring class find a constructor assigning a parameter directly to that field. Reject assignment under conditional control, guarding checks or early exits on the parameter before assignment and explicitly non-null parameters. Reject local shadowing, unrelated frames, other classes and unresolved symbols. Promote the constructor only. Also report the number of frame, loop, field, initialized field and assignment candidates and rejections. Compare to distance two without requiring that distance for this rule.
* **numeric** requires a ClassCastException with distinct observed actual and expected boxed numeric Java types in the same cast diagnostic. Support Byte, Short, Integer, Long, Float and Double, with INT or INTEGER for Integer. In a method returning Object, look for a positive type-test branch (equality, equals or a switch case for the expected type). Match a direct return or assignment of the actual wrapper's parse operation inside that branch. Allow transparent parentheses and casts. Do not infer a type from a filename, variable name or project. Ignore ambiguous nested branches, unrelated parser owners, shadowed types and nested class or lambda bodies. Promote the method. **swapped** exchanges actual and expected and runs the same detector. This is a negative control.
* **combined** is the union of loop and numeric marks, with no additive stacking. The primary descriptive contrast is combined versus each unmodified baseline on the 228 earlier cases. Also compare to the two line rules. Do not combine in the swapped control.

### Audit and tests

Use a separate compiler visitor over complete snapshots for triggered rules and reconcile path and method inventories. Before running on reports, freeze the executable rules and test valid cases, wrong line, guard, non-field, missing initializer, wrong owner, swapped types and ambiguous nested branches. Check exact line positives, exclusions, production filtering, ties across tenth, no triggers and unlabelled cases. Reconstruct raw_exact witnesses on all ten development snapshots with unchanged Whole, report competing two-step candidates and verify distances against the archive. Keep node IDs, operations, owners, lines and edge classes. Use labels only to inspect saved results. Preserve unreachable or ambiguous witnesses.

Report worst-tie rank per uniquely mapped edit, Top 10 hits and paired gains/losses for reports and edit keys, Top 1 and MRR@30 by report. Keep empty sets in the report denominator. For development evaluate both the original labels and the peer's behavior-only labels. For transfer use the published target set. Report exact two-sided project sign flips of net report changes as descriptive checks, with no claims of independent validation. Record compiler errors, missing evidence, failures and limitations. Do not extrapolate a general success rate from post-hoc results.

## Results and decision

**Keep the registered result at 4/10.** Only one of those four hits survives the behavior-only definition. The exact-position and constructor rules recover a plausible remedy on a known case. Across the 228 earlier cases, no production method satisfies the isolated rule, no constructor qualifies and no observed cast satisfies the numeric screen. Promoting every two-step neighbor hurts both base rankings.

[Reports](results/line-transfer/cases.csv) · [Individual edits](results/line-transfer/edits.csv) · [All summaries](results/line-transfer/summary.csv) · [Every Top 10 transition](results/line-transfer/transitions.csv) · [Input quality and deletion experiments](LINE-QUALITY.md) · [Size-matched random control](LINE-PLACEBO.md) · [Shared numeric branches](SHARED-NUMERIC.md)

### Historical comparisons

The 228 earlier reports from 46 repositories have 1,027 unique mapped edit keys and 3,159,772 candidate occurrences. We ran the same frozen intake 16 policy throughout, including its feature weights fitted using earlier intakes. Some historical observations contributed to fitting and selection. Absence of archive overlap removes 71 cases, including all cases in projects shared with the archive. It cannot remove exposure to this research. Treat every comparison as retrospective.

| Group and base | Base hits | line_two hits | Gains / losses | Base edit hits | line_two edit hits | Edit gains / losses | Two-sided project p for reports |
|---|---:|---:|---:|---:|---:|---:|---:|
| 228, initialized | 63 | 59 | 1 / 5 | 86 | 83 | 2 / 5 | 0.125 |
| 228, registered | 75 | 65 | 1 / 11 | 96 | 85 | 2 / 13 | 0.015625 |
| 157, initialized | 47 | 44 | 0 / 3 | 64 | 61 | 0 / 3 | 0.25 |
| 157, registered | 53 | 48 | 0 / 5 | 67 | 60 | 0 / 7 | 0.125 |

Registered Top 1 fell from 19 to 11 and MRR@30 from 0.1522 to 0.1178. Initialized Top 1 fell from 18 to 13 and MRR@30 from 0.1356 to 0.1128. Only DRILL-802 entered Top 10 for either base, moving from 119 to 5 and from 46 to 4 respectively. Its project overlaps the archive. The project tests flip the sign of each repository's net report change. They are descriptive and unadjusted for selection or multiple comparisons.

The prespecified combined comparison retained 63 and 75 hits with three missing rankings, counted as misses. None of those reports was a Top 10 hit. Missing predictions reduced MRR@30 to 0.1353 and 0.1519. The [technical replay](LINE-QUALITY.md#parser-and-provenance) restored full coverage, with zero promotions. The unchanged hits in this comparison cannot establish equivalent accuracy on eligible diagnoses.

The relocation control covers only the 32 selected ninth-wave reports. Six reports with 20 edited methods have 18 textual shifts. Across the six the broad tier activates on five original inputs and six relocated ones. On either base both versions retain 1/6 report hits and 1/20 edit hits, with zero Top 10 crossings. Across all 32 each version retains 11 report hits. Neither isolated version activates. Relocation changes only the exact-distance input. The comparison cannot recover the running release.

### Which hits were real remedies?

[All 168 original ranks](results/seventeenth/sensitivity/edits.csv) · [Review roles](../results/seventeenth-roles.csv) · [Independent score reconstruction](seventeenth_verify.py) · [Frozen positions](../results/seventeenth-lines.csv)

The existing independent reconstruction was reused. The historical hashes and the reconstruction from cached numerical features agreed for 24 edited keys under all seven models. All seven found the same four methods. CARBONDATA-2646 method 9396 changes log severity. CARBONDATA-94 method 4630 is on the parallel CSV input path. EAGLE-491 method 1156 fixes spelling in init. Only SLIDER-399 method 2566 retains the behavior role among these hits. The review labels are developer judgments based on a patch. Runtime causality remains unverified.

| Report and key | Initialized | Fusion | Registered | Field | Dispatch | Clause | Union |
|---|---:|---:|---:|---:|---:|---:|---:|
| EAGLE-491 constructor 1189 | 18 | 16 | 16 | 16 | 16 | 16 | 16 |
| EAGLE-491 init 1156 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| CARBONDATA-94 validation 4635 | 18 | 13 | 13 | 13 | 13 | 13 | 13 |
| CARBONDATA-94 input setup 4630 | 3 | 3 | 3 | 3 | 3 | 3 | 3 |

On the ten development reports the two bases have the same Top 10 counts for every arm below. Behavior retains 12 edits across eight reports. Empty sets for CARBONDATA-2646 and SLIDER-1236 count as misses.

| Rule | Reports with a promotion | All reports / 10 | Behavior / 10 | All edits / 24 | Behavior edits / 12 |
|---|---:|---:|---:|---:|---:|
| Base | 0 | 4 | 1 | 4 | 1 |
| line_two | 6 | 4 | 2 | 5 | 2 |
| line_only | 1 | 4 | 2 | 5 | 2 |
| loop or original combined | 1 | 4 | 2 | 5 | 2 |
| Original numeric or swapped | 0 | 4 | 1 | 4 | 1 |
| Supplemental shared | 1 | 5 | 2 | 5 | 2 |
| Supplemental shared swapped | 0 | 4 | 1 | 4 | 1 |
| Supplemental shared with loop | 2 | 5 | 3 | 6 | 3 |

The [shared-selector supplement](SHARED-NUMERIC.md) was designed after the initial rule failed to accept an OR of positive type tests. Its extra hit therefore has no standing as prospective evidence. The two line rules reproduce the archived Perl results on initialized, including all 3,153 per-key base and alternative ranks on the selected 238 reports.

### Exact paths and their limits

[Graph inventory](results/line-transfer/graphs.csv) · [All edits and all two-step competitors](results/line-transfer/witnesses.csv) · [Ordered node chains](results/line-transfer/hops.csv)

Whole was unchanged. For all ten snapshots the ordered structural dumps reproduced the published graph digests. An independent reverse breadth-first traversal reproduced every raw_exact, raw_methods and deep_receiver distance over all 84,150 declarations, including unreachable methods. Of 24 edited keys 13 have a positive raw_exact route, across eight reports. The other 11 stay in the witness table. For each reached method one shortest route is retained, with sorted seed IDs breaking ties. In the hops table, step zero is a start. Each later row gives the incoming edge from that row's node to the preceding node. A minus one records absence of a path under the named traversal. Raw walks stop at 24 steps. Deep receiver is uncapped.

* **EAGLE-491.** Raw_exact is 2. Raw_methods and deep_receiver are both −1. In method 1192 the only exact node at line 114 is field read 17857. Walking backward along load gives instance declaration 17711 at line 36, then along store gives write 17752 in constructor 1189 at line 60. Both accesses resolve to customDedupFields with the same declaration ID. The enhanced loop implicitly dereferences its iterable. In the dump there is no explicit call or throw at line 114. The method is a recognized frame and has 24 call or throw nodes elsewhere. None of the three chain nodes is reached by the alternative walks, even without the depth cap on deep_receiver. A frame method match alone cannot supply this observation.
* **Competition.** Four production methods lie at distance two. The other three are 1156, 1170 and 1272. All three are also at distance three in both alternative walks. Promoting all four places the constructor fourth and init second on each base. The isolated tier promotes only 1189, putting it first and init sixth. The constructor rule independently identifies the same method through the initialized field and the unguarded parameter assignment. The initial result had already credited this report through init.
* **CARBONDATA-94.** Method 4635 is seven steps away in raw_exact and four in the other two walks. The saved shortest route starts at logger call 84880 on line 132, even though the report also identifies line 139. Logger roots participate in all three views. The guard 84872 and negation 84873 on 131 precede call 84874, result 84812, forwarding call 84816 on 93, result 84817 and literal 86396 on 311. This points to a fallback return. It does not identify which return actually ran or directly locate the split at 292. The two-step priority demotes 4635 from 18 to 20 or from 13 to 15. The isolated rule leaves it unchanged. The parallel edit 4630 stays third without promotion and moves to fifth under line_two.

### How to read the tables

A report takes the best worst-tie rank of its mapped edits. Rank zero means an empty target set. A blank rank means a failed or unavailable arm. Moved variants apply only to the ninth wave. A failed applicable arm stays in the denominator. Edit-level active counts refer to keys belonging to reports with an active tier. Individual IDs are local to the report's candidate order. Development roles and targets enter only the evaluation. The report-level stored summaries include every wave, overlap group, base and diagnostic, with the signed transitions separately recorded. Several rows in the transition ledger can concern a single incident.

## Provenance and replay

[Initial plan](https://github.com/moleus/cpg_rca/commit/cd90752298fed18454fbf5ae50c0b0da573d9d74) · [Source checks](https://github.com/moleus/cpg_rca/commit/9d9bf114acc6efa717123d39b35afe913b141cdb) · [Frozen tests](https://github.com/moleus/cpg_rca/commit/7e02e58588284c827be1399c533986c1605a0d8d) · [Original score seal](https://github.com/moleus/cpg_rca/commit/f76ab82c56b5709a555f20484439bbfd01ef3661) · [Supplement seal](https://github.com/moleus/cpg_rca/commit/d7139e1dbe2312ace79c3199564c06e5b2229983) · [Assessment](https://github.com/moleus/cpg_rca/commit/df1118d256f8ae7827bf26a335809aa22f3ea414) · [Random control](https://github.com/moleus/cpg_rca/commit/4a52e7faae68cafa060c60862af84e29d3609215)

### Offline

Run Bash in research/graph-atlas with the history of the two seals. The first Python check uses only the standard library. The numerical summaries use the [intake 16 environment](SIXTEENTH.md#how-to-reproduce). The optional Perl cross-check below reads all archived method tables. Other primary records outside the exact 228 selection are ignored by identifier in the evaluator.

```bash
set -euo pipefail
export PYTHONPATH="$PWD:$PWD/whole${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export ATLAS_INTAKE=seventeenth GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
export WAVES="ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth"
L=whole/results/line-transfer
S=d7139e1dbe2312ace79c3199564c06e5b2229983
sha256sum --quiet -c "$L"/{inputs,rules,additional,outputs}.sha256 results/seventeenth-lock.sha256
python3 -B whole/line_verify.py
python3 -Bm unittest whole.test_line_placebo
python3 -Bm atlas.line_assess "$S" --tables
P=$(mktemp -d)
for w in $WAVES; do perl atlas/line_only.pl "$w" > "$P/$w.csv"; done
cmp "$P/seventeenth.csv" results/seventeenth-lines.csv
python3 -B whole/line_verify.py "$P"
```

### Private source replay

Use the original historical working directory OLDW for intakes 9–16 and W for 17. These contain the pinned objects, observation inputs and graph roots used by [diagnostic replay](DIAGNOSTIC-RULES.md) and [the seventeenth evaluation](SEVENTEENTH.md#from-source). Use their checked BODY_CACHE with the precomputed numerical features, WHOLE_CLASSES, DIAGNOSTIC_CLASSES and JDK 21.0.13. DIAGNOSTIC_PARSER is the directory containing the single [historical scanner repair](../atlas/fourteenth_parser.py). No source download, annotation processing, dependency build or application execution is part of this replay. The archives and original reports are not included here.

Continue with the preceding environment, setting the listed private paths first. Choose a fresh private scratch directory on a volume with sufficient space. In this run the working files and structural dumps went to shared memory. Keep the published tables in place for exact comparisons.

```bash
export OLDW W BODY_CACHE WHOLE_CLASSES DIAGNOSTIC_CLASSES DIAGNOSTIC_PARSER
work=$(mktemp -d)
export OUTPUT="$work/inputs" LINE_CLASSES="$work/classes" SHARED_CLASSES="$work/shared"
mkdir -p "$OUTPUT" "$LINE_CLASSES"
javac -proc:none -cp "$WHOLE_CLASSES:$DIAGNOSTIC_CLASSES" -d "$LINE_CLASSES" whole/LineDiagnostics.java
python3 -Bm whole.shared_numeric
python3 -Bm unittest whole.test_line_rules whole.test_shared_numeric
run_line_stage() {
    local intake=$1 module=$2 tree=$OLDW
    shift 2
    if [ "$intake" = seventeenth ]; then tree=$W; fi
    ATLAS_INTAKE=$intake python3 -Bm "atlas.$module" "$tree" "$@"
}
for w in $WAVES; do run_line_stage "$w" line_inputs; done
{
  head -1 "$OUTPUT/ninth/sources.csv"
  for w in $WAVES; do tail -n +2 "$OUTPUT/$w/sources.csv"; done
} | cmp - "$L/sources.csv"
run_line_stage seventeenth line_dump
for w in $WAVES; do run_line_stage "$w" line_predict; done
run_line_stage seventeenth line_predict publish
run_line_stage fourteenth line_retry
for w in $WAVES; do run_line_stage "$w" line_shared; done
python3 -B - <<'PY'
import os,json
from pathlib import Path
from atlas.line_tables import save
for name in ("retry","shared"):
    parts=sorted(Path(os.environ["OUTPUT"]).glob("*/"+name+".json"))
    save(name,[r for p in parts for r in json.loads(p.read_bytes())])
PY
python3 -Bm atlas.line_quality "$S"
run_line_stage seventeenth line_witness "$S"
python3 -Bm atlas.line_assess "$S"
run_line_stage seventeenth line_positions "$S"
python3 -Bm atlas.line_random "$S"
python3 -B whole/seventeenth_verify.py "$BODY_CACHE"
python3 -B whole/line_verify.py "$P"
```

### Integrity and resources

The [input manifest](results/line-transfer/sources.csv) verifies 312,453 Java path occurrences across all 238 revisions. Repeated paths in different snapshots count separately. The inventories have 3,243,863 declarations. The rank pools contain another 59 historical entries. All snapshots and channels matched their pins. Source failures, missing key mappings and mismatched candidate orders were zero. There were three stock compiler failures as detailed above. Compiler checks are conditional on the screen. The ranking stages use the full saved declarations and retained historical entries regardless of screening.

Three obsolete, reproducible local SQLite parse caches were compressed from 60,239,872 to 46,859,135 bytes. Each database passed SQLite checks, byte-for-byte decompression and SHA-256 comparison, then a second pass over the packed data. Original input records, source objects and checkpoints were retained. On this worker the local ledger and restore command are documented in /workspace/full-lab/line-transfer/CACHES.txt. Approximately 88 MiB remained on persistent storage after the calculations and 5.6 GiB in shared memory. Temporary dumps are reproducible and private. The public projections contain hashes, ranks, aggregate counts and structural identifiers.
