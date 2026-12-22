# Reachability, source order and observation quality

The [replay](../reach52.md) keeps 217 reports, 660 mapped edits, 47 repositories, the full candidate tail and worst ties. We sealed the rank vectors before matching the edit IDs. These panels were already explored. Registered is the existing ranking and is not a text-only baseline. The comparison tests how to use reachability **on top of** that ranking.

## What was available to the graph?

The observations are [lines extracted from issue descriptions](../atlas/project_observations.pl), plus stack evidence. We have no complete, request-linked recording of those same runs. A missing root can reflect selection, parsing, version mismatch or matching failure. Nothing here measures a percentage of the runtime stream lost by an exporter.

Of 2,703 accepted lines, 1,959 remain when exact duplicates are removed within each report. 86 reports have just one line, 60 have a recognized full date. In the fixed [keyed identifier check](../atlas/LogEvidence.pm), no report has a repeated explicit request or thread ID on distinct lines. This test does not cover every logging format. A timestamp alone cannot establish one request.

| Recognized root calls | Reports | Accepted lines | Reports reaching an edit | 95% Wilson interval | Edits reached | Registered → promoted → required hits |
|---|---:|---:|---:|---:|---:|---:|
| Neither | 79 | 361 | 0 | 0–4.6% | 0/211 | 41 → 41 → 0 |
| Log only | 45 | 997 | 27 | 45.5–73.0% | 49/105 | 9 → 17 → 15 |
| Frame only | 52 | 259 | 43 | 70.3–90.6% | 70/166 | 18 → 24 → 24 |
| Both | 41 | 1,086 | 37 | 77.5–96.1% | 96/178 | 13 → 11 → 11 |
| Total | 217 | 2,703 | 107 | 42.7–55.9% | 215/660 | 81 → 93 → 50 |

Here a path means a positive unrestricted data distance. With zero roots a path is structurally impossible. The intervals describe report counts under an independent-report model and ignore project clustering. The channels describe **usable graph inputs**, not all text present in the report. Graph call counts are static. A stack key can admit many calls inside its method. Coverage of edits and ranking accuracy can move in opposite directions, as in the last channel. One accepted line gives a path in 41/86 reports (47.7%), several lines in 66/131 (50.4%). Comparing different reports cannot isolate the effect of truncating the same incident. See [quality by panel](results/reach52/quality.csv) and [per-report evidence](results/reach52/channels.csv).

## Rank comparisons

Each entry gives Top-10 reports, with gains and losses against registered. Promotion retains the unreached tail. Requirement discards it. A rank of zero in the required group means no eligible edit.

| Rule | 20 (39) | 21 (178) | Combined (217) |
|---|---:|---:|---:|
| Registered | 13 | 68 | 81 |
| Distant | 9 +0 −4 | 58 +1 −11 | 67 +1 −15 |
| Promote mixed call | 13 +0 −0 | 64 +1 −5 | 77 +1 −5 |
| Require mixed call | 8 +0 −5 | 27 +1 −42 | 35 +1 −47 |
| Promote data | 11 +0 −2 | 82 +22 −8 | 93 +22 −10 |
| Require data | 5 +0 −8 | 45 +22 −45 | 50 +22 −53 |
| Promote data through 24 | 12 +1 −2 | 80 +21 −9 | 92 +22 −11 |
| Require data through 24 | 6 +1 −8 | 43 +21 −46 | 49 +22 −54 |
| Depth and rarity | 11 +0 −2 | 81 +22 −9 | 92 +22 −11 |
| Shift depth | 8 +0 −5 | 50 +0 −18 | 58 +0 −23 |
| Near discount | 13 +0 −0 | 70 +3 −1 | 83 +3 −1 |
| Remote discount | 13 +0 −0 | 69 +2 −1 | 82 +2 −1 |
| Shift remote | 13 +0 −0 | 68 +0 −0 | 81 +0 −0 |

