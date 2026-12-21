# How much evidence reaches the three diagnostics?

## Supplementary plan

The first diagnostic runs have already started. This is a separate exploratory stress test of the frozen implementation. Keep the same three development cases and all 240 older reports, including misses. The old reports are already known. Do not select or refit rules. Use only the four permitted observation channels, in their original order within each channel. These are excerpts in Apache issue descriptions. No paired service-side logs exist here.

For each report run the same screen on all available evidence and the following views.

* Drop frames, drop headers, drop extra exception continuations, or drop accepted logs, separately.
* Keep accepted log records alone.
* Remove line positions from frames.
* Keep only the first entry in each of the four channels.
* Keep the first five frames and truncate each log, header and extra string at 128 characters.

Count channel sizes, reports passing each screen, reports with production marks and the effect on the union of marks. Reuse an existing compiler projection only for identical rule inputs in the same report. If the screen fires with different inputs, analyze the whole snapshot again. If a necessary input is absent and no screen fires, keep the full original ranking. If compiler processing fails, distinguish this from an absent screen and retain the case. Reuse the fourteenth intake parser repair only where the historical parser census records the scanner assertion.

Hold the existing base vector fixed to isolate the incremental contribution of these three rules. Previous features may still reflect the original observation. The primary endpoint for this supplement is the **screen** on the older reports. For each view count paired gains and losses and report a two-sided exact sign flip of the net change within each repository. Report unadjusted and Holm-adjusted p across the eight contrasts. These quantify sensitivity to specific deletions with a project exchangeability assumption. They do not measure naturally missing events, estimate the loss rate of a collector, or establish that a log, header and frame are from the same request. The three examples are descriptive only.

## What was observed

