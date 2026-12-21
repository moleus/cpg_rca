# Which cohorts reuse the original archives?

**Two previously reported tests lose their claim of independence from the archives.** The original intake check compared each new report with the preceding Atlas ledger and the Apache peer catalogue. Neither ledger included the complete contents of the three supplied ZIPs. A successful replay of those checks could silently let a project back in. The published predictions and eligibility tables have been preserved.

[Reproduction code](atlas/archive_overlap.pl) · [Every cohort](results/archive-overlap.csv) · [All overlapping and primary reports](results/archive-cases.csv) · [Peer intersections](results/archive-peer.csv)

## Identities and sources

Both Atlas ZIPs have identical cases.csv and catalog.json payloads. We checked all 1,482 issue, project and parent triples against the catalog and all 1,018 [reconstructions](results/reconstruction.csv) against those triples. The log-order screen contains the same 1,482 issue and project pairs. Its 13 strict and 81 supplemental rows include four identical Hive pairs in both tables. We retain even the empty strict outcomes. The union contains 1,572 issue identities in 27 repositories.

The [peer catalogue](peer-ledger.md) has 660 of the keys and 659 exact repository, issue, parent and fix matches to this union. Its casebook projection has 382 matching keys and supplies no revisions. The peer catalogue is itself only a partial screen for these archives. The Kafka training input has ten exact matches in the supplemental slice. All 240 Kafka rows have a known project. These rows remain training data.

## Historical comparisons

| Intake and fixed score | Pairs | In an archived project | Exact pairs | Difficult in an archived project | Exact difficult pairs | Original hits | After excluding entire projects |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [12 joint](whole/results/twelfth/residual.csv) | 178 | 68 | 11 | 4 | 2 | 7/26 | 7/22 |
| [14 checked, all roots](whole/results/fourteenth/site-cases.csv) | 466 | 297 | 90 | 70 | 49 | 23/79 | 6/9 |
| [15 registered](whole/results/transfer/cases.csv) | 91 | 0 | 0 | 0 | 0 | 1/8 | 1/8 |
| [16 registered](whole/results/sixteenth/evaluation/cases.csv) | 27 | 0 | 0 | 0 | 0 | 1/3 | 1/3 |

Phoenix accounts for the repeats in intake 12. Drill contributes 24 exact difficult repeats, Pig 24 and PDFBox one in intake 14. Restricting exclusion to exact pairs would leave 12/30 in intake 14. The nine remaining after project exclusion are concentrated in four Maven repositories and Empire DB. They cannot establish generalization. The original filter still catches the cross-project message overlaps it was designed to check. The new comparison says nothing about whether an archived report was used to fit a particular model.

## Where the graph runs out of information

The [stage table by mechanism](results/archive-stages.csv) restricts the [240 already studied reports](results/failed-cases.csv) from intakes 9 through 15 to the 166 with no archive match. This retrospective sensitivity analysis uses the same primary mask and no reranking. We leave intake 16 separate.

* The first retrieval contains 530 of 729 edited methods. Full expansion maps all 729 and finds expressions for 723, with 1,784,718 total candidates.
* A positive value path reaches an edit in 54 reports at depth 24, and allowing receiver edges reaches 65. Removing the depth bound reaches 83. A hard path filter would retain an edit in just 61.
* Of the other 83 reports, 62 have only a mixed-direction connection at this depth, four reach a callee, one a caller and 16 lack even an unrestricted call connection. Mixed traversal can connect siblings and does not establish propagation. Twenty-five of the 83 are hits with the recovered error signals.
* Initialization hits 53. The [recovered error rule](failure-signals.md) hits 56. The most generous possible estimate for a rule that **only promotes path-reachable methods over that recovered ordering** is 108 of 166. Even crediting every reachable report leaves 58 misses without any witness. The target needs 133 hits. This bound applies only to that family of rules.
* For schema and conversion problems, 14 of 30 have a witness and eight are recovered hits. For validation and configuration, those counts are 12 and five of 22. For checkpoint and state changes they are five and five of 15. The nine uncertain attributions have two witnesses and zero hits. These are exploratory patch interpretations. No label enters the score.

## Reproduction and ongoing checks

The [intake check](atlas/check_inputs.pl) now fails on a project, issue or either revision occurring in any archive. Both roles of a Git object are checked. The identity index verifies the payload hashes before reading rows. The only replay exception is an explicit `--historical` with the exact published input digest for wave 12 or 14. Default runs must reject both, and replay must reproduce their earlier overlap files. Waves 15 and 16 must pass without an exception. The original overlap files measure message and production-blob reuse within the Atlas ledger. The ZIP identity index does not establish absence of textual duplicates, forks or shared dependencies.

Run from this directory. The first three comparisons and tests need only tracked files. Set W to the directory containing the [peer projections](peer-ledger.md#replay-the-audit) to exercise the additional peer comparison.

```sh
perl atlas/archive_overlap.pl | cmp - results/archive-overlap.csv &&
perl atlas/archive_overlap.pl cases | cmp - results/archive-cases.csv &&
perl atlas/archive_overlap.pl stages | cmp - results/archive-stages.csv &&
prove atlas/archive_overlap.t
ARCHIVE_INPUTS="$W" prove atlas/archive_overlap.t
```

The cases file reports ranks. The summary and stages files report counts. Empty cells indicate unavailable comparisons. The parent and fix columns count occurrences in either revision role. The exact column requires the same issue, project and both ordered revisions. The remaining columns exclude the union of all flags. Count retained edits separately from reports with at least one path.
