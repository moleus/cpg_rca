# Three exploratory diagnostics after intake sixteen

## Plan before running the rules

The three previously explained reports are development cases. The 240 earlier difficult reports in the failure ledger are a separate transfer check on already studied data. Earlier collections have known overlaps, including the twelfth and fourteenth. Neither group is an independent test. Do not select or refit a policy on either group. Freeze the implementation after development controls and before running the earlier group.

Use only the four [permitted channels](../atlas/sixteenth_predict.py) extracted from the description and pre-fix Java sources. Never pass the ticket identity, summary, prose, patch, edit location or target to a rule. Run only on a complete manifest, including tests and examples. Reuse the published all-method pool and production flags. Inspect every method when a screen fires. Otherwise carry the scores through unchanged. Count technical failures separately and retain every report. No application builds or execution.

* **Omitted assignment.** Require a null pointer exception and a frame with a source position. Match an actual dereference of an instance field at a frame. Require no field initializer or observed assignment, and a constructor with a matching parameter by name and type. Exclude constructor delegation and local shadowing. Mark a possible missing operation, never synthesize an observed write.
* **Indexed interface call.** Require a type incompatibility message with a qualified runtime class. Match a specific normalized leading string fragment of a dynamic direct throw, at least four words and 20 normalized characters. Require one throw site in the entire snapshot. Resolve its implementation of an interface operation and callers via javac, including the signature and integer argument. Keep a separate all-callers variant. In the preferred variant put constant integer indices without an apparent capability guard first. Guard detection is a proxy. Static compatibility alone does not establish a runtime target.
* **Clause producer.** Require a database error naming a standard SQL clause. Follow the matching builder append chain to the expression supplying that clause. Resolve a direct producer or a local variable with a single unambiguous reaching definition. Reject ambiguous reassignments and unrelated or nested calls. Give priority to the producer over the assembly site.

Each method gets the maximum active tier across rules. Compare tier first, then the unchanged base score, including all ties. Tiers are 2 for a suspect constructor, a preferred indexed call or a resolved clause producer, 1 for other admitted calls or clause assembly sites, 0 otherwise. In the unweighted caller control all admitted calls have tier 1. No pruning. Compare the baseline, three individual rules, three pairwise unions, the full union and the flat caller controls. Record worst-tie positions, Top 10 changes, trigger counts, ambiguous sites, coverage and pool sizes. For the three cases reproduce the sealed registered score. For the earlier group reproduce the published recovered rank based on initialization, with the original no-path rule. Verify rank and candidate order before reporting differences. The 80% target cannot be established on these data.
## Additional controls fixed before the earlier group

Production flags follow the original wave. All source files, including examples and tests, remain in compiler analysis and ranking. Mark production candidates for the main comparisons, also check the effect of allowing every compatible indexed call including test code. Record both call sites and distinct caller methods. Do not select among these variants on historical outcomes. The method inventory hash must agree with the historical projection before admitting compiler marks.

## Results

