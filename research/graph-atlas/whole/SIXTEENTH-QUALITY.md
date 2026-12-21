# How much diagnostic evidence survives excerpting?

## Measurement plan

This is a secondary data quality experiment on all 27 linked reports. It does not change the [registered prediction](../sixteenth-inputs.md), the primary cohort or the score function. Collect the baseline with the established parser. Record page and link denominators, recognition, distinct frames, clipping at 2,000 characters, matched methods and available request context. No excerpt has a paired complete application stream here. Silence in Jira does not measure the loss rate of an exporter.

Repeat the line and frame controls used in [the previous audit](ROOT-RETENTION.md). Additionally measure what reaches the edited methods after matching. Compare the same reports with these perturbations of the available evidence.

* Keep one accepted log line and one recognized frame in report order.
* Restrict each accepted log line to 128 characters and keep the first five recognized frames. Recheck recognition before matching.
* Remove the stack matches alone, then remove the log matches alone.

Recompute log and stack method matches as needed. Keep the parent, full Java tree, candidate pool, old scores and separate raw position diagnostic fixed. Measure only graph endpoints based on method starts. Reuse an identical projection when the input methods coincide. Require equal source and graph identities. Keep zero-match and zero-edit reports, including reports with no reachable edit. Retain all misses. Report presence of either type of start and a positive path to any uniquely mapped edit via values, receiver or calls, with the original 24-step budget. Also compare the existing supplied bonus Top 10. Its unchanged prior can still carry information from the original observations. That comparison measures only the incremental graph effect and cannot establish the end-to-end effect of clipping.

For each endpoint count paired gains and losses and use a two-sided sign flip of the net change per repository. Show percentile intervals over 20,000 paired project resamples. Six clusters, one contributing more than half the reports, make those intervals exploratory. Show sensitivity excluding jclouds. No post-hoc subgroup is a replacement test for the primary ranking. Simulated information loss is only a stress test. The kept fragments can contain different requests, copied examples and frames from another release.

## Results on 27 public reports

