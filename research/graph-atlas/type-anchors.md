# Which reports can start graph traversal?

The twentieth intake has 39 pinned parents. This [input-only replay](atlas/type_anchors.pl) reads the allowed observations, graph root counts and Git trees. It checks all field hashes and Java manifests. The [report table](results/type-anchors.csv) has one line per parent. It has no target names, edit labels or predictions.

| Input coverage | Separate projects | Related projects | All |
|---|---:|---:|---:|
| Reports | 28 | 11 | 39 |
| At least one log method | 11 | 2 | 13 |
| At least one stack method | 10 | 6 | 16 |
| Both | 6 | 1 | 7 |
| Either | 15 | 7 | 22 |
| Neither | 13 | 4 | 17 |
| Either or unique production path from a qualified name | 17 | 8 | 25 |

The [existing scope definition](atlas/remote.py) requires a recognized log method for a remote label. A stack-only match can start a traversal and still fall outside that denominator. At most 11 of the 28 separate-project reports can qualify even before inspecting edits. Keep the whole intake visible alongside the strict result. In particular, failures without roots count in the whole-intake evaluation. A method that requires one of these two roots and abstains otherwise has a coverage ceiling of 15/28 on that wider group. A ranker allowed to fall back to another signal may exceed that ceiling.

## Lost messages and alternative inputs

Of the 47 rejected level-bearing lines, 45 have a bracket format failure. All 45 occur in NETBEANS-3903 and NETBEANS-586, which already have stack roots. The 17 without roots have 86 accepted lines in total and only one rejection, in DIRAPI-238. The [template replay](whole/results/twentieth/line-quality.csv) finds 34 additional matching lines and 15 extra candidate methods in NETBEANS-586 alone. The comparison uses the original production index.

Look for explicit class names with two or more lower-case-initial package components anywhere on accepted log lines. Map each qualified type to an exact path suffix with a component boundary in the pre-fix Java manifest. Require one file and retain its [path hash](results/type-paths.csv). Of 49 distinct report/type pairs, 17 resolve uniquely, 32 have no match, none are ambiguous. A missing path can mean a library, generated class, different package layout or extraction failure. This does not check the declared Java package.

Four of the 17 reports without method roots now have a possible file. CLI-347 names a test. JXPATH-85 and XMLSCHEMA-53 each identify one production file, and TEXT-210 identifies two. This is a diagnostic after seeing the input formats. A file match gives no evidence that one of its methods was edited. Keep the two [registered orders](twentieth-inputs.md) unchanged.

## Why frame counts differ

The [body parser](atlas/ReportChannels.pm) recognizes 1,180 occurrences at the start of stack lines. Normalizing constructor and lambda names and deduplicating by file stem, method and line leaves 417 distinct positions within reports. The [graph input](atlas/ninth.py) scans the whole description after two rounds of HTML decoding. Replaying its pattern finds 1,241 occurrences and 441 distinct positions. The graph contains all 417 body positions plus 24 more across eight reports. Repetition and wider matching account for the difference on this intake. The two counts cannot be divided to estimate loss. A position can still be in a dependency or outside a recognized declaration. CLI-347 and DIRSTUDIO-868 have eight and 22 positions respectively but no matched stack methods.

## Replay

Run from the atlas with the [pre-fix mirrors and pinned report pages](twentieth-acquisition.md). Perl needs HTML::Entities, jq and ripgrep. No blob fetch is required.

```sh
set -o pipefail
perl atlas/type_anchors.pl "$W/twentieth" | cmp - results/type-anchors.csv
perl atlas/type_anchors.pl "$W/twentieth" --paths | cmp - results/type-paths.csv
prove atlas/type_anchors.t
```

## Second source pass

The [complete-source diagnostic](whole/anchors20.py) reuses the [literal scanner](whole/literal_sites.py) on every regular Java file, including tests and examples. It verifies source hashes, row order and the full multiset of method declarations against each all-view graph. It retains explicit log and exception literals, bracketed messages and stack coordinates as separate channels. A frame must match its package suffix, source stem, normalized method name and line range. An event with several possible methods, an unnamed site or a duplicated declaration supplies no unique method. Production eligibility is recorded separately.

For projects with multiple reports, rotate observations to the next sorted report in the same project as a negative control. A rotated match can be valid shared code. Compare the number of cases with new methods on exactly the paired projects. This measures alternative inputs, with no change to sealed ranks. New methods can differ because of the matching algorithm as well as file coverage.

Run in the staged cloud environment described in [the twentieth intake](whole/TWENTIETH.md) after the registered evaluation. Add the source pass, its two Java scanner sources, the literal scanner and the type anchor table to that reader. Supply a temporary directory on the memory filesystem and a new durable results directory. A second run checks the existing CSVs.

```sh
python3 -Bm unittest whole.test_anchors20
python3 -Bm whole.anchors20 "$W" /dev/shm whole/results/anchors20
```
