# Fixed service-ranking protocol, 10 December 2026

This specification is written before reading the 60 RE3-OB evaluation labels.
It is a comparison of investigation priorities, not a proof of causal mechanisms.

## Inputs and split

- Use every available RE3 Online Boutique case in the pinned RCAEval manifest.
- Use equal 120-second windows before and after the provided boundary. The
  incident boundary is an oracle input. Incident detection time is not measured.
- Evaluate the injection window and a separate pre-injection control window
  from each recording. Controls do not prove that the system was fully healthy.
- Set calibration windows to [-720,-480) seconds from the injection, with a
  boundary at -600. Controls use [-480,-240), with a boundary at -360. Injection
  windows use [-120,+120). These three windows do not overlap.
- Use opaque case IDs. Keep source names, fault labels, absolute timestamps and
  source-file time bounds outside evidence packets. Keep the candidate universe
  fixed to all observed services plus productcatalogservice, which has no logs.
- There are repeated fault families. Report case counts and family counts. Use
  cluster bootstrap over fault families for interval estimates. Do not treat
  repeated log messages or multiple agent runs as independent incidents.

## Fixed baselines

The implementation is `src/online/service_ranking.py`. There is no fitting to
fault labels. UUIDs, email addresses, hex addresses and digits are normalized.
Error rows use a fixed keyword pattern. This is a deliberately simple baseline.

1. `error_count`: number of error-keyword rows after the boundary.
2. `error_rate_excess`: positive change in the error fraction with a Jeffreys
   half-count. The score is zero if either window has no rows.
3. `new_error_rate`: after-window fraction of error messages absent before the
   boundary. Require at least 20 baseline rows.
4. `volume_change`: absolute log ratio of row counts, with a one-count offset,
   divided by log(4) and capped at one. Require at least 20 rows in one window.
5. `text_jsd`: Jensen-Shannon divergence in bits between normalized message
   distributions. If one side is empty, the distribution score is zero and
   undefined status is explicit. Volume measures silence separately.
6. `text_change`: text_jsd + volume_change, with equal fixed weights.
7. `code_jsd`: the same divergence after grouping messages by their full set of
   static CALL candidates. Retain unmatched messages as text buckets.
8. `code_change`: code_jsd + volume_change. The primary paired code ablation is
   `text_change` versus `code_change`. It changes grouping only.

The error_count score counts after-window error-keyword rows. It is an absolute
count. The other scores measure change. No score is a root-cause probability.
Ambiguous matches are never reduced to an arbitrary single code site.

## Detection and ranking reports

Each method also receives a separate alarm rule. Let S be the largest service
score in the evaluation window. From the 30 calibration windows, compute
`tail = (1 + count(calibration_max >= S)) / (n + 1)`. Raise an alarm only if S>0
and tail<=0.05. This is an empirical reference, not a guaranteed p-value, because
recordings and fault families can be dependent. No evaluated control label is
used to select the threshold.

Report unconditional AC@1, AC@3 and MRR for injection windows. Equal scores must
be reported. Show expected metrics under uniform ordering inside a tie as well
as the deterministic display order. Sorted scores form disjoint tie groups.
Each group includes scores within 1e-12 of that group's maximum. Scores and
display order are unchanged. A full zero-score tie is no evidence.
Report alarm recall, control false-alarm rate, and ranking accuracy after the
alarm rule separately. Do not remove abstentions or failed runs from denominators.
If calibration is incomplete, report an unknown alarm state. Keep the expected
calibration count. Do not apply a threshold from the smaller successful subset.
For missing control alarms, report the unknown count and the possible range of
the full-cohort false-alarm rate. Report any completed-case rate separately.

## Agent comparison

Use the same selected messages, counts, candidate services and prompt in both
conditions. The code condition adds possible code sites and bounded local
source context. It does not assert an observed execution path. The current
source/runtime build correspondence is unknown and appears in both packets.
Use fresh agents without conversation history or label access. Save prompts,
input hashes, output text, completion status, wall time and input bytes. Agent
token counts are unavailable unless the runner supplies them; do not estimate
them as measured values. Fixed model identity and budget must be recorded.

RE2 resource/network cases, if run, are a separate transfer cohort. Do not retune
the methods on that cohort or combine its scores with the RE3 headline result.
