# Which data transfers survive the path checks?

[Verifier](atlas/recent_stages.pl) · [Intake 13](results/thirteenth-stages.csv) · [Intake 14](results/fourteenth-stages.csv) · [Intake 15](results/fifteenth-stages.csv) · [Original 271](transfer-edges.md)

## Coverage and route evidence

The verifier reconciles the tree manifest, two observation views, graph identities, syntax and binding partitions, candidate counts and edited methods. It reads both exported 24-edge searches for every edit, including failures. Each positive route must have one more point than edges. Check the sequence, node IDs, variable kinds, transfer counts, write–declaration–read shape and per-report totals. A route is one selected static witness from an edit to an observation. Neither its presence nor its absence decides what executed.

| Count across all parents | Intake 13 | Intake 14 | Intake 15 |
| --- | ---: | ---: | ---: |
| Reports | 91 | 466 | 91 |
| Local declarations mapped / parsed | 608,034 / 638,368 | 7,773,458 / 7,781,521 | 1,854,238 / 1,861,616 |
| Parameters mapped / parsed | 552,151 / 588,879 | 6,252,979 / 6,264,502 | 1,552,257 / 1,561,035 |
| Fields mapped / parsed | 217,714 / 251,786 | 2,797,559 / 2,810,924 | 818,194 / 821,006 |
| Mapped instance fields | 139,014 | 1,697,338 | 574,935 |
| Mapped static fields | 78,700 | 1,100,221 | 243,259 |
| Edited methods reachable with receivers before expanding observations | 79 | 562 | 174 |
| Reachable after expansion | 82 | 592 | 176 |
| Newly reached / shorter / lost / longer | 3 / 2 / 0 / 0 | 30 / 71 / 0 / 0 | 2 / 4 / 0 / 0 |

Counts use one occurrence per parent. The two searches keep every file and method. They differ in which observation points seed the traversal. Unchanged distances can hide different paths. An unbound field has no reliable static versus instance classification here.

## Close inspection of the 79 difficult reports in intake 14

Of 325 edits, 69 have a receiver witness through 24 edges. The following counts overlap. A row counts a witness once regardless of how often the relation appears. The last column counts reports where initialized missed every edit in the first ten.

| Evidence in the selected path | Edits | Reports | Missed reports |
| --- | ---: | ---: | ---: |
| Local declaration followed by use | 18 | 12 | 10 |
| Formal parameter followed by use | 56 | 30 | 21 |
| Reassignment followed by use | 11 | 8 | 5 |
| Store to a field followed by load | 47 | 30 | 20 |
| Static declaration | 2 | 2 | 2 |
| Use or field transfer without a static declaration node | 63 | 34 | 23 |
| Same criterion after setting aside possible call mismatches | 38 | 27 | 17 |

A local can feed an argument or a returned value. A field can pass information between calls. The absence of a static declaration node still permits reads of a static value. The exported compact points omit some declaration and invocation IDs. For the last row, flag an argument followed by a return before a field crossing. This flag agreed with the [independent invocation ID comparison](whole/FOURTEENTH.md) on the fourteenth search trees. An unflagged route can still join different instances, follow infeasible branches or carry no causal value. Keep all candidates, including the ones with a flagged witness.

## Evidence before ranking

The last four columns partition the entire intake by observed log method and stack method. A recognized method need not contain a matching call. The measures logMethods, frameMethods, anchors, frameCalls and logs count reports with a positive graph counter. In intake 14 there are 122 reports with both method sources, 91 with a logger alone, 108 with stack alone and 145 with neither. None of the 145 has a receiver path to an edit, even without the depth bound. Initialized still hits 59 of these reports. A reachability gate would lose all 59. This includes easy reports outside primary.

