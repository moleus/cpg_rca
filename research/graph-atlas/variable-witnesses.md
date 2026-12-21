# Which variables are on the saved data paths?

The [structured continuation screen](results/typed-observations.csv) finds the two known Drill cases and no others in the 288 assessed reports of the [message comparison](event-reuse.md). Each contains four copies of one cast signature. The [extractor](atlas/TypedContinuation.pm) requires a recognized log or non-suppressed exception ending in `Errors:` followed by a blank line and a structured missing-function diagnostic. Intervening prose, unrelated events and non-cast signatures do not supply a type pair. These are repeated statements of the same error. Neither a direction of correction nor an improvement in rank follows from this screen. Run `perl atlas/typed_observations.pl "$W"` to reproduce the table.

The [independent replay](atlas/census_check.pl) now verifies both views of every snapshot in intakes 13–16. It checks each graph against its parent, tree ID, Java manifest and path count. It balances syntax, binding, graph declarations and reads and writes by variable class. It checks path origins, node identifiers, lengths, edge counts and selected edge types back against both sets of stage counters, including reports with no target.

A declaration can be present without lying on a saved path. A path can reach the right method through a different value from the one involved in the incident. See [the unassigned service in MARMOTTA-298](sixteenth-review.md).

## Difficult subset in the all view

Each entry after the edit count counts edited methods with one saved positive-length path of at most 24 edges. The last five columns describe **receiver-inclusive** paths and can overlap. A declaration requires a node of that class in the saved sequence. The use of a local without its declaration can still leave an edge from a write to a read. A static field belongs to its declaring class. An instance field can outlive a call and belongs to an object.

| Intake | Reports | Edits | Values | With receivers | Local | Parameter | Instance | Static | Unresolved receiver edge |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [13](results/thirteenth-witness.csv) | 9 | 16 | 8 | 8 | 2 | 5 | 5 | 0 | 2 |
| [14](results/fourteenth-witness.csv) | 79 | 325 | 46 | 69 | 18 | 56 | 45 | 2 | 6 |
| [15](results/fifteenth-witness.csv) | 8 | 20 | 10 | 11 | 1 | 7 | 4 | 0 | 2 |
| [16](results/sixteenth-witness.csv) | 3 | 3 | 1 | 1 | 0 | 0 | 1 | 0 | 0 |

These are historical path counts. Intake 14 includes known projects. [Archive audit](archive-overlap.md). Missing declarations remain in the denominator, including REEF-200 in intake 15. The separate loop variant shortened one non-primary path in DRILL-7100 from 24 to 22 in the all view. The table uses the original paths.

## Two static-field paths in Drill

Both paths start with the creation of a map in `initTypeRules` at line 47, visit the static field at line 37 and end up at a lookup by target type. Neither visits the changed membership statements. Both need receiver edges and both take 24 steps. The [path export](whole/results/fourteenth/variable-census/paths.csv) and [full-pool ranks](results/failed-cases.csv) show why reaching this field is insufficient.

- **DRILL-3554** reports a missing cast from TIME to TIMESTAMP. The [parent inserts TIME](https://github.com/apache/drill/blob/6d5d7cc27140963291e76eac72218b862aa6af45/exec/java-exec/src/main/java/org/apache/drill/exec/resolver/TypeCastRules.java#L415-L431) into the set for TIMESTAMP. The [fix](https://github.com/apache/drill/commit/357d0202cc6197921cfa50ccfcd39e2925362bce) removes that entry and changes type precedence in a second file. That additional edit is outside the saved method label.
- **DRILL-2590** reports a missing cast from BIT to BIGINT. The [fix](https://github.com/apache/drill/commit/451bc5ae024defec4e2f61e6fc0c3886cd80ec4c) removes BIGINT from the set for BIT along with other entries. It leaves [BIT in the set for BIGINT](https://github.com/apache/drill/blob/7b11e3e8fd5f0263e2165df413b36d48fdbcc0e1/exec/java-exec/src/main/java/org/apache/drill/exec/resolver/TypeCastRules.java#L153-L161). Matching the error direction alone would give the wrong explanation even if it selected the right method.

Neither pair is present in the accepted log lines, exception headers or frames. Both appear in structured diagnostic continuations after a blank line, four times each. Counting the standalone description opening as a log would leak narrative. A new diagnostic channel would need a source check, a test of the reverse relation and evaluation on new projects. The published rankings are unchanged.

Run `prove atlas/checkpoints.t` here to recompute the four summaries from the saved exports. To inspect one, run `perl atlas/census_check.pl sixteenth`. With the [intake 14 checkout](fourteenth-inputs.md), the Drill Jira pages and the two versions of TypeCastRules.java at each pair, run `FOURTEENTH_INPUTS="$W/fourteenth" prove atlas/type_rules.t` to recheck the text extraction and the four set memberships before and after the patches. The [test](atlas/type_rules.t) also checks the stored paths, rejects prose and stops at intervening events.
