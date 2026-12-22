# Which variables are on a path to the observed failure?

A field can carry state across two calls. A local can travel through an argument, a returned value or a reference to a shared object. The receiver graph traces possible transfers. It contains neither the actual values nor the identities of the objects in the incident. It can connect a write on one instance to a read on another.

## What survives in the difficult reports

[Channel counts](results/depth43-channels.csv) · [Per-report diagnoses](panel-routes.md) · [Historical cohorts](writer-limits.md)

| Historical comparison | Reports | Direct labels | Report with a path up to 24 edges | With field | Without field via local or parameter | Registered hits | Additional misses with any short path |
|---|---:|---:|---:|---:|---:|---:|---:|
| 13–16 difficult | 59 | 184 | 18 | 16 | 2 | 17 | 14 |
| 13–16 difficult, separate subset | 16 | 25 | 5 | 5 | 0 | 7 | 3 |
| 17–20 separate difficult | 13 | 30 | 5 | 4 | 1 | 4 | 3 |

Each count of reports means at least one matching edit. Columns can overlap. The original cohorts, family checks, label definitions and registrations differ. None is a new validation. The 17–20 difficult screen excludes nearby mixed call paths. Only two registered misses in those 13 have a short field path. Even promoting a correct method for every short path and retaining every original hit would give at most seven of 13, with 11 needed.

### Check the actual transfers

* [PDFBOX-412](whole/results/fourteenth/variable-census/paths.csv) has a 15-edge path without a field. In the archived version TTFGlyph2D.java line 238 passes code into CMap.lookup. The path follows result at 126–128, retval in PDFont at 443–449 and 473–488, and the return to PDFStreamEngine line 380. This path includes an operand edge through a lookup. It cannot establish the value returned by the library.
* DRILL-2590 has a 24-edge path. A write to rules in TypeCastRules line 47 connects to its static declaration at 37 and a read at 786. The path continues through isCastable, getLeastRestrictiveType and a branch in ChainedHashTable. DRILL-3554 also uses this static declaration on a different snapshot. Both examples are in the same project.
* In [HAWQ-1215](twentieth-results.md) two of three edits have paths of length three. Both begin with a store to an instance field and a load. One continues through an operand, the other through an unresolved receiver. The third edit has no receiver path even without a depth limit. The published short witnesses omit source points in this intake.
* In [EAGLE-491](seventeenth-review.md) the path from the write at AbstractPublishPlugin line 43 crosses the deduplicator field at 35 to the read at 68. The edit in this method fixes spelling. The constructor change that affects behavior has no such path. A hit on an edited method can overstate causal localization.

## A depth correction

[Paired bounds](results/depth43-scores.csv) · [Reader](atlas/depth43.pl) · [Producer](atlas/distance_replay.py)

The [writer analysis](writer-limits.md) previously described the receiver distance as capped at 24. The saved column comes from deep_receiver. Checking the column against both all-audit counters in all 267 reports found 192 edit rows longer than 24, up to 101. The [producer check](atlas/writer_opportunities.pl) now verifies the two counts separately on every run. The old numerical results reproduce unchanged.

| Cases | Any path of 1–24 edges | Only longer | No path | Registered | Best of seven lists plus writer | Also allow short paths | Also allow unlimited paths | Need |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Historical difficult | 32 | 26 | 87 | 39 | 89 | 98 | 107 | 116 |
| Historical difficult, separate | 19 | 13 | 69 | 29 | 60 | 65 | 71 | 81 |
| All reports in 20 | 16 | 0 | 23 | 13 | 21 | 27 | 27 | 32 |

The last three alternatives assume perfect selection from the seven lists and perfect recovery of any labeled method with eligible evidence, without losses. They bound positive bonuses restricted to those candidates. They say nothing about an algorithm introducing independent evidence or changing relative scores of unmarked methods. A hard reachability filter would drop 87 of the 145 historical reports even at unlimited depth.

## Complete witness census

Across intakes 13–20 the 900 report snapshots have 3,068 labels, of which 3,067 map uniquely by the saved method key. [REEF-200](whole/END-ALIASES.md) retains the prior-only span and stays in the denominator. Out of 1,158 edits with a positive receiver witness up to 24 edges, 436 are one edge away. A selected path passes through an instance declaration for 349 edits and a static declaration for eight. One path contains both. The union contains 356 edits. Another 280 have a local or parameter declaration on the path without either kind of field. The census includes neighboring edits and repeated projects. Use the hard cohorts above when evaluating the goal.

The [named point audit](results/flow43-endpoints.csv) covers intakes 13–19. It counts occurrences in the retained paths, including shared segments more than once. All 474 write–field–read sequences agree on the field name. Of these, 466 cross an instance field and eight a static field. There are 175 uses from a local declaration, 769 from a parameter and 96 from a later write. Each use points to a read with the same name. The 769 argument transfers may change names across method boundaries. A name match alone cannot verify symbol identity.

[Trace validation](atlas/flow43.pl) checks each target under both root selections and value and receiver traversals. The prior inputs retain up to six log anchors and ten frames. Both use the whole tree. Validate path length, transfer counts, declaration shapes, paired stores and loads, coverage after expanding inputs and per-report graph counts. Compare target keys to the archived labels for 13–19 and the distance multiset against the independently exported edit depths for 15–20. Intake 20 uses hashes and omits the named points. One shortest witness is selected per reachable method. Different paths can be equally short.

