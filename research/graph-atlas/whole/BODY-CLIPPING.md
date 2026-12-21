# How much does missing observation text change the rank?

The [policy lock](TRANSFER.md) predates this sensitivity analysis. We held the 79 known reports, all 1,417,292 candidates, the original roots, graph scores, prior and 153-report fits fixed. We removed text **only from the additional source vocabulary model**. This isolates an incremental contribution. The original prior and graph can still contain stack and logging information, even in the empty condition. No intervention recovers the full application stream.

[Every rank and score digest](results/body-clipping/cases.csv) · [Changes at ten](results/body-clipping/changes.csv) · [All three models and paired tests](results/body-clipping/summary.csv) · [Separate analysis of observation loss before root extraction](FOURTEENTH-QUALITY.md)

## Available evidence and controlled loss

The quotations supply 518 recognized log records in 79 reports, 97 exception headers in 40 and 1,640 frame occurrences in 45. There are 38 reports with both headers and frames, two with headers only, seven with frames only and 32 with neither. This body parser accepts headers without a nonempty message. The [direct throw study](THROW-SITES.md) has only 36 eligible reports here because it requires a message digest. The four additional descriptions have one header each with no message after parsing. They are PDFBOX-2214 (EmptyStackException) and MCHECKSTYLE-205, SCM-441 and PDFBOX-1595 (NullPointerException).

Frames yielded 430 unambiguous source points in 42 reports. Keeping just the first recognized frame per description left 18 points in 18 reports. This removes every point in 24 of the 42 reports. One of the 42 has no positive point score even with all available frames. Neither a source point nor a frame occurrence identifies a distinct exception.

For each mask we reconstructed the query including source lines and mutation terms. First means first in description order, with no assumption about chronology. Dropping frames also drops their derived source points. Dropping headers leaves frames. The first two truncations retain all other channels. The following counts are paired against the available text for each model.

| Body input | Reports with changed features | Body boundary Top 10 | Fusion Top 10 | Fusion gains / losses | Fusion better / worse rank | Fusion Top 1 |
|---|---:|---:|---:|---:|---:|---:|
| All available | 0 | 24 | 25 | — | — | 8 |
| First log | 62 | 25 | 25 | 0 / 0 | 22 / 20 | 7 |
| First frame | 45 | 25 | 25 | 1 / 1 | 17 / 21 | 7 |
| No frames | 45 | 26 | 26 | 1 / 0 | 13 / 22 | 8 |
| No headers | 39 | 22 | 24 | 0 / 1 | 15 / 21 | 7 |
| Logs only | 47 | 22 | 24 | 0 / 1 | 10 / 31 | 7 |
| One log only | 74 | 22 | 24 | 0 / 1 | 23 / 36 | 6 |
| No logs | 79 | 24 | 24 | 0 / 1 | 24 / 29 | 8 |
| Empty | 79 | 22 | 24 | 1 / 2 | 23 / 39 | 7 |

**What cancels out?** With the first frame alone in the frame channel, DRILL-3245 falls from 10 to 13 and DRILL-4964 rises from 11 to 9. They cancel at ten. Without any frames DRILL-3245 moves to 9. Without headers it falls to 20. With no logs PIG-315 moves from 7 to 11. The latter report has seven recognized log lines and no recognized header or frame. Removing its logs removes the whole additional query.

Across eight projects, every two-sided project sign-flip p for fusion Top 10 equals 1. The empty condition loses two cases and gains one. These few discordant outcomes cannot establish equivalence or justify dropping stacks. The one-log-only condition reduces fusion MRR@30 from .1587 to .1472. A threshold count can hide many rank changes. Preselection for a mapped logger, repeated use of the same reports and synthetic truncation limit generalization. For example, an upstream loss can remove a report from consideration entirely, an effect this fixed-pool test deliberately excludes.

## Reproduction on wave fourteen only

Use the [body environment](BODY-SIGNAL.md#cloud-replay) from the atlas directory, an external CLIP_CACHE distinct from BODY_CACHE and the historical mirror root W. No later inputs or coefficients are read. The new cache stores arrays and counts without raw messages.

```sh
set -eu
: "${CLIP_CACHE:?}" "${BODY_CACHE:?}" "${W:?}"
export ATLAS_INTAKE=fourteenth RUN="$CLIP_CACHE/../run-fourteenth"
mkdir -p "$RUN"
python3 -Bm unittest atlas.test_body_clipping
python3 -Bm atlas.body_clipping "$W"
python3 -B whole/body_clipping_score.py "$CLIP_CACHE"
(cd whole && python3 -Bm unittest test_body_clipping_score)
```

All 79 unmasked feature matrices matched the original cache byte for byte. All 632 unmodified score digests and ranks matched the published development audit. Each mask was also compared with direct single-query projection on a fixture and on DRILL-3245, PIG-174 and SCM-216. The final test uses the repository alone to reconstruct case counts, paired changes and all 256 project sign assignments for each comparison. Ties use the last rank throughout. No candidate was removed or model refitted.
