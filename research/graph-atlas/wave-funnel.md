# Where project coverage and method recall diverge

[Reconciled counts](results/wave-funnel.csv) · [Full graph reruns](whole/ALTERNATIVES.md) · [Synapse tree audit](results/synapse-copies.csv)

Six intakes, 71 projects, 1,443 parent occurrences. We count a Java file once per parent and path. Each parent has its own graph and candidate list. The 232 difficult reports below use the previously registered primary groups across 43 projects. Their combined statistics describe the research corpus. Some of these projects helped select later scores.

## From complete trees to incomplete calls

The tree manifests contain **1,609,916 regular Java paths**. All were parsed. The 652 module descriptors go through a separate parsing pass and contribute no call coordinates. The other 1,609,264 units supply **93,817,393** explicit calls and constructions. Each manifest digest matches between the tree inventory, the coordinate export and both graph runs. The graph builder checks the set of parsed paths against the inputs. No paths are sampled by size or relevance.

| Step | All reports | Difficult group |
|---|---:|---:|
| Parsed Java files | 1,609,916 | 297,026 |
| Method declarations | 16,743,666 | 3,112,864 |
| Methods with bindings | 16,384,102 | 3,055,944 |
| Call sites with an in-graph target | 42,555,203 | 7,572,722 |
| Other executable target | 26,155,954 | 4,205,135 |
| Uncertain target | 24,707,709 | 4,231,181 |
| Unvisited call site | 398,527 | 59,172 |
| Bound variable accesses | 122,105,701 | 20,929,623 |
| Unbound variable accesses | 3,334,129 | 609,449 |

These are the archived graph versions for each intake. [The initializer repair](whole/COVERAGE.md) first enters these intakes at 13. It was independently tested across the original 271 parents. Earlier intakes retain their original visitors for comparison. Missing selector coordinates and unvisited sites are separate attributes and can overlap. Parsing includes compiler error recovery. In particular, [Drill templates](drill-templates.md) contain template syntax. A successful manifest check does not imply complete bindings or an executable build.

## Why the number of paths is a poor pruning rule

| Stage on the 232 reports | Edited methods | Reports with at least one |
|---|---:|---:|
| Earlier retrieval | 659 | 201 |
| Unambiguous declarations | 1,029 | 232 |
| With an indexed expression | 1,021 | 232 |
| Full candidate pool | 1,029 | 232 |
| Value path through 24 edges | 128 | 78 |
| With receivers through 24 edges | 191 | 98 |
| With receivers at any depth | 385 | 131 |
| Earlier retrieval intersected with bounded receiver paths | 153 | 86 |

The full lists contain 3,112,923 entries including 59 unmatched prior keys. Retain them for comparison. The graph rows above are alternative diagnostics, all on the same reports. Use every observed anchor for the reachability counts. Requiring a positive path after retrieval gives 41 hits in ten, compared with 68 for the initialized full lists. The supplied-value bonus gives 67. The [unrestricted call-compatible search](whole/ALTERNATIVES.md) gives 65. All are below the 186 hits required across 232.

## Synapse needs separate source identities

Of 398,527 unvisited sites, **371,138** belong to 32 Synapse reports. The compiler records 521,606 method declarations and binds 242,940 in these trees. A diagnostic compares paths under `scratch/` with all paths outside it, using the suffix from `org/apache/synapse/` through the Java filename. The suffix is a path clue. It does not prove a shared Java symbol or identify a build module.

Across 87,841 Java file occurrences there are 60,564 under scratch. Among these, 33,319 have a matching suffix outside scratch. For 9,239 there is an exact Git blob match at that suffix. For another 24,080 all matching suffixes have different contents. Both categories occur in all 32 parents. The separate count 11,707 measures equal contents at any path outside scratch. It overlaps the other counts.

In [SYNAPSE-1015](whole/ALTERNATIVES.md#what-can-be-recovered-from-stack-text) the exact site at line 114 exists in two copies of SequenceMediator.java, both blob `05480b983b24efac8ba61e2839e797328ac85702`. Only one has a graph node for that call. Other versions of the same filename in the tree have different blob IDs. Collapsing candidates by suffix could conflate those versions. Keep every file and preserve path identity. These counts locate a concentration of failures. To attribute the misses to compilation scope requires a paired replay with isolated source roots, keeping the combined inventory constant. No rank or edge is changed here.

## Replay

The first command cross-checks the historical manifests, coordinates, methods, immutable graph identifiers, both views, primary reruns and report grades. The second uses a local bare Synapse Git mirror containing the pinned parents. It reads trees without fetching blobs and rejects a different manifest.

```sh
perl atlas/wave_funnel.pl > "$W/wave-funnel.csv" &&
cmp results/wave-funnel.csv "$W/wave-funnel.csv" &&
perl atlas/synapse_copies.pl "$W/eleventh/synapse.git" > "$W/synapse-copies.csv" &&
cmp results/synapse-copies.csv "$W/synapse-copies.csv"
```

## Paired source-root check

The paired [driver](atlas/source_roots.py) reads all 32 Synapse manifests twice per compiler. The joined view compiles everything together. The split view keeps all paths under their original names, indexing the main tree, each scratch project and each version under scratch/asankha separately. It supplies the same observations to each group. This partition is a test of binding sensitivity. It can disconnect a real cross-project reference or resolve an ambiguous frame in several different copies. Keep the joined graph and measure both gains and losses before considering any change to ranking.

Require the same file-level declaration and invocation counts, the same method identities including multiplicities and the same observation hashes. Match only unique method keys across compiler runs. Read edited coordinates after constructing both views. The legacy joined run must match the archived graph digest, totals and edited-method reach. The coverage compiler tests the initializer change independently of the directory split. No method numbers are shared between the graphs.

Use the eleventh inputs, prior targets and cached observations. Supply the original compiler directory and the separate coverage build described in [COVERAGE](whole/COVERAGE.md). From graph-atlas run

```sh
python3 -Bm unittest atlas.test_source_roots
export ATLAS_INTAKE=eleventh
WHOLE_CLASSES="$LEGACY" python3 -Bm atlas.source_roots "$W" legacy whole/results/source-roots
WHOLE_CLASSES="$COVERAGE" python3 -Bm atlas.source_roots "$W" coverage whole/results/source-roots
```
