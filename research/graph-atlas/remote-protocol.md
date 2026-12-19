# Locating a fix far from the log

See the [subsequent overlap audit and new freeze](producer-protocol.md) before interpreting the original split.

The earlier 363-ticket experiment is closed. This follow-up uses its 271 indirect misses **at the seed stage** for development. Predictions on these tickets are exploratory. We need a new test with no shared projects. No overall success claim is warranted.

## Freeze before inspecting external ranks

* Primary ranker for wave 1 is `distant` in [compare.py](atlas/compare.py). Fit on Flink and ZooKeeper only. Score Storm and Accumulo together, show each project separately and preserve all 124 rows. Save ActiveMQ and Artemis as a single later family and Ozone as a further reserve. Extraction and overlap checks can run on every project before ranking. Never tune against a test and call the revised result on that test independent.
* A hit requires at least one pre-fix Java method intersected by a modified production-file hunk in the first ten. Insertions count only within a body span. Use the last position in a score tie, with zero denoting unavailable. The exported top ten break ties by method key for display. A hit can still be incidental. Diffs can include refactors, formatting and workarounds. The benchmark cannot certify the causal method.
* Primary group `remote` requires at least one log anchor, a mapped fix, no changed method in any anchor file and no changed method one typed edge away in either direction. Report the stricter subset with no changed method among **any** resolved frame candidates, plus the subset outside the files of the ten strongest frames. The scope filter is for evaluation only. Apply the same ranker to every input. An incomplete graph can make a neighbor seem remote.
* Report unmatched logs and unmapped changes separately and count them in a conservative secondary denominator alongside remote cases. No credit for the logger, same file or immediate neighbors in any of these measures. Require evidence on difficult cases by mechanism and project before interpreting 80%. Small groups and quiet failure modes need more data.
* Compare pure extracted logs and logs plus paths on their shared lexical top 300. For incident mode add exception lines and Java frames extracted from report descriptions. There is no summary, Jira ID, patch, answer, review label or fix message in the numerical inputs. Edited reports can contain retrospective evidence. These inputs are a proxy for an incident, with no claim that all lines were available on first failure.
* The incident models share the union of lexical, error, frame, frame-file, anchor and graph pools defined in [remote.py](atlas/remote.py). Their differences measure reranking on that pool. `incident` lacks path features, `calls` adds calls, `complete` adds field and frame traversal. Average incident and complete decision scores, then subtract eight for each of anchor-file and one-hop membership. Only the development data informed the choice. This penalty is inappropriate for general triage. Recovery outside the union requires a new retrieval stage.

## What failed in the 271

[javac and the graph parser](results/boundaries-dev.csv) agree on 972 affected method spans across these 271 cases. Of 2,279 old-side hunks, 685 have no overlapping javac method. Class declarations, imports, fields, new methods and comments matter. Agreement on methods cannot prove full coverage of changes.

[Per-ticket labels](mechanisms.csv) are initial hypotheses from summaries and affected methods. The [diff audit](results/changes-dev.csv) independently tags code patterns on both sides of each patch. Tags can overlap and reflect implementation vocabulary. The [case reviews](reviews.csv) distinguish probes, inspections and counterexamples. Only two mechanisms have paired execution here. [Counts by hypothesis](results/classes-dev.csv) include both retrieval and ranking losses. Do not equate any of these labels with expert adjudication.

A stricter matcher requires the literal words from one site to occur in one log line with compatible severity. Short templates require a class hint. This still permits unordered token collisions and misses wrappers. It moved 3 cases to the logger, 22 to the same file and 5 to one edge. It left 137 unresolved and 104 remote. Frame matching uses filename and method name, with span agreement as a bonus. File and overload ambiguity remain.