[Stress plan](https://github.com/moleus/cpg_rca/commit/6650b0a03ade2236f33fb24419328f7bf6e95e78) · [Frozen diagnostics](DIAGNOSTIC-RULES.md) · [Channels in 240 reports](results/diagnostic-rules/quality/transfer-channels.csv) · [Additional symptom counts](results/diagnostic-rules/quality/funnel.csv)

The reporting and collection process matters at three different points.

1. An application can emit an event and a collector can drop or truncate it. Neither side of this comparison is captured as a pair here. The data cannot tell us the fraction lost during export.
2. A reporter can include only part of the evidence in an issue. The observed excerpt may combine multiple requests. It is the most extensive observation available in this experiment.
3. Recognition and ranking can discard material that is already in that excerpt. We can directly vary this last stage. A significant change in a rule's input requirements does not measure a gain in ranking accuracy.

These 240 older reports were selected for a localization task that required recognized logs. All 240 have accepted messages **by design**. They contain 2,475 accepted lines, 261 exception headers, 4,288 frames and 14 extra strings in the frozen recovery channel. Seventy have a single accepted line. The median is three lines. Headers are absent in 116 and recognized frames in 108. The absence counts cannot be extrapolated to all production incidents.

### Which evidence is actually missing?

The [additional count](../atlas/diagnostic_funnel.py) was added after the stress plan. It uses the frozen patterns and counts only. Conditions can overlap and need not concern the same request.

* All 25 reports with a recognized null pointer exception also contain a positioned frame. Missing **all** positioned frames cannot explain the absence of a constructor mark in these 25. Three had no matching member selection. Fifteen had an eligible field read. Most of the candidate reads already had an initializer or write. The particular throwing frame, receiver and runtime field value could still be missing.
* Eleven reports contain a type conflict phrase. Ten have a qualified class on the same line. No eligible dynamic literal matched in those ten trees. Possibilities include a library message outside the repository, a different revision or formatting, or absence of that particular defect mechanism. This comparison cannot separate these explanations.
* Nine reports contain the database error indicator. None names a clause in the syntax required by the rule. The SQL producer stage has no evidence to evaluate on these reports. A database failure may also have no relation to a query clause at all.

### Paired loss of rule inputs

[All paired views](results/diagnostic-rules/quality/transfer.csv) · [Exact counts and tests](results/diagnostic-rules/quality/transfer-summary.csv)

| Observations supplied | Pass screen / 240 | Lost | Repositories with a net change | Two-sided p | Holm p |
|---|---:|---:|---:|---:|---:|
| All available | 35 | 0 | 0 | — | — |
| Remove frames | 10 | 25 | 17 | 0.0000153 | 0.000107 |
| Remove exception headers | 13 | 22 | 13 | 0.000244 | 0.00122 |
| Remove extra strings | 34 | 1 | 1 | 1 | 1 |
| Remove accepted logs | 25 | 10 | 4 | 0.125 | 0.375 |
| Accepted logs only | 8 | 27 | 18 | 0.00000763 | 0.0000610 |
| Remove frame line numbers | 10 | 25 | 17 | 0.0000153 | 0.000107 |
| First item per channel | 25 | 10 | 5 | 0.0625 | 0.25 |
| 128 characters and first five frames | 25 | 10 | 4 | 0.125 | 0.375 |

No view gained a positive screen. Keeping only severity-filtered records lost 27/35 potential inputs (77.1%, or 11.25 percentage points over 240). The effect of dropping frame positions follows directly from the definition of the null pointer screen. The exact test describes how broadly the observed effects occur across repositories. It assumes independent sign reversals of project totals. The eight comparisons include correlated changes and the adjustment is over this family only. These observations are selected, the views are artificial, and the historical data are already familiar.

### Did reducing the input alter the final ranking?

Each of the nine views retained all 240 reports. Of the 2,160 report/view combinations, 1,975 required no compiler screen follow-up, 144 used identical inputs within the same report, and 41 needed a new compiler pass. Those additional passes read 51,447 Java paths and visited 520,331 declarations, counting repetitions. All completed. **The union received zero marks and remained at 72/240 Top 10 in every view.** The rules made no changes on the available reports, so this test has no observed ranking gain to remove. The significant screen differences alone cannot explain the earlier graph results.

### What changes in the three motivating reports?

[Channels](results/diagnostic-rules/quality/development-channels.csv) · [Per-report checks](results/diagnostic-rules/quality/development.csv) · [Counts](results/diagnostic-rules/quality/development-summary.csv)

| Report | Available rank | Logs only | Without logs | Without headers | Without positions | First per channel | 128 characters and five frames |
|---|---:|---:|---:|---:|---:|---:|---:|
| FREEMARKER-42 | 1 | 1 | 3,446 | 1 | 1 | 1 | 3,446 |
| MARMOTTA-298 | 1 | 8 | 1 | 8 | 8 | 1 | 1 |
| MARMOTTA-657 | 1 | 26 | 1 | 26 | 1 | 1 | 1 |

Two additional full passes on this set visited 19,134 declarations across 2,382 Java paths. Only the first case needed the single accepted log, which had 202 characters and no frames. The 128-character view lost the trigger, even though the beginning of the line remained. In the second case the exception header and the source position mattered. In the third case the database diagnostic was in a header. Keeping each channel's first item happened to suffice in these three cases. No rule was selected based on these perturbations. All ranks are conditional on leaving the original score intact.

### Relation to the other experiments

* The [service study](SERVICE-QUALITY.md) uses controlled application runs. There were 11 stack-marked records before and 2,695 after injection over the 30 RE3-OB runs. These are counts of records, not unique exceptions. Replacing the continuation of every marked message by one standard frame preserved all scores. The earlier service selector used the marker and the first line. A lightweight RPC vocabulary matched the scope target ranks in all six text conditions. Scope's 0.900 MRR does not isolate a contribution from graph structure.
* The [Jira study](JIRA-QUALITY.md) measures retrieval of a modified **file**. On the same 2,060 reports, returning frame and exception text changed BM25 from 1,197 to 1,519 Top 10 hits, +375 and −53 over eight projects. With that text the caller hint scored 1,529 and the logger hint 1,531. This comparison illustrates how much the control already knows.
* The [27-report stress test](SIXTEENTH-QUALITY.md) reran graph projections with fewer starting methods. Retaining just the first log and first frame reduced reports with a positive receiver path from 13 to 7, with no change in the supplied fixed-prior Top 10. Finding a path and moving the edit into the Top 10 are different endpoints.

### Measuring actual loss

A follow-up needs a paired sample taken from the same run. Record an event sequence per emitter and process epoch before collection and at export, plus request ID where available. Retain redacted lengths, line and frame counts and a digest over the same redaction at both points. Separate missing events, intentional sampling, duplicated deliveries, multiline splitting, truncated fields and late arrivals after a fixed reconciliation window. Compare counts and replay both rankings within each incident with all candidates fixed. Aggregate uncertainty over services or independent fault scenarios, keeping repeated runs together. Without the upstream denominator, a silent service or an absent frame cannot be attributed to an exporter.

## Reproduction

Run after the [main source replay](DIAGNOSTIC-RULES.md#reproduction-from-the-atlas-directory) in the same shell from the atlas directory. The [collector](../atlas/diagnostic_stress.py) uses no labels. The [assessor](../atlas/diagnostic_verify.py) reads labels after reconstructing the previous scores. It checks full inventory identity before comparing each available projection and applying additional marks. The [statistical code](../atlas/diagnostic_quality.py) uses integer sign sums with multiplicities and exact rational probabilities before formatting.

```sh
set -eu
mkdir -p "$J/funnel" "$J/quality"
for wave in sixteenth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth
do
  export ATLAS_INTAKE="$wave"
  python3 -Bm atlas.diagnostic_stress "$W" "$J/stress"
  python3 -Bm atlas.diagnostic_funnel "$W" "$J/funnel"
done
python3 -Bm atlas.diagnostic_funnel report "$J/funnel"
cp "$J/funnel/funnel.csv" "$J/quality/"
python3 -Bm atlas.diagnostic_verify "$BODY_CACHE" "$J/stress" "$J/quality"
python3 -Bm atlas.diagnostic_quality "$J/quality"
diff -r whole/results/diagnostic-rules/quality "$J/quality"
```