[Plan before the experiment](https://github.com/moleus/cpg_rca/commit/adbe0ba78777e3e15ae690acc4a4662c1f0f30f7) · [Frozen rules and controls](https://github.com/moleus/cpg_rca/commit/031996cc616d4dc1515a4a6151b28badeb800d4e) · [Stress test of missing inputs](DIAGNOSTIC-INPUTS.md)

**All three motivating examples moved to first place. On the 240 previously studied reports, no method received a new mark.** This is evidence of three ways to explain individual examples. We have no observed benefit on the older reports and no independent estimate of generalization. Neither set can establish an 80% success rate. Existing predictions, comparisons and policy were left unchanged.

### Development only

[Method counts and manifests](results/diagnostic-rules/development/cases.csv) · [Numerical witnesses](results/diagnostic-rules/development/marks.csv) · [36 individual ranks](results/diagnostic-rules/development/ranks.csv) · [All ablations](results/diagnostic-rules/development/summary.csv)

| Already examined report | Pool | Initialized | Registered | Field only | Dispatch only | Clause only | Flat union | Union |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| FREEMARKER-42 | 7,634 | 7,634 | 3,446 | 3,446 | 1 | 3,446 | 21 | 1 |
| MARMOTTA-298 | 9,567 | 3 | 8 | 1 | 8 | 8 | 1 | 1 |
| MARMOTTA-657 | 11,843 | 22 | 26 | 26 | 26 | 1 | 1 | 1 |

All 3,479 Java paths and 29,044 method declarations were processed. The union adds two Top 10 hits and moves an existing hit to first. Removing the field rule leaves three Top 10 hits but only two first places. Removing either of the other rules leaves two Top 10 hits. None of the three base target ranks was tied.

* **FREEMARKER-42.** The one accepted message and zero frames led to a unique matching throw on line 81 among 200 eligible dynamic prefixes. The implementation overrides a single interface declaration. Of 572 explicitly qualified calls with the name and arity, 500 failed the symbol or argument test. The 72 remaining sites resolved through the interface. Of these, 27 were in 25 production methods. Only one production site had a constant index without the detected guard, in method 669 on line 148. Treating every compatible caller equally left the edit 21st. Including the other 45 sites yields 30 distinct methods, five in the preferred group, and the same two target ranks. There were 46 concrete overriding declarations across the tree. None of the 72 sites statically resolved directly to the throwing implementation. A compatible interface call does not determine the object used at runtime. The preference is a hand-designed heuristic inspired by this case.
* **MARMOTTA-298.** Three member selections matched a frame and one read an eligible field. The line-80 read in method 9311, declaration on line 61 and constructor parameter on line 65 identify constructor 9309. The type match resolved in javac. There is no observed assignment edge. The earlier value witness reached the same constructor via another field, as documented in the [source review](../sixteenth-review.md). The new mark is a conjecture about a missing action.
* **MARMOTTA-657.** One named clause led to a single builder chain. The argument on line 946 in method 6097 traces through one earlier local definition on line 924 to method 6091, declared on line 776. The producer receives tier 2 and assembly tier 1. This association does not identify a particular query executed at runtime.

The compiler in [DiagnosticRules.java](DiagnosticRules.java) reuses the inventory, file adapter and diagnostics from [Whole.java](Whole.java). The older [throw matcher](ThrowSites.java) concentrated on direct literal arguments. Here the leading literal of concatenation is normalized and the search continues through an interface. The old [call audit](InvokeAudit.java) counts invocation resolutions. Here the owner, overriding relationship, parameter type and receiver constrain which sites vote. The [empty accumulator rule](EmptyAccumulator.java) handles a different construction pattern. This clause check follows the value supplied to a builder and resolves the outer producer. It does not unwrap arbitrary helper calls.

### Historical transfer

[All cases](results/diagnostic-rules/transfer/cases.csv) · [Per-wave accounting](results/diagnostic-rules/transfer/waves.csv) · [All 2,880 ranks](results/diagnostic-rules/transfer/ranks.csv) · [12 comparisons](results/diagnostic-rules/transfer/summary.csv) · [Empty marks ledger with schema](results/diagnostic-rules/transfer/marks.csv)

The earlier [failure ledger](../results/failed-cases.csv) contains **240 difficult reports from 47 repositories**, including previous hits. Its group name does not mean 240 misses. None was removed. These projects have been studied and there is [known archival overlap](../archive-overlap.md). We compared to the published recovered rank based on initialization, with the original no-path setting. This differs from the registered fusion-based score used on the three motivating examples.

| Stage | Reports | What happened |
|---|---:|---|
| No qualifying observation | 205 | All original scores retained |
| Positioned frames and null pointer exception | 25 | 22 had a matched member selection, 15 a suitable field read |
| Type conflict and qualified class | 10 | None of 2,139 eligible dynamic throw prefixes matched |
| Database error naming a clause | 0 | This group did not exercise the SQL rule |
| Any new mark | 0 | No changes to scores, ties or ranks |

There were 156 matching member selections. Of 31 candidate field reads, 29 had initializers or observed writes. Neither remaining read led to a qualifying constructor. We cannot infer that the other projects lack these defects. An incomplete excerpt, unmatched version, unresolved symbol or absent source can all prevent detection.

The 35 triggered trees contained 44,943 Java paths and 469,012 visited declarations. Their pools contained another eight historical unbound entries, also retained. Syntax diagnostics occurred in six trees, totalling 50,406, and attribution produced 983,042 diagnostics across 35 trees. The classpath deliberately excludes project dependencies. A complete inventory does not imply resolution of every expression. The stock JDK 21.0.13 scanner initially asserted in four Drill trees. The previously documented [parser recovery](FOURTEENTH.md) was applied only to these four, with no change to the Java inputs. All four then passed the original method-order check. No compiler failure remained.

For **each** of the 12 variants, all 3,271,493 entries remained. First place was 24/240, Top 3 was 38/240, Top 10 was 72/240. Forty reports had a tie at the best edited method. No rank improved or deteriorated. With zero activations there is no informative estimate of accuracy conditional on activation. A gain of zero here does not establish equivalence of the techniques.

## Counterexamples to causal interpretation

[Compiler controls](../atlas/test_diagnostic_rules.py) exercise assignments, shadowing, delegation, overloads, guards, duplicate throws, fake builders, reassignments and nested calls. Three further [synthetic limitations](../atlas/test_diagnostic_checks.py) reproduced misleading marks with the frozen implementation. They were added after seeing the results, without changing any rule.

1. An unrelated null receiver can fail earlier on the very same line as a field protected by a null check. The constructor still gets a mark. A location can cover multiple expressions.
2. A local variable of interface type can be initialized with a different concrete implementation on the preceding statement. The interface call still gets a mark. Declaring the variable with the competing concrete type suppresses it. Static dispatch compatibility leaves object provenance unresolved.
3. Two independent query builders can name the same clause. Both producers get marks even if only one query ran. The clause does not identify a request.

The guard check only inspects enclosing conditions on the receiver. It does not prove which branch ran. The field type check falls back to written type syntax on error types. Observed assignments and initializers are conservative exclusion criteria. Unknown writes through reflection and generated code need runtime evidence. A local clause definition must be unique within the method and earlier in an enclosing block. This can reject valid branch-sensitive assignments.

## Auditing the tables

* The [extractor](../atlas/diagnostic_collect.py) routes reports to manifests. Only the four observations pass the [schema check](../atlas/sixteenth_predict.py) and [screen](../atlas/diagnostic_rules.py). The compiler receives frame keys, clause names, qualifying strings, files and production flags. IDs are local to the archived method order. The [scorer](../atlas/diagnostic_replay.py) consults old edit labels for evaluation only. The previous base can already contain other frozen ranking features.
* For pool size N, tier t and worst tied base rank r, the modified score is N × t − r. When no mark applies, the original vector is copied exactly. Ties are evaluated at the end of the best edited block. The independent [numeric check](../atlas/diagnostic_verify.py) compares tuples directly, reconstructs fusion from cached numerical features, and reconstructs the historical scores from archived numerical signal columns. It verifies all 2,916 score digests and rank blocks. A second source-based replay reproduced all 24 wave tables byte for byte.
* All nine sealed development receipts were matched. The initialized order and score hashes matched historical receipts on 87 reports from intakes fourteen and fifteen. For the other 153 we checked archived method tables, pool, order and published positions. There is no claim of separate prospective receipts for those 153. Historical recovered ranks and initialized ranks agreed on all 240 reports with their respective published references.
* In the witness ledger, field rows give constructor, frame method, access line, field line, parameter line and resolved-type flag. Dispatch rows give caller, throwing method, call line, throw line, resolved declaration and mask (1 constant, 2 guard detected, 4 direct implementation). Clause rows give the marked and paired method, corresponding lines, producer declaration line and local-definition flag. Nonproduction dispatch sites are retained for controls. A report can contain multiple sites per method.
* The 27 production invocation nodes occupy 26 distinct method/line pairs. Two calls on the same line produce identical ledger rows. Votes are collapsed by method at the maximum tier. No extra weight comes from multiplicity.
* The four retries used the historical scanner class with SHA-256 `e545981a424914df4ff3a3f9f0e40a06e6c95198bfcc276218059bab25765698` on DRILL-3045, DRILL-5117, DRILL-7440 and DRILL-7919. The original stock parser attempts failed before a declaration inventory was available. All final `complete` rows mean a checked inventory, even where individual expressions failed attribution.

## Reproduction from the atlas directory

The following two checks use only published CSVs and Python 3.11 or newer. The first reconciles both groups, all 12 arms, membership, ties, promotions, baseline agreement and hash equality on unchanged cases. The second checks the paired input stress results.

```sh
python3 -Bm atlas.diagnostic_tables
python3 -Bm atlas.diagnostic_quality
```

For numerical reconstruction use the [sixteenth environment](SIXTEENTH.md#how-to-reproduce) with the archived numerical body cache. The commands check [75 input digests](results/diagnostic-rules/inputs.sha256), verify the original registration, then reconstruct both baselines and compare every candidate vector and edited tie block.

```sh
export PYTHONPATH="$PWD:$PWD/whole:${PYTHONPATH:-}"
sha256sum --quiet -c whole/results/diagnostic-rules/inputs.sha256
python3 -B whole/sixteenth_verify.py "$BODY_CACHE"
python3 -Bm atlas.diagnostic_verify "$BODY_CACHE"
```

Source replay needs all original mirrors and report readers for intakes nine through sixteen under W, plus the same sixteenth WHOLE_CLASSES and BODY_CACHE, and the [fourteenth parser repair](../atlas/fourteenth_parser.py) directory in DIAGNOSTIC_PARSER. Use a fresh scratch directory J. No annotation processing, application execution, dependency builds or network fetching during replay. At most one tree is compiled at a time. Use the same JDK 21.0.13 release for byte comparisons. The baseline numerical verifier can run without the Java or report caches.

```sh
set -eu
export PYTHONHASHSEED=0 GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
export ATLAS_INTAKE=sixteenth DIAGNOSTIC_CLASSES="$J/classes" OUTPUT="$J/work"
export W WHOLE_CLASSES BODY_CACHE DIAGNOSTIC_PARSER
mkdir -p "$DIAGNOSTIC_CLASSES" "$J/tables" "$J/rebuilt"
javac -proc:none -cp "$WHOLE_CLASSES" -d "$DIAGNOSTIC_CLASSES" whole/DiagnosticRules.java
python3 -Bm unittest atlas.test_diagnostic_rules atlas.test_diagnostic_checks
for wave in sixteenth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth
do
  export ATLAS_INTAKE="$wave"
  python3 -Bm atlas.diagnostic_collect "$W"
  if test "$wave" = fourteenth
  then
    # The collector leaves every successful or untriggered case untouched.
    JAVA_TOOL_OPTIONS="--patch-module=jdk.compiler=$DIAGNOSTIC_PARSER" \
      python3 -Bm atlas.diagnostic_collect "$W"
  fi
  python3 -Bm atlas.diagnostic_replay "$W" "$J/tables"
done
A=whole/results/diagnostic-rules
python3 -Bm atlas.diagnostic_tables "$J/tables" "$J/rebuilt"
diff -r "$A/development" "$J/rebuilt/development"
diff -r "$A/transfer" "$J/rebuilt/transfer"
```

The [input stress replay](DIAGNOSTIC-INPUTS.md) uses the same working directory. Retain the intermediate JSON there for that check. Public artefacts contain numerical witnesses and counters only, with project and issue keys for joining to the published study.
