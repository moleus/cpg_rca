# Do surrounding messages help at the same line budget?

Protocol for a follow-up to [capture](CAPTURE.md) and [graph windows](WINDOWS.md). The earlier outcomes for these 395 reports are known. This is a retrospective test, with no weight changes or new benchmark. It uses only pinned descriptions and source template matches. It cannot identify a collector drop rate.

* Primary contrast on reports with recognized messages on both sides of the first ERROR or FATAL in description order. Use the same first error plus the immediately preceding recognized line versus the same first error plus the immediately following recognized line. Compare direct Top-10 edited-method hits at a budget of two lines each. Inspect the clocked subset separately. The clocked-window flag only guarantees a clock somewhere on each side and at the error.
* Check the first error alone, both neighbors with that error, and all recognized lines on the identical reports. Use the original template rank, with all prior rules for short messages, severity and ties. No stack frames or graph score enter these comparisons.
* For all multi-line descriptions compare the first, last and uniformly chosen single line against all available lines. For descriptions containing both an error and a lower level, compare a uniformly selected error line against a uniformly selected non-error line as well. Compute exact single-line expectations by enumerating the observed positions within each ticket. Weight each ticket equally. Intervene before matching and verify original ranks against the archived outputs.
* Revisit graph-entry ablations only where a line can actually be removed. Use the original primary 32 and 41 as distinct populations and give a pooled descriptive summary. Include the same 24-hop graph with stack roots fixed and the parallel series without stack roots. The original initializer remains fixed in both. Report whether any target is reached and whether any target is in the first ten. The primary subsets exclude direct logger hits by construction.
* Use paired differences, resampling whole projects for descriptive intervals and flipping whole project signs for the primary test. All contrasts are exploratory. Publish only numerical projections and code. Neither the order of printed entries in a ticket nor the presence of timestamps establishes a common request, a monotonic timeline or an unedited execution log.

## Results

[Per-report measurements](results/context-lines.csv) · [Template contrasts](results/context-direct.csv) · [Graph contrasts](results/context-graph.csv) · [Archived protocol](https://github.com/moleus/cpg_rca/blob/9e733946e9ce053e92bf941df4cabcc5d156a233/research/graph-atlas/whole/CONTEXT.md)

The original 3,783 recognized line positions and the ordered template matches for all 395 reports were recovered. There are 232 descriptions containing ERROR or FATAL, 98 with a following recognized line, and just 52 with a recognized line on each side of the first error. These 52 come from 12 projects. The table counts reports where an edited declaration matches one of the first ten logging methods. Line positions refer to the sequence of recognized messages in the description, with intervening prose, stack frames and unrecognized lines skipped.

| Same 52 reports | Hits |
|---|---:|
| First error alone |7|
| First error and preceding message |10|
| First error and following message |12|
| First error and both neighbors |15|
| All available messages |19|

The prespecified two-line comparison gains five and loses three when switching to the following message. The difference is +3.8 percentage points, 95% project bootstrap interval −6.7 to +13.0, exact two-sided project sign p = 0.6875. LENS-227, ODE-112 and BROOKLYN-79 benefit only from the preceding message. LENS-413, NUTCH-597, ZEPPELIN-1222, CHUKWA-563 and FALCON-1443 benefit only from the following message. Adding both neighbors to the error gains eight and loses zero across seven improving projects, +15.4 points, interval +8.7 to +26.7, unadjusted p = 0.015625. This second contrast increases the amount of input. It cannot isolate a special advantage of the position around the error.

## Additional control for window length

After seeing the preceding contrasts we enumerated all 1,291 contiguous triples of recognized messages in the same 52 reports. The first three give 13 hits and the last three give 11. Choosing one triple uniformly per report yields 13.50 expected hits. Centering on the first error yields 15, a difference of +2.9 points, interval −0.14 to +6.92. Excluding the six descriptions with exactly three messages gives 10.50 expected versus 12 out of 46. Requiring a clock pattern on the three selected lines leaves 42 reports, with 13.10 expected versus 14 centered. These data support preserving context. Evidence for a specific choice of three lines remains weak. The template matcher is invariant to reordering the same set of lines.

## Avoid mixing reports with different evidence

* Of the 395 reports, 183 offer just one recognized message. On the other 212, matching only the first gives 20 hits, the last gives 29 and a uniform single message gives 26.42 expected hits. Matching all observed lines gives 57. Compared with the uniform control the change is +14.4 points, interval +10.4 to +17.6.
* Of 232 containing an error, 97 have another severity as well. In these 97, error levels alone give 16 hits, all levels give 29, a gain of 13.4 points across seven improving projects with p = 0.015625. Choosing just one uniform error instead of one uniform non-error gives 12.17 versus 8.51 expected hits. The interval for that difference includes zero.
* In the 98 reports with a following message, stopping at the first error inclusive gives 16 hits. Retaining subsequent messages gives 26, with ten gains across six projects and p = 0.03125.

The uniform controls enumerate positions including repeats and average within report before summing. Decimal counts are expectations. Gain and loss count positive and negative changes of per-report hit probabilities. Project bootstrap intervals use 20,000 draws and describe sampling variability over the observed projects. We omit binary tests for fractional probabilities. All comparisons are exploratory, with no adjustment for multiple testing.

## Hard reports and the graph

The 73 hard reports exclude direct logger matches. These checks use the previously frozen [24-hop receiver search](WINDOWS.md) and change only graph entry points. Even the no-stack graph retains a frozen initializer that can use stack information. The two waves are shown separately in the CSV.

* Among the 44 hard reports with multiple messages, keeping all available messages instead of just the first increases coverage from 14 to 20 with stack roots, and from five to 13 without. Top-10 remains 14 and 13 respectively, with no paired changes.
* Of 73 hard reports, 36 have no recognized error at all. Filtering to error levels removes every log root in these 36. They account for eight of the nine fewer reports with a route to an edited method when keeping stack roots. The single Top-10 difference comes from FALCON-829, where discarding all messages moves the best edit from rank 11 to 10.
* Among the 37 with an error, coverage with stack roots is 14 from errors alone and 15 with all levels. Top-10 is 12 for both. In the 16 containing both an error and another severity, these numbers are six versus seven and six hits in both. Sparse reporting, a reporting format missed by the filter and genuine lack of logging can all produce a missing root.

A paired application journal and exported copy would be needed to estimate loss in the collection pipeline. A separate [trace and log comparison](https://github.com/moleus/cpg_rca/blob/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/quality/README.md) checks service activity in running systems.

## Reproduction

The first command checks the archived numerical projections offline. For source replay, start in graph-atlas with the existing capture cache W and a fresh scratch directory SCRATCH. Only the original parser and matcher run over Apache inputs.

```sh
(cd whole && python3 -Bm unittest test_context && python3 -B context_check.py)
export PYTHONPATH="$PWD:$PYTHONPATH"
for wave in ninth tenth
do
  mkdir -p "$SCRATCH/$wave"
  for repo in $(tail -n+2 "results/$wave-pairs.csv" | cut -d, -f2 | sort -u)
  do
    ATLAS_INTAKE="$wave" python3 -B whole/context_lines.py "$W" "$repo" "$SCRATCH/$wave/$repo.csv" || exit 1
  done
done
(cd whole && python3 -B context_check.py --scratch "$SCRATCH")
```