[Plan before scoring](https://github.com/moleus/cpg_rca/commit/d61cd33f226553fd6f08028a3eb73e82fd3c2eac) · [Registered evaluation](SIXTEENTH.md) · [Recognition](results/sixteenth/observations.csv) · [Paired method counts](results/sixteenth/retention.csv) · [All 135 projections](results/sixteenth/excerpt/cases.csv) · [40 paired comparisons](results/sixteenth/excerpt/paired.csv)

The [fixed-bug query](../results/sixteenth-link.csv) found recognizable log records in 85 of 2,515 descriptions (3.38%). Filtering for a linked fix and an existing production Java modification leaves 27 reports. These are excerpts supplied by reporters. A report without accepted records may contain other useful material. There is no paired full production stream with which to estimate how much an exporter lost.

Across the 27 descriptions, 249 of 1,600 lines had a severity marker, and 185 lines passed recognition. Thirteen reports had just one accepted line. No accepted record exceeded 2,000 characters, so raising this limit changed no matches. Twenty reports had recognized frames, with 719 occurrences. Seven descriptions had stack elision markers. We matched a logging method in 11 reports and a stack method in 16, with both in eight and neither in eight. Explicit line positions, frame occurrences and matched methods differ. For instance, multiple frames can refer to the same method.

Thirteen reports had at least one [full date](../results/sixteenth-observations.csv). Two had [repeated opaque identifiers](../results/sixteenth-opaque.csv). Neither extraction produced a repeated time-linked identifier that could establish a request. The order used below is report order. Queues, delayed logging and concurrent requests can break the correspondence with execution order.

### What changes when records disappear

Each cell counts reports with at least one match, a positive path to at least one mapped edit, or a Top 10 hit. The final column concerns the historical supplied bonus with the original initial scores fixed. The complete-view row uses every available match. The remaining rows use the same parent and same issue. Of 108 variants, 46 needed a separate full graph projection and the other 62 reused identical inputs. The 54 main projections and these 46 additional projections were computed separately.

| Method starts retained | Any match | Value path | With receiver | Call path above zero | Supplied Top 10 |
|---|---:|---:|---:|---:|---:|
| All available | 19 | 12 | 13 | 5 | 5 |
| First log and frame | 12 | 7 | 7 | 5 | 5 |
| 128 characters and five frames | 17 | 9 | 9 | 8 | 5 |
| Logs alone | 11 | 6 | 6 | 7 | 5 |
| Stack alone | 16 | 9 | 10 | 5 | 5 |

Keeping just the first log and frame lost the last starting method in seven reports and gained none. Six of these losses were in jclouds. The change is −25.93 percentage points with a 95% project bootstrap interval from −40.91 to 0.00 and an exact project sign-flip p of 0.50. Allowing 128 characters and five frames reduced this loss to two reports. Removing all stack methods removed receiver paths in seven reports and added none (p = 0.25). Removing all logger methods removed three (p = 0.25). With six clusters the bootstrap and exact tests can disagree. These data give weak evidence about generalization. The earlier [557-report comparison](ROOT-RETENTION.md) also measured a substantial loss of matching under truncation.

Keeping the original initialization masks some consequences of clipping. Five individual supplied ranks changed with the first-record cut, five with the 128-character cut, five without stack matches and one without logging matches. No hit crossed the Top 10 threshold. In MARMOTTA-298, removing the stack loses the value path while keeping the supplied rank at three. The original model can already use the full observations. No end-to-end invariance follows from this control.

### Why fewer starts sometimes appear to help

This check was added after the unexpected increase from five to eight positive call paths. [Whole](Whole.java#L268-L297) starts breadth-first search at distance zero and only records a method path for a strictly positive shortest distance. A method that initially is a root can become a positive-distance method once that root disappears. We read the raw method role and call distance for every edit in every projection. [Per-report reconciliation](results/sixteenth/followup/calls.csv)

| Starts | Positive distance | Starts included | Reports newly positive from distance zero | Previously unreachable edits now positive |
|---|---:|---:|---:|---:|
| All | 5 | 15 | 0 | 0 |
| First log and frame | 5 | 9 | 3 | 0 |
| 128 characters and five frames | 8 | 13 | 3 | 0 |
| Logs alone | 7 | 11 | 3 | 0 |
| Stack alone | 5 | 12 | 2 | 0 |

All three apparent gains under the 128-character intervention were former starts in JCLOUDS-1294, MARMOTTA-410 and SHINDIG-1425. The first-record comparison shows equal positive counts with three gains and three losses. Including starts, coverage fell from 15 to nine reports. The registered metric remains unchanged.

### How reliable is the edit label?

This additional check uses [changed spans](results/sixteenth/followup/spans.csv), [declarations without bodies](results/sixteenth/followup/missing.csv) and [line contacts](results/sixteenth/followup/locations.csv). Labels and predictions were frozen before it ran.

* We reapplied the old-side hunk rule to the entire pre-fix declaration inventory for 62 modified production files. Of 335 hunks, 75 consisted of pure insertions. In all, 235 overlap a declaration under the mapper's convention, 221 overlap a registered edit key. The 117 registered keys all touch hunks. The additional 11 declarations all lack a method body according to Tree-sitter. The historical method extractor skips these declarations.
* Of the six reports without a key, three have affected bodyless declarations (JCLOUDS-1185, JCLOUDS-1643 and JCLOUDS-678). For the others (JCLOUDS-1259, JCLOUDS-78 and MARMOTTA-668) no hunk overlapped a pre-fix method under this convention. The remaining two extra declarations belong to JCLOUDS-1041, which already has one key. No report was relabelled.
* With every available start, the retained value witness reaches 18 edited methods, and its first point coincides with a changed old line in one. With receiver edges it reaches 21, of which 16 have removed or replaced lines, and the witness touches such a line in two. Five starts are beside an insertion. Proximity to an insertion and overlap with a changed old line are separate checks. One retained witness per method cannot rule out other paths.
* In the only registered hit, MARMOTTA-298, the three-step path starts on line 66 next to an insertion. The [independent source review](../sixteenth-review.md) shows that the path follows a different field from the one whose missing assignment was fixed. A correct method rank is insufficient evidence of the causal value.

## Recheck

After the [main reproduction](SIXTEENTH.md#how-to-reproduce), with the original graph streams and the typed method caches available, run the following from the atlas directory. The working directory for additional streams must be separate from the main output. The cloud run used three disjoint lanes. A single lane produces the same projections.

```sh
for repo in freemarker jclouds marmotta portals-pluto shindig velocity-engine
do
  python3 -Bm atlas.sixteenth_excerpt "$W" "$repo"
done
python3 -Bm atlas.sixteenth_stress "$W" "$RUN/extra" 0 1
python3 -Bm atlas.sixteenth_loss "$W" "$RUN/extra" "$RUN/excerpt"
diff -r "$T/excerpt" "$RUN/excerpt"
python3 -B whole/sixteenth_followup.py "$W" "$RUN/extra" "$RUN/followup"
diff -r "$T/followup" "$RUN/followup"
(cd whole && python3 -Bm unittest test_sixteenth_quality)
```