The 43 extra losses from requiring a data path include 41 without roots and two with roots. All 22 gains under promotion come from panel 21. Across both panels the paired exact two-sided sign test gives p = 0.05010. Flipping the net difference of each repository together gives p = 0.08861 (11 positive, six negative, 30 tied). The latter assumes independent, sign-symmetric project differences. The tests are descriptive, unadjusted across the inspected variants. Panel 20 moves in the opposite direction. Shift controls do not establish an independent improvement.

**Difficult panel.** In panel 20 all orders hit only HAWQ-1215, missing GUACAMOLE-942 and GUACAMOLE-944 (1/3). In panel 21 registered hits SENTRY-169 and STRATOS-362 (2/5). Promoting or requiring call, full data or short data, and the rarity score all lose SENTRY-169 (1/5). Its best registered rank 1 becomes 14 on data promotion and it has no reached edit. The depth shift loses both hits. Other variants preserve both. No gain for SENTRY-1265, STRATOS-849 or STRATOS-956. [Per-report ranks](results/reach52/reports.csv)

**Dependence on variable edges.** For each gain, take all newly successful edits in that report. For a loss, take the previously successful edits. Four of 26 successful edit IDs in the 22 data-promotion gains lose their last path in the separate variable-edge ablation. Each was its report's only successful edit. These are ARCHETYPE-351 903 (58→9), ARCHETYPE-509 944 (23→6), DOXIA-537 2017 (16→3) and STRATOS-1647 4408 (15→9). None of the 13 previously successful IDs across the ten losses has this flag. Requiring the path keeps the four and loses 81 previously successful IDs across 53 reports, zero flagged. Under short promotion three gains and one loss carry the flag, under rarity four gains and one loss. That loss is SENTRY-1929 10519 (10→14 or 11). The flag measures reachability only. It cannot attribute a rank change to an individual variable. [All changed reports](results/reach52/changes.csv) · [Paired counts and controls](results/reach52/paired.csv)

## Source order

[Two THRIFT-517 orders](results/rotate53/THRIFT-517-runs.csv) used all 155 files and 1,377 methods, rotating 38 pairs. Binding rose for 238 previously unbound IDs and fell for 281 (1,139→1,096 bound). Positive data paths appeared for 14 methods and vanished for 20. Mixed call paths appeared for 152 and vanished for 193.

The four Java ME frame IDs 1205, 1220, 1226 and 1340 all switch from unbound to bound. Only 1226 gains a data path (−1→1). The other three stay at depth 1. None gains a mixed call path. The other four frame IDs 226, 241, 247 and **838** lose their bindings. ID 247 loses data depth 1. The sole direct edit 838 stays at data depth 1 with no positive mixed call depth in both orders. It is itself a frame root. [Per-method histories](results/rotate53/THRIFT-517-methods.csv)

[All 15 MPLUGIN-452 orders](results/rotate53/MPLUGIN-452-runs.csv) use all 215 files and 1,169 methods, 14 groups and 64 rotating slots. Each has 1,003 bound methods and 1,403 source sites. All 166 previously unbound methods bind at least once, while 78 initially bound methods are unbound at least once. All positive path memberships and depths remain invariant. Both log roots 262 and 907, including the sole direct edit **262**, are always bound with data depth 1 and no positive mixed call depth. [Per-method histories](results/rotate53/MPLUGIN-452-methods.csv)

Every baseline graph and unbound set matched, with invariant method keys, occurrences and roles. No path combines edges from different source orders. The rotations do not reconstruct the build or select a correct profile.

## Verification

Run the [registered replay and rotations](../reach52.md), then `python3 -Bm whole.audit_reach52` from the graph-atlas root. [The audit](audit_reach52.py) checks outcomes against the published totals. For independent byte comparisons run `python3 -Bm whole.byte_replay50 reach52 --verify` and `python3 -Bm whole.byte_replay50 rotate53 verify ISSUE` in the corresponding stage with the graph-atlas root appended to PYTHONPATH. The twelve CSVs for the four WSDL exports, four original reachability tables, four supplementary checks and four rotation tables all matched fresh serializations. The original source tool and graphs are unchanged.
