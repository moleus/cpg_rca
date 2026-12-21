# Which data transfers survive the path checks?

[Verifier](atlas/recent_stages.pl) · [Intake 13](results/thirteenth-stages.csv) · [Intake 14](results/fourteenth-stages.csv) · [Original 271](transfer-edges.md)

## Coverage and route evidence

The verifier reconciles the tree manifest, two observation views, graph identities, syntax and binding partitions, candidate counts and edited methods. It reads both exported 24-edge searches for every edit, including failures. Each positive route must have one more point than edges. Check the sequence, node IDs, variable kinds, transfer counts, write–declaration–read shape and per-report totals. A route is one selected static witness from an edit to an observation. Neither its presence nor its absence decides what executed.

| Count across all parents | Intake 13 | Intake 14 |
| --- | ---: | ---: |
| Reports | 91 | 466 |
| Local declarations mapped / parsed | 608,034 / 638,368 | 7,773,458 / 7,781,521 |
| Parameters mapped / parsed | 552,151 / 588,879 | 6,252,979 / 6,264,502 |
| Fields mapped / parsed | 217,714 / 251,786 | 2,797,559 / 2,810,924 |
| Mapped instance fields | 139,014 | 1,697,338 |
| Mapped static fields | 78,700 | 1,100,221 |
| Edited methods reachable with receivers before expanding observations | 79 | 562 |
| Reachable after expansion | 82 | 592 |
| Newly reached / shorter / lost / longer | 3 / 2 / 0 / 0 | 30 / 71 / 0 / 0 |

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

## Two concrete checks against the parent source

* In DRILL-2590 the graph goes from the [map assignment at 47 through the static declaration at 37](https://github.com/apache/drill/blob/7b11e3e8fd5f0263e2165df413b36d48fdbcc0e1/exec/java-exec/src/main/java/org/apache/drill/exec/resolver/TypeCastRules.java#L37-L47) to the [lookup at 786](https://github.com/apache/drill/blob/7b11e3e8fd5f0263e2165df413b36d48fdbcc0e1/exec/java-exec/src/main/java/org/apache/drill/exec/resolver/TypeCastRules.java#L784-L787). This identifies the carrier. It does not identify which conversion rule or which map entry mattered. The initialized rank was 19,458 of 19,458 with ties resolved pessimistically.
* In PDFBOX-6008 [getSoftMask passes SMASK](https://github.com/apache/pdfbox/blob/2007db2b738728aa1c08ec911863289deba4cc90/pdfbox/src/main/java/org/apache/pdfbox/pdmodel/graphics/state/PDExtendedGraphicsState.java#L587-L591) into getDictionaryObject. The ten-edge route goes through parameter key and local retval. It returns into [getMatrix at a different call passing MATRIX](https://github.com/apache/pdfbox/blob/2007db2b738728aa1c08ec911863289deba4cc90/pdfbox/src/main/java/org/apache/pdfbox/pdmodel/graphics/form/PDFormXObject.java#L235-L239). A single invocation cannot do that. Reject that explanation while keeping the method eligible for another route.

See the [exported points](whole/results/fourteenth/variable-census/paths.csv) and [full-list ranks](whole/results/alternatives/cases.csv). In the summary tables `any_` counts reports. `primary` is the locked difficult subset. Unique, outside and initialized misses are overlapping subsets of primary.

```sh
for wave in thirteenth fourteenth; do
  perl atlas/recent_stages.pl "$wave" > "$W/$wave-stages.csv" &&
  cmp "results/$wave-stages.csv" "$W/$wave-stages.csv" || exit 1
done
```