| Development group | Cases | Any candidate | Log ranker | Logs + paths | Frames | Incident | Complete | Distant |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Remote | 104 | 92 | 8 | 10 | 35 | 39 | 40 | 45 |
| Remote outside resolved frames | 60 | 48 | 7 | 9 | 0 | 8 | 8 | 11 |
| Unresolved | 137 | 88 | 12 | 8 | 19 | 29 | 25 | 26 |
| Remote or unresolved | 241 | 180 | 20 | 18 | 54 | 68 | 65 | 71 |

Each project predicts the other. The top ten contain a changed method in only 6 of 56 remote cases outside the top frame files. The network/retry group gets 0 of 6 remote cases despite retrieving a target for five. One example is [FLINK-9842](https://issues.apache.org/jira/browse/FLINK-9842). The caller creates a fresh configuration at the upload boundary. Following all calls from a noisy client log provides little evidence about which settings were discarded. [ZOOKEEPER-1271](https://issues.apache.org/jira/browse/ZOOKEEPER-1271) instead needs a failed connection to propagate an exception so the sender retries.

The bounded typed traversal reaches 45 remote cases. Adding reads to possible writers reaches 52 but displaces two existing hits from the beam. Retaining both traversals reaches 54. Paths expand at most 80 nodes per layer for four hops. Java field names are matched within a class and file, including possible mutators. Shadowing, aliases, ordering and instance identity remain unresolved. Several extra paths pivot through a utility such as checkArgument. The [Flink](results/flink-links.jsonl) and [ZooKeeper](results/zookeeper-links.jsonl) witnesses deliberately show these failures. Reachability alone is a poor criterion for causality. Preserve alternatives and the unpruned fallback.

## What an offline execution can add

On [ZOOKEEPER-4843](https://issues.apache.org/jira/browse/ZOOKEEPER-4843) the [first query](codeql/State.ql) returned 4,222 possible primitive field write/read pairs across callables in a 417-file parent snapshot. A [targeted global flow query](codeql/Transfer.ql) follows two constructor arguments to reads in checkLength. Instrumentation observes both writes before both reads. Two limits of 1 GiB overflow a signed sum in the parent and reject 16 bytes. The fixed version accepts them. Two 1 KiB limits accept the same input in both versions. The targeted query uses the already known location and serves only as a check of semantics.

On [FLINK-38704](https://issues.apache.org/jira/browse/FLINK-38704) the same two observed calls produce a different configuration result for String and Integer. Recording the dynamic type of the put argument distinguishes those runs. Only Integer falls back incorrectly. The patch restores the value and leaves a missing key on the default. The [trace](results/runtime.csv) records a synthetic fixture and selected edges. No production data was collected. The probes run original classes in isolation with a stub for an annotation. They establish neither full-service reproduction nor a gain in held-out ranking.

## Sources and overlap

[Fixed Apache Jira reports](https://issues.apache.org/jira/) and [Apache repositories](https://github.com/apache) were joined using the pinned [collector](https://github.com/moleus/cpg_rca/tree/4c10f7baa668937ce9f713f319784e390c38e898/research/rca-evidence/apache) with [new repository heads](atlas/fresh.py). Attribution belongs to the Apache Software Foundation and contributors. No raw report bundle is redistributed. There are 11,829 distinct reports, 5,657 unique eligible commit links and 787 with qualifying logs. Each link has a single parent, one matched project key, an eligible Java modification and a commit time at or after issue creation. Reverts identified by title are excluded. [Inventory](results/external-inventory.csv) and [pairs](results/external-pairs.csv) retain field digests.

No new pair shares an issue, fix or parent with the earlier archives or the 25,308-row Apache table. [Cross-project checks](results/external-overlap.csv) across the 603 prior and 787 fresh log cases found no identical full extracted log or changed Java parent blob in another repository. HDDS-2594 shares its sequence of lowercase alphabetic words of length three or more with KAFKA-4827. Flag this case in Ozone sensitivity checks. Shared libraries, related broker histories, Ozone's Hadoop lineage and partial copies remain possible. The checks do not establish statistical independence.

See [replay instructions](remote-replay.md).
