# Can evidence promote a zero-score method into the first ten?

This secondary experiment follows the [joint depth and shortlist audit](path-diagnosis.md) and [input channels](project-channels.md). It was designed on ninth and tenth. It does not change the [eleventh primary ranker](project-witness.md). No training, graph rebuilding, new repository code execution or new labels are required.

## Decision rule

Read the full paired method projection. Keep every initialized candidate, including nonproduction, ambiguous and unmatched prior rows. Only an unambiguous production declaration outside observed method roles in the all-roots view can receive a promotion. Empty prior scores count as zero. Each of three lists may supply its unique winner. With an exact tie for first place, that list abstains. Collapse duplicates without refilling. Move those winners ahead of the others and retain the prior ordering and pessimistic ties within both tiers. This changes at most three positions in the Top-10 set.

* Method and class lists require [all meaningful words](atlas/ReportChannels.pm) of the method name or file stem in the recognized logs, exception headers and stack frames. Each name must supply at least two distinct words. The query excludes the issue title and other prose. Prefer methods with both paths described below, then higher prior, then shorter exact-root traversal if both paths exist.
* The third list looks outside files with a matched logger or stack method. Require a positive value path without receiver links at unrestricted depth and a positive receiver path from logs or exact frame-line roots at the standard depth. Both traversals may start at the same logger or at different expressions. This is a conjunction of two existence checks. It does not certify one executable path. Prefer higher prior, shorter exact-root distance, then shorter unlimited value distance.
* Compare the two name lists alone, the third list alone and the joint selection. As a sensitivity check, put shorter exact-root distance and shorter value distance before the prior in the third list. Report both the resulting third list and the combined version. Keep every report, including absent evidence and ambiguous candidates.

For each report, check pool size, mapped labels and initialized rank against the frozen prior audit. The [selection function](atlas/RouteSlots.pm) receives only the rows and observed terms. The evaluation function separately receives edited declarations. Columns ending in _n and _correct count selected declarations and selected edited declarations. Count actual gains and losses from the ranks. A promotion can select an existing hit, and a wrong promotion can displace an existing hit.

## Replay

Run in the cloud on the [published paired projection](whole/ninth_replay.py) and the Jira caches verified against results/WAVE-pairs.csv. Keep the two development groups separate from the new group.

```sh
prove atlas/route_slots.t atlas/report_channels.t
perl atlas/project_channels.pl --rank "$W" ninth tenth > "$RUN/slots-development.csv" &&
perl atlas/project_channels.pl --rank "$W" eleventh > "$RUN/slots-eleventh.csv"
```

This protocol is a checkpoint. Only executed full rankings can provide results.
