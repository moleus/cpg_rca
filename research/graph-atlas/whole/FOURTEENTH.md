# Does checking the invocation improve method localization?

**[Correction to independence](../archive-overlap.md)**. Of the 79 reports, 49 repeat an exact archived pair and 70 belong to archived projects. This table preserves the original comparison. Excluding those projects retrospectively leaves 6/9 hits.

**No primary Top 10 membership changed.** With all available roots, the registered score found an edited method in **23 of 79 reports (29.1%)**. Disabling the check found the same 23. The 80% target required 64. Against the expanded initialized ranking there were two gains in Pig and one loss in Drill. The old supplied rule alone found exactly the same 23 reports.

[Protocol](../fourteenth-inputs.md) · [Frozen cohort](https://github.com/moleus/cpg_rca/commit/b2a792416cf7df395ce9ba6861a4ceb088c143e1) · [Full candidate replay](https://github.com/moleus/cpg_rca/commit/c3dadd7e84c2e8d464c535221893d38d81f03acc) · [Verified decisions](https://github.com/moleus/cpg_rca/commit/26342bee86fe7fa9483c2b65bb36ced4c3f815cf) · [Log availability](FOURTEENTH-QUALITY.md)

## Why the target was out of reach

The checked rule can only increase a score. If the best edited method already missed and no edited method gets a bonus, raising the scores of other methods cannot turn that report into a hit. This gives testable bounds on what a positive bonus can achieve with the current roots and paths.

| All-roots diagnostic on the same 79 reports | Reports |
|---|---:|
| Initialized Top 10 | 22 |
| Value witness to an edit within 24 edges | 30 |
| Receiver-inclusive witness to an edit within 24 edges | 39 |
| Value / receiver-inclusive reach without a length limit | 40 / 54 |
| Already a hit or reachable within 24 edges | 48 |
| Already a hit or reachable without the length limit | 62 |
| At least one edited method gets a checked bonus | 30 |
| Already a hit or receives a checked bonus on an edit | 40 |
| Keep the prescribed bonuses only on true edits, using labels | 32 |
| Actual checked score | 23 |

The value-reachable reports are a subset of the receiver-reachable reports at both depths. For 17 reports the prior misses and even unbounded traversal never reaches an edit. Thus the **62-report upper bound** is already below the required 64. It applies to raising scores only on these reachable methods with the same prior. A different graph, evidence source or scoring rule could have a different bound. The 32-hit line is a separate diagnostic that uses the answers to remove all bonuses from non-edits. It requires the answer at prediction time. [Bounds by issue](results/fourteenth/primary-bounds.csv) · [Independent calculation](fourteenth_bounds.py)

### Candidate recovery and competition

The original 107,583 candidates in this subgroup included 155 of 325 edited methods. Expanding to 1,417,292 candidate occurrences recovered all 170 missing labels across 34 reports. Nine recovered edits in five reports got a bonus. **None reached the first ten.** Every checked hit came from a previously retrieved candidate.

| Prior retrieval | Reports | Added edits | Added edits with bonus | Checked hits |
|---|---:|---:|---:|---:|
| No edit retrieved | 15 | 31 | 6 | 0 |
| Part of the edit set | 19 | 139 | 3 | 3 |
| All edits | 45 | 0 | 0 | 20 |

The [tie audit](results/fourteenth/restored-ties.csv) shows that the best recovered edit, SCM-441 GitUpdateCommand.executeUpdateCommand, scored 0.25. Two candidates had a higher initialized score, but after bonuses 40 scored higher and 79 tied including the edit. Its rank is 119. Even putting every recovered edit first in its own tie block would not yield a single recovered Top 10 hit. In DRILL-5564, AsyncPageReader.nextInternal had 228 higher competitors and occupied a tie block of 452. Increasing recall alone left the ranking problem unsolved.

### What the invocation check actually measures

In the primary group it rejected 36,090 of 87,310 value witnesses and 56,322 of 124,677 receiver witnesses. The two counts overlap by method. It reduced the score of 37,971 candidates in 64 reports, including 25 edited methods in 12 reports. In 666 candidate occurrences a receiver bonus replaced a larger value bonus. The best edit improved in 34 reports, worsened in six and stayed at the same rank in 39. None of those movements crossed the primary Top 10 boundary.

There is a structural reason. [VariableGraph.invoke](../runtime/VariableGraph.java) adds an operand edge from an argument expression directly to its invocation. A matched trip through the formal parameter and back to the same invocation would take at least two edges. Both [shortest-path searches](Whole.java) permit the direct operand edge. The longer matched detour cannot win. A balanced path can exist in the full graph and still be absent from every selected witness.

We tested this explanation after scoring. [Dropping every site ID](fourteenth_structure.py) and simply testing for an argument followed by a return in the same field-delimited segment reproduced all decisions across **2,062,568 witnesses**. There were zero unavailable IDs and zero matched pairs within a segment. In the all-roots view 467,008 of 1,115,587 witnesses were rejected. In the limited view 401,984 of 946,981 were rejected. Without resetting at fields, the structural predicate would flag 367,106 and 325,751 more witnesses respectively. [Counts by view and mode](results/fourteenth/witness-structure.csv) omit empty groups, whose zero totals are checked against the baseline receipts. This equivalence is specific to these shortest paths. It need not hold for alternative routes, other edge weights or a graph without the direct operand shortcut.

## Top 10 results

All rows use the full candidate inventory. The first six columns after the count are the five reference rules and the identical unchecked score. Context and flow are secondary trained comparisons. The last column gives checked gains and losses against initialized on the same reports.

| Population | N | Initialized | Distance | Stored | Supplied | Hard | Unchecked | **Checked** | Context | Flow | G / L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Primary** | 79 | 22 | 22 | 21 | 23 | 13 | 23 | 23 | 17 | 19 | 2 / 1 |
| Unique primary | 74 | 21 | 21 | 20 | 22 | 12 | 22 | 22 | 16 | 18 | 2 / 1 |
| Primary outside frame files | 73 | 19 | 19 | 19 | 21 | 11 | 21 | 21 | 14 | 17 | 2 / 0 |
| Clean | 459 | 115 | 116 | 111 | 113 | 44 | 113 | 115 | 116 | 118 | 6 / 6 |
| No internal repeats | 439 | 113 | 114 | 110 | 112 | 42 | 112 | 114 | 114 | 116 | 6 / 5 |
| All reports | 466 | 115 | 116 | 111 | 114 | 44 | 114 | 116 | 116 | 118 | 7 / 6 |

### All projects with primary reports and family checks

| Population | N | Initialized | Distance | Stored | Supplied | Hard | Unchecked | **Checked** | Context | Flow | G / L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| drill | 34 | 6 | 6 | 5 | 5 | 5 | 5 | 5 | 6 | 6 | 0 / 1 |
| empire-db | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 / 0 |
| maven-checkstyle-plugin | 2 | 2 | 2 | 1 | 2 | 1 | 2 | 2 | 1 | 1 | 0 / 0 |
| maven-pmd-plugin | 1 | 1 | 1 | 1 | 1 | 0 | 1 | 1 | 0 | 0 | 0 / 0 |
| maven-project-info-reports-plugin | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 1 | 0 / 0 |
| maven-scm | 4 | 2 | 2 | 2 | 2 | 1 | 2 | 2 | 3 | 3 | 0 / 0 |
| pdfbox | 10 | 3 | 3 | 4 | 3 | 2 | 3 | 3 | 3 | 3 | 0 / 0 |
| pig | 26 | 7 | 7 | 7 | 9 | 3 | 9 | 9 | 4 | 5 | 2 / 0 |
| Primary Maven | 8 | 6 | 6 | 5 | 6 | 3 | 6 | 6 | 4 | 5 | 0 / 0 |
| Primary non-Maven | 71 | 16 | 16 | 16 | 17 | 10 | 17 | 17 | 13 | 14 | 2 / 1 |
| All Maven | 156 | 59 | 59 | 56 | 60 | 14 | 60 | 60 | 60 | 61 | 1 / 0 |
| All non-Maven | 310 | 56 | 57 | 55 | 54 | 30 | 54 | 56 | 56 | 57 | 6 / 6 |
| All Drill | 130 | 26 | 26 | 23 | 21 | 15 | 21 | 23 | 29 | 28 | 1 / 4 |
| All Pig | 126 | 24 | 24 | 25 | 28 | 10 | 28 | 28 | 20 | 22 | 5 / 1 |

The [full tables](results/fourteenth/site-groups.csv) include all 18 projects, including ten with no primary reports. The outside group requires that no edited Java filename stem appears in a raw frame. The unique group additionally removes within-repository repeats from the primary set. These are overlapping sensitivities.

### Paired results and counterexamples

* Against initialized, PIG-174 moved from 36 to 6 and PIG-416 from 19 to 6. DRILL-4964 fell from 5 to 17. The old supplied rule already put the two Pig reports at 5 and 6. In DRILL-4964 the edited getDatabasesHelper received no bonus while competitors did. The [case-level scores](results/fourteenth/site-cases.csv) and [edit ranks](results/fourteenth/primary-edits.csv) record these movements.
* Against unchecked, there were zero primary gains and zero losses. Across all 466, there were two gains and zero losses, both outside the primary set. DRILL-2350 moved from 12 to 10 and DRILL-6594 from 14 to 5. The latter was 59 under initialized. These two examples come from a single repository.
* Against hard pruning, checked gained 11 primary cases and lost one. Hard pruning excluded every edit in 48 reports. Retaining candidates matters even when their shortest paths are unavailable.
* The checked model's primary Top 1 fell from nine under initialized to six. Top 3 stayed at 11. MRR@30 was 0.159 for initialized, 0.138 unchecked and 0.139 checked. A single extra Top 10 hit does not imply a better first answer.
* Context to flow gave five gains and three losses on 79, and seven gains and five losses on 466. The trained flow variant still fell short of initialized on the primary set. Repeating training under two Python hash seeds produced byte-identical coefficients, cases, groups and top candidates.
* The limited-root checked score found 22/79 and 117/466. All roots gave 23/79 and 116/466. The primary change was one gain and no loss. On the full set there was one gain and two losses. Additional input did not consistently improve the final ranking.

The [paired table](results/fourteenth/site-paired.csv) includes exact two-sided sign flips of net Top 10 changes by project. The primary p is 1.0 for checked versus initialized and 0.5 for flow versus context. The former contrast has only two projects with nonzero changes. The test assumes independent project signs under the null. The shared Maven family and the small number of informative projects limit inference. The secondary comparisons are exploratory, without multiplicity adjustment.

## Coverage and verification

All 466 pairs completed. In **each** view, 575,415 files yielded 6,671,321 method declarations, 146,138,629 nodes and 198,306,430 edges. The projections matched on file inventories, declaration keys and graph digests. Including 87 prior records without a declaration gives 6,671,408 candidate occurrences. Of 1,672 method labels across the full population, all mapped uniquely. Thirteen reports had no label at all. Occurrences across different revisions count separately.

The compiler recovered syntax trees despite errors. Across all parents, 321 had no syntax diagnostic and 145 had at least one. None was free of all later diagnostics. The compiler saw 34,088,034 invocation sites. Of these, 17,903,247 resolved into the graph, 8,813,740 resolved to another executable, 7,368,112 were uncertain and 2,935 were unvisited. Missing static edges are plausible. There is no runtime coverage ground truth.

The [variable census](results/fourteenth/variable-census/cases.csv) reconciled 16,856,947 syntax declarations per view. Mapped counts were 7,773,458 local, 6,252,979 parameter and 2,797,559 field declarations. The remaining 32,951 were unbound. None was ambiguous or missing after binding. The same controls as the previous intake passed. All 932 streams passed the byte comparison. The numerical replay reconstructed 6,524 legacy ranks, including hard pruning. A separate [forward traversal](fourteenth_verify.py) checked all 3,769,804 exported node records, all 2,062,568 witnesses, 798,325 decision rows and both new scores using independent tie blocks. The trained models were also checked from their published weights over every candidate, including all 13,950 exported top rows.

### Implications

The data support three distinct failure modes. Missing observations can remove the initial anchor. Even with anchors, a fix can be outside the reachable region. Even with reach, hundreds of unrelated candidates can share a bonus. A useful follow-up would pair application events with the exporter output and request identifiers, then measure whether a concrete branch decision or failed invariant distinguishes the competing producers. This intake does not test such instrumentation.

## How to read the comparison

The unit is a Jira report and a linked patch. The target is a method modified in the parent revision. This proxy can include incidental edits and omit changes that have no matching method. It cannot identify the runtime cause with certainty. There is no paired application log for these issues. See [the data-quality audit](FOURTEENTH-QUALITY.md) for controlled losses and separate evidence from service-level fault injections.

The [prospective contract](../fourteenth-inputs.md) required a clean remote case, strict off-stack eligibility and all available roots. The denominator was frozen [before graph scoring](https://github.com/moleus/cpg_rca/commit/b2a792416cf7df395ce9ba6861a4ceb088c143e1). We kept every candidate, including prior names without a graph declaration. An added declaration receives zero initialized score. Credit requires a unique name match to a method edit and the worst position of its entire tie block to be at most ten. We take the best such edit. A zero rank in the tables means a miss. Mapped, reachable and ranked in the first ten are three different events.

Initialized is the historical prior on this expanded inventory. It already uses graph features. Distance adds 0.32 / (3 + d) for positive receiver distance. Stored and supplied use the legacy 0.20 and 0.25 bonuses respectively. Hard keeps uniquely named prior candidates with positive receiver distance and reranks them by the prior. [Context and flow](choice.py) fit the earlier 153 primary reports (32 + 41 + 45 + 26 + 9), with one numerical thread. The context control uses method, name, file and root information. Flow adds path and competition features. Neither uses test outcomes to set weights. These comparisons measure incremental value over initialized. They cannot establish an effect against a text-only baseline.

### Consistency rule

[FourteenthSites](FourteenthSites.java) records the invocation node associated with every selected argument or return transfer during construction of both search trees. It restores the enclosing site after nested argument scans. The observer retains the exact winning edge, including its edge number. No subsequent path search chooses the edge. The bounded state search in Detail is disabled. The stock and instrumented observers run in independent JVMs on the same bytes and roots. After removing the observer's side records, every output byte and every counter must match.

For each method and each of the two channels, walk the recorded shortest witness backwards. A return pushes its invocation ID. An argument pops the pending ID if present. A conflict or missing ID rejects the bonus for that witness. Open ends at a boundary are allowed. A field store or load clears the stack. A rejected path says nothing about alternative paths. Paths are limited to 24 edges for the bonuses. The separate reach counts use unrestricted distance.

For production methods outside the roots, the registered score adds 0.25 for an accepted value path starting with an argument and containing consecutive store and load edges. Otherwise it adds 0.10 for an accepted value path containing that pair. Otherwise it uses 0.32 / (3 + d) for an accepted positive receiver distance d. Only one bonus applies. The unchecked control ignores conflicts and missing IDs under the identical priority and eligibility rules.

[Controls](results/fourteenth/site-controls.csv) exercise both channels. In one line of source, a call at node 13 returned through node 17 on the selected shortest witness. The check rejects it. A matching route from 13 to 13 was verified edge by edge in the full synthetic graph. That positive detour is longer than the direct operand edge. The field case crosses a store and load between invocations 15 and 19 and is accepted. Additional tests cover boundary transfers, unavailable sites, nested order, fallback, non-stacking, tied ranks and 20,000 synthetic paths checked in opposite directions.

### Inputs and compiler limitations

The Jira funnel includes 11,572 fixed bugs from 23 prefixes, 1,114 reports with log evidence, 595 unique eligible subject matches, 594 chronological matches and 466 pairs changing existing production Java files in 18 repositories. All 466 parents and trees are distinct. All pinned field hashes, the pair tables, manifests and overlap lists were verified. Seven reports fail the cross-repository overlap screen. Another 20 fail the within-repository check. The full clean and internally deduplicated populations have 459 and 439 reports. The corresponding strict primary subsets have 79 and 74.

All 575,415 regular Java occurrences were read and verified against Git blob IDs, totaling 4,163,467,420 bytes per input inventory. This includes tests, examples and raw source templates. No project programs, generators or annotation processors ran. As in the preceding intake, the separate historical prior uses its original selected files and evidence limits. The two full projections have no file or candidate budget. The limited view uses six logger methods, ten stack methods and no raw positions. The all-roots view supplies every matched method and the available raw frame positions. The two bonus searches start from logger calls and calls within matched stack methods. The raw positions enter separate diagnostics.

The first selected-source run failed with a JDK 21.0.13 assertion in the speculative scanner's error position handling. A separate [parser check](../atlas/fourteenth_parser.py) tested 69,748 distinct path and blob pairs. It reproduced the failure on 238 distinct pairs across 2,621 occurrences, all under Drill codegen/templates. A local copy of the exact OpenJDK release's VirtualScanner class keeps an isolated error position in place of its two unconditional assertions. Only affected full parents (all 130 Drill revisions) use this process-local compiler change. It is the same for baseline and observer. No application source was altered or removed. The [path and blob ledger](results/fourteenth/parser-recovery.csv) and [per-parent counts](results/fourteenth/parser.csv) distinguish this recovery from ordinary syntax diagnostics. A temporary copy of the prior receiver cache retained staging paths, so all 114 Drill receiver outputs were compiled again in their final directories. All matched after path normalization.

The [Drill audit](../drill-templates.md) counts 11,447 template occurrences. The compiler reported 132,750 declarations in 11,354 of them. All 30 [modified templates](results/fourteenth/template-edits.csv) in 13 reports contained declarations. Only four method labels across two reports correspond to those template paths. All four were uniquely mapped. DRILL-6530 and DRILL-5039 changed only templates and have no method label. Neither edited template required the scanner recovery. Both remain misses in the full denominator. Parsing a template cannot reconstruct its generated runtime methods.

## Reproduction and tables

Use the [cloud cache layout](../ninth-project.md#replay-in-the-cloud) with historical training inputs, complete pinned source mirrors, Jira pages and the [fourteenth metadata checks](../fourteenth-inputs.md). Use Python 3.13, OpenJDK 21.0.13+9, Perl, gzip and the same numerical libraries as the preceding intake. Set W to the lab root, ATLAS to the absolute graph-atlas directory and RUN to a fresh scratch directory. The [driver](fourteenth.sh) is split so the gate can be checked before scoring. The cloud run used the same stages with separate logs, checkpoints and disjoint project or manifest partitions. Four JVM workers each had one active processor and a 3 GiB heap for the full graphs. Java compilation of lab helpers uses -proc:none. The parser recovery build fetches the pinned OpenJDK source and verifies its SHA-256.

From the graph-atlas directory run each stage in order. With the published tables already available, only the offline stage is needed for the rank replay.

```sh
bash whole/fourteenth.sh input
bash whole/fourteenth.sh gate
bash whole/fourteenth.sh graphs
bash whole/fourteenth.sh scores
bash whole/fourteenth.sh offline
```

* [Eligibility](results/fourteenth/eligibility.csv), [root counts](results/fourteenth/root-counts.csv) and [intake gate](results/fourteenth/intake-gate.csv) preserve the pre-score population.
* [Inventory](results/fourteenth/inventory.csv), [graph statistics](results/fourteenth/graphs.csv) and [baseline receipts](results/fourteenth/stock.csv) cover every report and both views. The parser fingerprint is separate from the lab class fingerprint.
* [Variables](results/fourteenth/variable-census/cases.csv), [paths](results/fourteenth/variable-census/paths.csv) and [loops](results/fourteenth/variable-census/loops.csv) describe declarations and edited-method witnesses.
* [Methods](results/fourteenth/methods.tsv.xz) contains all candidate scores at initialization and paired features. [Edit names](results/fourteenth/targets.tsv.gz) are used for evaluation. [Starts](results/fourteenth/starts.tsv.xz) and [steps](results/fourteenth/steps.tsv.xz) store every available method witness and the union of its selected edges. Join on report, view, channel (0 value or 1 receiver) and node. Parent zero terminates a chain. A missing start means distance −1.
* [Decisions](results/fourteenth/decisions.tsv.xz) contains all positive bonuses, mapped edits and candidates in either Top 10. A missing decision row has zero bonus. [Per-view ranks](results/fourteenth/site-cases.csv), [group results](results/fourteenth/site-groups.csv) and [paired gains and losses](results/fourteenth/site-paired.csv) use the complete pools.
* [Choice results](results/choice/fourteenth/cases.csv) and [coefficients](results/choice/fourteenth/coefficients.csv) support a separate reconstruction of all ranks. [Primary access](results/fourteenth/primary-access.csv) and [edit-level data](results/fourteenth/primary-edits.csv) trace the difference between retrieval and ranking. Mechanism tags from the [peer review](../fourteenth-review.md) are retrospective and used only after scoring.
