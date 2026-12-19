# Independent replay of the tenth prospect

The [protocol](../tenth-project.md) in 069ea99 specifies testing the receiver distance increment against initialization. This differs from the primary rule in the [ninth replay](NINTH.md). The historical model and method ranking code are held fixed. Only the repeated, comprehensive all-source benchmark evaluates that question on these 11 new projects. Falcon contributes 93 inputs. Report the full schedule as well as a diagnostic after excluding Falcon. These are fresh reports relative to the Atlas ledger, not guaranteed independent production incidents.

All 180 archived Jira field hashes matched the pins. Each of the 11 bare repositories contained its pinned revision. DataFu contributes zero linked pairs and has no graph run. Execute the peer protocol, including the independent gate verification. For each pass all pre-fix Git blobs ending in .java are checked, including test and checked-in generated files. The collection procedure avoids repository builds and annotation processing. The suffix selected by ATLAS_INTAKE separates cloud outputs for this intake. Omit that variable for ninth commands.

## Additional diagnostics

In whole use the following commands after exporting the peer audit CSVs and tenth-gate.csv to results/tenth. Git histories are only needed for the frame matching and old-side edit extraction steps. Static reachability, ranking and agreement with *where* the patch changed the code are separate endpoints. Neither the patch nor the chronology comparison is passed to the ranker.

```sh
python3 -B ninth_replay.py --tenth --extract "$W"
python3 -B versions.py "$W" --tenth
python3 -B alignment_stats.py --tenth
python3 -B line_audit.py --tenth --work "$W"
python3 -B prospective_stats.py --tenth
```

For offline work, omit versions.py and all arguments involving W. The prospective statistics check re-counts all gate summaries, checks a common candidate baseline for both views and compares paired changes by project. It includes a row for each of the 11 repositories even when it has zero eligible hard cases. Confidence ranges and sign flip diagnostics have the same limits as [the earlier analysis](INFERENCE.md). File labels and earlier versions are proxies for localization and release identity.

## Frame alignment before reading full-graph outcomes

[Source identities](results/tenth/alignment.csv) · [Per-report counts](results/tenth/alignment-frames.csv) · [Frame and method comparisons](results/tenth/alignment-records.csv) · [Summary](results/tenth/alignment-summary.csv) · [Project uncertainty](results/tenth/alignment-contrasts.csv)

All 180 original Git parents and first-parent comparison revisions passed the chronology check. Before graph scoring, 126 reports have at least one matched logger method, 107 have a matched stack method and 120 have at least one normalized frame triple. These counts can overlap. The original methods and frame projections contain no duplicates within each list.

Across 3,154 distinct triples counted per report, 2,015 have no corresponding Java file stem in the parent tree. The earlier proxy has 944 unique frame matches against 904 for the pre-fix parent. Both provide at least one unique match in the same 106 reports. Of the 901 triples unique in both, 64 map to different line bytes across 23 reports. The unchanged method and line content rule gives 67 relocations in 21 reports. Of these, 14 had fallen outside the matching spans and 53 still gave an apparently unique but textually different location. These 53 are concentrated in 17 reports. The actual release is unknown. This repeats the ninth alignment risk in other projects and does not prove which revision ran.

## Frozen comparison

[Per-report ranks](results/tenth/prior-audit.csv) · [Uncapped roots](results/tenth/all-audit.csv) · [Builds](results/tenth/graphs.csv) · [Gate](results/tenth/tenth-gate.csv) · [Project counts](results/tenth/prospective-overview.csv) · [Paired uncertainty](results/tenth/prospective-comparisons.csv) · [Patch lines](results/tenth/edit-summary.csv)

All 180 pairs were built in both views. The 200 historical prior controls matched. In 167,894 Git Java entries the compiler recorded 1,677,003 methods, 40,473,491 value nodes and 55,848,466 expression edges. The two graph profiles agree on the source manifest and the graph digest for each issue. All 731 available method labels map, covering 171 reports. Nine without labels stay in the intake. Of 11,376,614 invocation sites, 3,387,520 have uncertain targets and 3,705 are unvisited. See [the full ledger](INVENTORY.md) for what these counts can establish.

| Group | Reports | Initialized | Distance | Gains | Losses | Route | Uncapped depth | Hard filter |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Primary |41|12|11|0|1|17|27|6|
| Remove repeated evidence |40|12|11|0|1|16|26|6|
| Outside frame files |37|11|10|0|1|14|24|5|
| Primary excluding Falcon |22|9|9|0|0|9|12|4|
| Whole intake |180|42|42|1|1|107|119|20|

The primary loss is FALCON-829 at 10 to 11. No target is reachable in the standard receiver search. APEXCORE-703 moves from 11 to 10 only in the full intake. The primary change is −2.44 percentage points. The report and project sign tests both give p = 1. The bootstrap range ends at zero with only one nonzero project. These data do not establish improvement or equivalence. The combined transfer rule gives 10 of 41. Removing the root cap leaves the main 11 unchanged. The tables expose file and method resolution separately from lines and hits.

A 24-edge traversal reaches an edit method in 17 primary reports. Looking across all reached expressions, 11 reports have a start line also deleted or replaced on the old side. Restricting to the shortest distance leaves six. Thirteen contain at least one purely inserted edit, which cannot have a deleted source line. A file, method, or line overlap gives no guarantee of a causal path.

Even if we could keep every existing hit and convert every reachable miss into a hit, we could score at most 23/41 at 24 edges or 32/41 with unlimited depth. The required 33/41 exceeds both. This limit assumes the same roots, graph and candidates, no additional ranking changes for unreachable methods, and the original labels. It does not bound other algorithms.

## Pre-report repository history

[Method](../project-history.md) · [180 verified rows](results/tenth/tenth-history.csv) · [Paired checks](results/tenth/history-summary.csv)

The separate pre-report history control preserved all pool sizes, mapped counts and initial ranks. On the primary 41, the combined history rule trades one gain for one loss and retains 12. Outside Falcon it remains at nine of 22. In the full intake it gives 47 instead of 42 with seven gains and two losses. Positive net changes come from only two projects (project sign p = 0.5). The recent-edit feature on its own produces exactly the same Top-10 decisions on all 180. Joint change history on its own gives 42. There is no demonstrated gain from the co-change term here.

Use the last command in the [cloud protocol](../tenth-project.md) with the output directed to whole/results/tenth/tenth-history.csv. Run python3 -B history_check.py in whole to recheck the separate history summary offline.