For each intake, the detail file keeps zero-label reports, per-view counters and historical membership. The report-level missing column flags any missing target, so a report can be both reached and missing. The panel flag uses the writer history for 13–16, the separate remote panel for 17–19 and the original difficult panel for 20. The difficult column retains the project and distance screens from the paired historical reports. The overview keeps the archived target definition, including the disputed enclosing WAVE-333 label outside the difficult cohort.

* Intake 13 [counts](results/thirteenth-flow43.csv) and [reports](results/thirteenth-flow43-issues.csv)
* Intake 14 [counts](results/fourteenth-flow43.csv) and [reports](results/fourteenth-flow43-issues.csv)
* Intake 15 [counts](results/fifteenth-flow43.csv) and [reports](results/fifteenth-flow43-issues.csv)
* Intake 16 [counts](results/sixteenth-flow43.csv) and [reports](results/sixteenth-flow43-issues.csv)
* Intake 17 [counts](results/seventeenth-flow43.csv) and [reports](results/seventeenth-flow43-issues.csv)
* Intake 18 [counts](results/eighteenth-flow43.csv) and [reports](results/eighteenth-flow43-issues.csv)
* Intake 19 [counts](results/nineteenth-flow43.csv) and [reports](results/nineteenth-flow43-issues.csv)
* Intake 20 [counts](results/twentieth-flow43.csv) and [reports](results/twentieth-flow43-issues.csv)

Run `prove atlas/flow43.t atlas/depth43.t atlas/writer_opportunities.t` from the atlas directory. The tests regenerate all counts from the published tables, verify both depth definitions and check malformed examples.

## Testing necessity on a rebuilt graph

[FlowCuts](whole/FlowCuts.java) checks the source and destination declaration IDs of load, store and use edges and emits differences between syntactic scope and compiler classification. It keeps all nodes, roots and methods. It recomputes unrestricted distances while suppressing local uses, parameter uses, instance loads and stores, static loads and stores, both kinds of use, both kinds of field access, or all four together. A method whose unbounded path disappears may lose its only connection to the roots in this projection. An alternative path may be unchanged or longer. Only disappearance establishes dependence on that edge group in this projection. An all-variable cut leaves arguments, returns, control transfers, receiver links and any unbound uses in place. It cannot establish runtime necessity.

For every declared method we also count whether the compiler associated a method symbol with its tree. Group by production policy and by files sharing a package and a top-level class name with at least one other file. Preserve all unbound method IDs and their expression counts and root flags. Reconcile all four outcomes of explicit calls by the same groups, including calls outside method bodies. Module descriptors have a separate parse pass with no expression inventory. This flags candidate conflicts. Only a separate intervention can show whether a name collision explains a failure. Controls use identical file stems with equal and distinct package declarations.

Run [cuts43](whole/cuts43.py) in a disposable copy of each original reader with the original project mirrors, roots, parser and production policy. Set R to the absolute atlas checkout, CUT_WORK to a new scratch directory and WHOLE_CLASSES to a fresh path for each reader. Run `python3 -Bm whole.cuts43 build` for the controls, then `python3 -Bm whole.cuts43 ISSUE` for each full snapshot. Require the original graph digest, exact unrestricted distances for every method, matching edit distances and monotonicity under cuts. Run `python3 -B whole/collect43.py "$ATLAS_INTAKE" "$CUT_WORK"` in R. Only publish the combined ledgers. The per-method digest covers every method in ID order, including unreachable methods. For each edit, full is the original distance and the other columns are distances with the named links disabled. A value of −1 means unreachable. The summary distinguishes edits losing paths, incidents losing any edited method, incidents losing their last edited method and rank misses losing paths. Keep this replay separate from prospective scoring.

## Cloud workspace

During intake 21 Git reported a packing failure and the publisher volume had only 142 MiB free after recovery. The [first run](whole/TWENTYFIRST.md) already used a separate volume for the graph streams. The logs do not establish which Git directory exhausted its temporary space. The cloud operator should use [cloud_scratch.pl](atlas/cloud_scratch.pl) for future acquisitions. Retain the original pins and checks. The new wrapper measures both volumes before and after each command, keeps temporary files on private scratch and disables automatic Git collection and maintenance for that command and its children. Git packs still belong to their repository. The mirror directory must also be on the scratch volume. No global setting changes.

For new cloud runs with the same layout, create private F and the mirror directory I on temporary storage. Keep the publisher R and receipt directory U durable. Example for one prefix, from R:

```sh
perl atlas/cloud_scratch.pl "$R" "$F" "$I" perl atlas/pin_trees.pl "$I" twentyfirst.json "$p" > "$U/pins/$p" 2> "$U/space-$p.log"
```

Wrap the nested fetch and blob fetch in the same way. Retain logs and reject a partial fetch. A durable check requires verified pins, full manifests, matching content receipts, enough space on both volumes through the next fetch, and no new packing error. Preserve recovered reports and input caches until the replay is independently verified. Existing tests cover environment inheritance and rejection of the wrong volume. A fresh acquisition on the cloud volumes is needed to verify the operational result.
