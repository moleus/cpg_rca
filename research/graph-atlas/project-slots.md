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

## Paired results

The [development replay](whole/results/slots-development.csv) and [eleventh replay](whole/results/slots-eleventh.csv) reproduce all 118 initialized ranks, pool sizes and mapped label counts from the test-call experiment. All rows use worst ties. Outside means the broader frame files contain no edited method.

| Reports | Initial | Names | Paths | Nearest | Joint | Joint with nearest |
|---|---:|---:|---:|---:|---:|---:|
| Development, 73 | 23 | 22 | 23 | 22 | 22 | 21 |
| Outside, 63 | 20 | 19 | 20 | 19 | 19 | 18 |
| Eleventh, 45 | 11 | 12 | 11 | 11 | 12 | 12 |
| Outside, 37 | 8 | 9 | 8 | 8 | 9 | 9 |

The joint rule loses FALCON-829 from 10 to 11 and gains SUREFIRE-1800 from 23 to 2. Switching to nearest also loses ZEPPELIN-2988 from 9 to 11 on development. The gain is explained by names alone, which put SUREFIRE-1800 first. Its [pre-fix file](https://github.com/apache/maven-surefire/blob/501896cf3022ec7becdfda63b6269a2be654e663/maven-surefire-common/src/main/java/org/apache/maven/plugin/surefire/extensions/SurefireForkChannel.java#L88-L90) binds the channel using the local hostname. The [fix](https://github.com/apache/maven-surefire/commit/1cf41ad71732db3b2c6ba048f202810e778399a3) selects loopback. The [recognized logs](results/eleventh-channels.csv) contain words matching both the class and the method despite the absence of a parsed frame.

The third list selected candidates in 35 of the 45 reports and never selected an edit. On development, it selected edits in four of 66 reports with a proposal and added no hits. There is no observed incremental Top-10 gain from this list. These are secondary checks and leave the [primary score](eleventh-results.md) unchanged.
