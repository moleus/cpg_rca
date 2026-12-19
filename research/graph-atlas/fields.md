# Variable coverage beyond the immediate stack

The [earlier audit](variables.md) distinguishes a local in one invocation, a parameter, a field on an object and a class field. An ordinary local ceases to be available when its frame returns. Its value may have escaped via a return, an argument, a captured reference, an object or an external write. A saved object can outlive that call without any static variable. The Flink snapshot [same-object and other-object controls](results/counts.csv) demonstrate this. A stack recorded on failure can omit the earlier writer.

## What adding parent types recovered

Reconstruct the initial graphs and extend each from the parent revision along Java extends and implements declarations, up to 16 more production files. Prefer declared imports and package neighbors, leave ambiguous short names unresolved. This file-level approximation may select an unrelated unique type. It does not resolve every nested type. Roots are expressions on identified frame lines and logging calls in up to six anchor methods. A logging call in an anchor need not have run. Search backwards at most 24 edges. Keep the union of the two sets of witnesses per issue. A chain cannot switch between compiler runs.

The [ledger](results/field-audit.csv) has three rows per issue. [Counts](results/field-summary.csv) below are reports with at least one match. The strict 60 are included in the 271. The 313 are the [previously scored](results/through-seven.csv) difficult cases from six successive tests, now development data. They start with up to five extra files selected from log or exception features. The 271 start with anchor and frame files only. Do not compare those fractions as equivalent samples.

| Population | Roots | Local upstream | Parameter | Instance | Static | Changed method before → union | Changed method writing instance / static |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original 271 | 185 | 165 | 182 | 164 | 89 | 29 → 31 | 15 / 0 |
| Strict 60 | 60 | 49 | 59 | 49 | 21 | 4 → 4 | 1 / 0 |
| Later 313 | 305 | 270 | 277 | 221 | 163 | 20 → 24 | 12 / 1 |

A method match needs an upstream expression in a labeled method outside the selected anchor and frame methods. The first row can include other easy cases. Only 14 of the 24 later cases retain a path with value transfers and computations alone. The broader search allows control dependencies and call operands. No inference of feasibility, receiver identity or historical input follows from a static witness. Every nonempty graph reported javac errors under the partial classpath. Absence of a path is inconclusive.

Across 584 reports, 478 gained files. There were 1,216 additional file selections for the original group and 2,425 for the later group. In 413 reports the extended graph bound additional accesses to declarations. In 120 it reached extra fields, in 26 it added roots, and in eight it reached extra changed methods. Six gained their first match, FLINK-14315, FLINK-5553, CXF-5110, WICKET-3387, ASTERIXDB-1481 and HUDI-1200. FLINK-21748 and FLINK-6652 already had matches. No selected seed file was dropped. Comparing extended sets with their unions found no lost root, bound site, reached field or reached method by the recorded identities. Bound sites count positions, not the correctness of their binding. This is coverage after looking at labels. No earlier ranking is revised.

## When the answer is a field

[Declaration changes](results/field-edits.csv) compare tokens by path, enclosing type and name across modified production Java files. Exclude whitespace and comments, count a changed declaration on each side and treat a multi-variable declaration as a unit. Entirely new, deleted and renamed files are outside this check. The 516 rows across 160 issues include 197 parent declarations in 88 reports, 157 instance and 40 static. The other 319 rows are on the fix side. Three fix rows have parser diagnostics. Only parent declarations enter the [path audit](results/field-witnesses.csv). The change inventory is used for evaluation alone.

Six of 57 original reports and five of 31 later reports with parent edits reach an edited declaration. In ZOOKEEPER-1513 the read of static maxBuffer controls the throw. In FELIX-3784 an element of a static array goes through local pluginClassName and two parameters to a retained instance field and the log. That explains the printed plugin name. The reported missing class requires separate classpath evidence.

The transient modifier flipped in WICKET-1701 and HUDI-1200. A simple diagnostic marks a transient instance field with an identity path to a frame expression when the description contains NullPointerException. Only HUDI-1200 fired. Loading the parent class recovered KeyGenerator.config at line 44, its inherited use at CustomKeyGenerator line 129 and the parameter of SimpleKeyGenerator read on line 35. The [controlled serialization experiment](scenarios-results.md) establishes the loss of that field on the tested round trip. The method label overlaps a blank-line deletion. Neither this single design case nor a method-level hit rate measures how often the field rule generalizes.

## WICKET-3387 separates influence from cause

[Parent](https://github.com/apache/wicket/commit/d7b6c39ba8a3dc9f8978ddde6ad19cf50ec65de5) and [fix](https://github.com/apache/wicket/commit/99efa2ee4d5fbff926827fd35bc05e4d68af2a38). The [paths](results/toolbar-paths.csv) from the counter read and the prefix literal each cross 19 edges to warn. They pass through constructors for Panel, WebMarkupContainer, MarkupContainer and Component, then a setter, the instance id field, and getId. The 21-edge path from the post-increment write can influence a later ID. That write does not supply the old value returned by the same increment.

Compile the original AbstractToolbar and AbstractRepeater from each revision. Stubs carry the ID, supply a single iterable child, select development mode and capture the warning stack. Construct three objects before rendering in order 2, 0, 1. In three fresh JVMs per version the [36 distinct conditions](results/toolbar.csv) agreed. The parent warned for all three prefixed IDs in development mode, the fix for none. Injecting the prefix restored all three warnings on the fix. Keeping the same numbers with digits alone removed all three on the parent. Development mode off suppressed all warnings. No warning stack included AbstractToolbar. The prefix violates the predicate for these inputs. Changing the counter between 0, 1 and 2 did not change the result. This isolates two original methods with simplified infrastructure. The historical v4 miss stands.

## Replay

Use the [source preparation](remote-replay.md) and [seventh environment](scenarios-protocol.md), including the parent Git repositories, local report caches and extracted feature archives. Run from this directory. The CSV tests require the pinned Python dependencies and no raw tickets.

```sh
python3 -Bm atlas.variable_inputs "$W" blind
python3 -Bm atlas.slice_inputs "$W" training
python3 -Bm atlas.slice_inputs "$W" test
python3 -Bm atlas.ancestry "$W"
python3 -Bm atlas.field_edits "$W"
python3 -Bm atlas.field_audit "$W"
python3 -Bm atlas.toolbar "$W"
python3 -Bm unittest atlas.test_fields
```
