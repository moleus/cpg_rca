# Three explicit sites outside the graph walk

All three outstanding calls in the [21,208,607-site reconciliation](../results/cuts43-calls.csv) are Java parser interpretations of FreeMarker conditions inside code generation inputs. They survived attribution at the **same object identities**. No replacement occupied the same coordinates. The original denominator, three outstanding sites and graph digests remain unchanged.

| Snapshot | Template, line and column | Textual header | Explicit before | Calls after attribution | Original identities retained | Scanned explicit |
|---|---|---|---:|---:|---:|---:|
| ARROW-401 | [FixedValueVectors.java 554:12](https://github.com/apache/arrow/blob/0ac01a5bf6747a5855d20632c9c7874483b9830a/java/vector/src/main/codegen/templates/FixedValueVectors.java#L554) | get, 553 | 6,279 | 6,520 | 6,279 | 6,278 |
| ARROW-402 | [FixedValueVectors.java 556:12](https://github.com/apache/arrow/blob/14ed1be2d89fedc31f4015456cda28216f926dcc/java/vector/src/main/codegen/templates/FixedValueVectors.java#L556) | get, 555 | 6,488 | 6,729 | 6,488 | 6,487 |
| ARROW-17785 | [UnionWriter.java 223:22](https://github.com/apache/arrow/blob/bed6f8e594093d59aaaed8df3d31d4c0ec905182/java/vector/src/main/codegen/templates/UnionWriter.java#L223) | write, 221 | 69,007 | 70,196 | 69,007 | 69,006 |

The path classifier assigns these files to production without a duplicate top-level type. All three live under `src/main/codegen/templates`. [The site table](results/arrow_sites/sites.csv) includes exact pre-attribution UTF-16 offsets, file and graph hashes, node kinds, parent paths and the first missed child. A separate complete tree scan identified exactly one call at each offset. Its kind, span and owner were identical to the frozen record.

## Why the visitor skips these nodes

Each METHOD_INVOCATION span lies inside an if directive. In the first two snapshots the template predicate is startsWith. In the third it is starts_with. When read as Java, the first two occur under GREATER_THAN and the third has an additional CONDITIONAL_EXPRESSION parent. In every case the nearest entered node was ASSIGNMENT. The immediate child skipped by the graph visitor was the assignment's left operand, verified by reference equality. The [assignment visitor](../runtime/VariableGraph.java) handles a member receiver or array index and the [coverage overlay](Coverage.java) handles parentheses. It does not recursively traverse these invalid assignment targets. This explains the missing calls without assuming an attribution rewrite, a missing dependency or an executed call.

The template header is descriptive only. No recorded method covers any of the three positions (owner 0). The files contain 99, 99 and 45 recorded methods respectively. None has a frame or log role or a direct edit. [Matched observations and edits](results/arrow_sites/relations.csv) were checked against the entire export.

| Report | Root methods | Direct edit ID | Role | Data / mixed call depth | Registered rank |
|---|---:|---:|---|---:|---:|
| ARROW-401 | 0 | 409 | none | −1 / −1 | 1 |
| ARROW-402 | 8 | 1024 | none | 28 / 1 | 78 |
| ARROW-17785 | 9 | 3517 | none | 2 / 2 | 9 |
| ARROW-17785 | 9 | 3522 | frame | 1 / −1 | 2,571 |

A zero-distance call root does not receive a positive traversal rank. No ordinary application call was shown to be missing by these three records. This does not certify resolution of uncertain calls or generated code.

## Reproduction

Use the full panel 19 stage and parser configuration from [the ablation](../flow43.md), with fresh WHOLE_CLASSES and the graph-atlas root R appended to PYTHONPATH. Keep the original N, W, PM_PARSER, RUN and CUT_WORK. The same pinned VirtualScanner class is verified by [parser19](parser19.py). The [probe](ArrowSites.java) is compiled only into the scratch copy by [arrow_sites.py](arrow_sites.py).

```sh
export ATLAS_INTAKE=nineteenth GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
export PYTHONPATH="$ST:$ST/whole:$R:$PYTHONPATH"
unset JAVA_TOOL_OPTIONS
cd "$ST"
python3 -Bm whole.arrow_sites build
python3 -Bm whole.arrow_sites verify
```

The first disposable observer added a generic scan override in Whole after compiling its subclasses. On ARROW-401 that created recursion between a new bridge method and the precompiled VariableCoverage super call. The failed run emitted no results. Inspection of the compiled descriptors confirmed the cause. The corrected probe records entry in the existing VariableCoverage override and compiles the entire hierarchy together. All three original tasks completed on the original trees, including ARROW-401. Both CSVs matched independently serialized replays. The original tool, sources and graph outputs were never rewritten.