All 79 primary reports in that intake have a logger method. Only 78 have a recognized log call. [DRILL-7153](https://issues.apache.org/jira/browse/DRILL-7153) contains compiler output pointing at [FilterEvaluatorUtils.java line 59](https://github.com/apache/drill/blob/ec70dec1bba9865c2d2948aba8f7fcc2d4c645f2/exec/java-exec/src/main/java/org/apache/drill/exec/store/parquet/FilterEvaluatorUtils.java#L57-L68), inside the edited evalFilter method. It has no Java stack frame. The method is at initialized rank two. Treat this as a direct coordinate when assessing how often the algorithm really had to infer a distant source.

## Two concrete checks against the parent source

* In DRILL-2590 the graph goes from the [map assignment at 47 through the static declaration at 37](https://github.com/apache/drill/blob/7b11e3e8fd5f0263e2165df413b36d48fdbcc0e1/exec/java-exec/src/main/java/org/apache/drill/exec/resolver/TypeCastRules.java#L37-L47) to the [lookup at 786](https://github.com/apache/drill/blob/7b11e3e8fd5f0263e2165df413b36d48fdbcc0e1/exec/java-exec/src/main/java/org/apache/drill/exec/resolver/TypeCastRules.java#L784-L787). This identifies the carrier. It does not identify which conversion rule or which map entry mattered. The initialized rank was 19,458 of 19,458 with ties resolved pessimistically.
* In PDFBOX-6008 [getSoftMask passes SMASK](https://github.com/apache/pdfbox/blob/2007db2b738728aa1c08ec911863289deba4cc90/pdfbox/src/main/java/org/apache/pdfbox/pdmodel/graphics/state/PDExtendedGraphicsState.java#L587-L591) into getDictionaryObject. The ten-edge route goes through parameter key and local retval. It returns into [getMatrix at a different call passing MATRIX](https://github.com/apache/pdfbox/blob/2007db2b738728aa1c08ec911863289deba4cc90/pdfbox/src/main/java/org/apache/pdfbox/pdmodel/graphics/form/PDFormXObject.java#L235-L239). A single invocation cannot do that. Reject that explanation while keeping the method eligible for another route.

See the [exported points](whole/results/fourteenth/variable-census/paths.csv) and [full-list ranks](whole/results/alternatives/cases.csv). In the summary tables `any_` counts reports. `primary` is the locked difficult subset. Unique, outside and initialized misses are overlapping subsets of primary.

```sh
for wave in thirteenth fourteenth fifteenth; do
  perl atlas/recent_stages.pl "$wave" > "$W/$wave-stages.csv" &&
  cmp "results/$wave-stages.csv" "$W/$wave-stages.csv" || exit 1
done
```

## Check for coordinates outside stack frames

The [screen](atlas/direct_location.py) checks seven intakes after registration. Use only recognized log and exception-header lines. Match a Java basename followed by a positive line number in a compiler range or a plain colon location. Ignore ordinary stack syntax. Require exactly one enclosing method for that basename and line across the full declared inventory. Ambiguous or absent coordinates add no evidence. Rank all matches before the remaining candidates, retaining initialized order and worst ties inside each group. This measures a distinct source of direct information. Edited labels are used only for evaluation. An older version of the code could have a different method at the same coordinate.

```sh
export PYTHONPATH="$PWD/whole:$PYTHONPATH"
python3 -Bm unittest atlas.test_direct_location &&
for wave in ninth tenth eleventh twelfth thirteenth fourteenth fifteenth; do
  ATLAS_INTAKE="$wave" python3 -Bm atlas.direct_location "$W" || exit 1
done
```

[Independent totals](results/direct-location.csv) · [Per-report diagnoses](whole/results/direct-location) · [Verifier](atlas/location_audit.pl)

Of 1,534 reports, 35 contain a recognized location outside the stack. Of 206 distinct positions within reports, 106 have a unique method, four are ambiguous and 96 have no match. Twelve reports directly point to an edited method. Moving unique matches first adds STANBOL-214, PHOENIX-4512 and PHOENIX-7331, with no losses. All three are outside primary. These are exploratory tests after registration.

| Group | Reports | Initialized hits | With promotion |
| --- | ---: | ---: | ---: |
| Entire intake | 1,534 | 355 | 358 |
| Difficult reports across all seven intakes | 240 | 69 | 69 |
| Difficult, excluding direct edit clues | 239 | 68 | 68 |
| Difficult, excluding every detected location | 236 | 67 | 67 |

DRILL-7153 moves from 2 to 1. HAMA-950 has two unambiguous methods that miss both the target and the Top 10 objective. In DRILL-5164 and MRELEASE-1022 the positions have no match. In the latest eight, there are no such clues. This diagnostic keeps the original keys, including the REEF-200 discrepancy. To verify the totals run `perl atlas/location_audit.pl > "$W/direct-audit.csv" && cmp results/direct-location.csv "$W/direct-audit.csv"`.

## The newest independent test

[Measure by measure](results/fifteenth-stages.csv) · [Root expansion in the last two intakes](whole/ROOT-RETENTION.md) · [Eight patch reviews](fifteenth-review.md) · [Frozen test](whole/FIFTEENTH.md)

All 153,787 regular Java paths in the 91 parent manifests entered the parser. Among 1,343,343 declarations, 1,337,097 bound to compiler symbols. Of 9,958,095 explicit invocation sites, 4,687,764 bound to in-graph methods, 2,079,946 to other targets and 3,190,385 remained uncertain. None went unvisited. Of the 403 edit keys, 402 have an exact declaration and an expression. The union with two old keys retains 403. REEF-200 is the single edited key absent from the exact graph join.

| Stage on the eight strict reports | Edits retained out of 20 | Reports retaining at least one edit |
| --- | ---: | ---: |
| Historical retrieval | 16 | 7 |
| Full declarations | 20 | 8 |
| Method with expression | 20 | 8 |
| Full ranking pool | 20 | 8 |
| Value path, all roots | 10 | 5 |
| Including receivers | 11 | 5 |
| Including receivers without the distance bound | 11 | 5 |
| Separate hard filter | 10 | 5 |

The full ranking uses all 158,570 methods from 15,510 regular Java paths. Compiler binding succeeds for 157,807 methods. The visitor covers 1,176,368 sites including 367,294 uncertain ones. All eight have logger methods, six have stack methods. Restoring additional observation methods shortens one selected receiver path and gains no edit in this group. Hard filtering yields no Top 10 hits. The locked full ranking and the initialization each have one hit in different reports.

Of the eleven selected receiver paths, nine traverse a variable use or field transfer without a static declaration node. Four remain after setting aside five possible mismatches in HOP-4059. Only one selected witness passes local declarations. It is the path through the working directory in OODT-7. The graph contains both local and static variables. A list of declaration counts alone cannot determine which value reached a particular log.

## Can a bonus on reachable methods meet the target?

[Recompute from the seven case tables](atlas/path_ceiling.pl) with `perl atlas/path_ceiling.pl | cmp - results/path-ceiling.csv`. The [counts](results/path-ceiling.csv) cross-check the inventory and reach totals against the independent alias audit. The pooled results mix earlier experiments and a later evaluation. They describe coverage of these reports and carry no claim of independence.

Across 240 difficult reports, the first retrieval contained 675 of 1,049 edited methods. Scanning 312,536 Java source paths found declarations for all 1,049 and expression nodes for 1,041. The full pool contains 3,271,434 declarations and 59 retained prior keys. Restricting to prior candidates with a receiver-inclusive path of at most 24 edges left just 58,957 entries, 163 edited methods in 91 reports and 41 Top 10 hits. Keep the full pool.

Suppose scores only increase for methods with a path, with the original tie rule. An existing miss with no reachable edit must remain a miss. For each report the verifier counts the union of existing hits and reports with a reachable edit. This grants an oracle every possible promotion. It even accepts paths through mismatched calls and other log sites in the same method.

| Reports and starting score | Initial hits | Ceiling with values at 24 edges | With receivers at 24 | With receivers at any depth | Misses without a path | Hits required |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 240 difficult, initialized | 69 | 123 | 136 | 165 | 75 | 192 |
| 211 outside edited files, initialized | 57 | 98 | 111 | 140 | 71 | 169 |
| 79 in intake 14, initialized | 22 | 41 | 48 | 62 | 17 | 64 |
| 79 in intake 14, fusion replay | 25 | 42 | 49 | 63 | 16 | 64 |
| 8 in intake 15, initialized | 1 | 6 | 6 | 6 | 2 | 7 |
| 8 in intake 15, locked fusion | 1 | 5 | 5 | 5 | 3 | 7 |

The estimated minimum shortfall for the first row is 27 reports. In intake 15 the three misses without paths under fusion are CELEBORN-2248, OODT-427 and PLC4X-163. Initialization already found CELEBORN-2248. Even perfect matching to a log site can only reduce the present reach if the edges stay fixed. New edges, evidence independent of reach, or a score that can change the order among unreachable methods can escape this bound.
