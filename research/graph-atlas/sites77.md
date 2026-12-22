# Which missing calls could change the data path?

[Audit](atlas/sites77.pl) · [Groups](results/sites77.csv) · [All 41 reports](results/visits77.csv) · [Probe](whole/Inventory77.java) · [Paired replay](whole/repair77.py)

The [review](review75.md) identified 41 earlier difficult misses with a path through calls and no positive-length receiver data path to a direct edit. A missed invocation could remove a link even when every file was included. Check the visitor before attributing these failures to a ranking rule.

## Count the losses separately

The two observation projections agree on parent, tree, manifest, structural digest, method counts, node counts, edge counts and invocation accounting for 1,964 parents. Every regular Java file in the corresponding census was parsed. Each parent counts once. Repeated paths in different revisions count again. At each parent, original invocations and class constructions equal the visited and unvisited counts combined. Every visited original has one of three attribution outcomes. A compiler-generated call cannot compensate for a missing original.

| Reports | With missed visits | File occurrences | Explicit sites | Missed visits | Visited with uncertain binding |
|---|---:|---:|---:|---:|---:|
| All 1,964 | 572 | 2,326,376 | 132,086,761 | 398,530 | 33,445,199 |
| 145 historical difficult | 67 | 193,181 | 9,985,070 | 34,097 | 2,632,815 |
| 101 historically separate difficult | 44 | 118,799 | 5,714,315 | 33,583 | 1,619,670 |
| 8 later difficult | 0 | 8,165 | 327,708 | 0 | 142,775 |
| 41 reviewed | 16 | 53,257 | 2,692,852 | 826 | 672,291 |
| 25 reviewed with complete visits | 0 | 26,696 | 1,619,817 | 0 | 365,244 |

The older and newer visitors saw different projects. Differences in totals between these groups cannot measure the effect of a repair. In the 1,078 parents with the identity check, all 2,938 missed sites remained attached to the compiler tree. The earlier 886 did not record this check. The identity columns count only audited parents. The three newer reviewed reports with missed visits all come from Drill. [Arrow](whole/ARROW-SITES.md) previously showed that a template predicate can look like a Java invocation. Check each span before drawing that conclusion for Drill.

All 41 reviewed graphs have uncertain calls and unbound variable accesses. Their 108,576 unbound accesses and 1,926 declarations without method symbols are separate gaps. They give no evidence by themselves that the affected operations lie on a particular failure path.

## Paired cloud check

Run the 16 affected complete parents with all published observations. This test covers 26,561 file occurrences, 248,762 methods and 88 directly edited methods. No file or depth cap applies to the two distances being compared. Keep the 25 parents with no original visit gap visible. The test only addresses the missing visits in this subset.

* Verify the complete source manifest, each blob, observation hash, compiler statistics, graph digest, decompressed stream and compressed checksum before comparison. Use the same parser recovery class and hash as the archived Drill run.
* In the 13 older parents compare Whole with the existing [Coverage visitor](whole/COVERAGE.md). Instrument disposable copies. Require identical ordered method keys and observation roles. Match the multiset of missing coordinates, including kind and owner, to recovered and residual sites. Distinguish source, other executable and uncertain bindings. Require the changes in the original site counters to reconcile individually.
* In the three newer parents observe the existing VariableCoverage run. The after columns repeat the same graph for these controls. Record whether each missing tree remains attached and whether the same span survives. Check template directory, span and directive separately. The directive flag is a single-line text heuristic. Keep all sites in the denominator.
* Compare shortest positive distances over calls in both directions and over receiver data edges for every method, keeping gains and losses. Join direct edits only after saving the graph and site tables. Verify the old call distance capped at 24 against the published witness and the uncapped data distance against the earlier audit. A new path would still require an execution check and a ranking test.

From the atlas directory run `prove atlas/sites77.t`. In the cloud, use the same parent mirrors, roots, pinned JDK and Python as the original waves. Set ATLAS to this directory, RUN to an unused scratch directory, W to the lab root for that wave, PARSER77 to the fourteenth parser-fix directory for Drill and OUT to a separate results directory. With ATLAS_INTAKE=ninth run `python -Bm whole.test_repair77 "$W"` for controls. For each of ninth, tenth, eleventh, twelfth and fourteenth set ATLAS_INTAKE accordingly and run `python -Bm whole.repair77 "$W" "$OUT"`. Repeat with fresh RUN and OUT, then compare every table byte for byte. Preserve input and visitor failures separately.
