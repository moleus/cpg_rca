# From a declaration to an explanation

[73 individual audits](results/path-diagnosis.csv) · [Ninth](ninth-results.md) · [Tenth](tenth-results.md) · [Cloud controls](whole/ELEMENTS.md)

These are retrospective diagnoses of the two difficult groups. Each report counts once. The direct-parent Java snapshots include 67,334 file occurrences and 656,969 explicit declarations. The legacy pool held 358 of the 456 edited methods in 64 reports. The full pool maps all 456 in all 73. One method in BROOKLYN-383 lacks a modeled expression.

## What is actually in the graph

The builds record 691,840 local, 686,724 parameter, 157,251 instance-field and 126,637 static-field declarations. Java static fields represent class-level state. An instance field belongs to an object. None of those counts shows which value a particular execution read. The visitor bound 4,721,592 accesses and left 145,517 unbound. It recorded 1,203,181 uncertain invocation sites and 656 unvisited ones. Declaration coverage does not imply full semantic coverage.

| Target reached from original observations | Ninth cases | Tenth cases | Both | Prior hits kept + perfect selection among reached |
|---|---:|---:|---:|---:|
| Values without receiver edges through 24 hops | 11 | 15 | 26 | 39 |
| With receivers through 24 hops | 14 | 17 | 31 | 42 |
| Same traversal also touches an edited old line | 6 | 11 | 17 | 32 |
| With receivers at any depth | 18 | 27 | 45 | 53 |
| With override dispatch at any depth | 25 | 29 | 54 | 61 |
| Plus collection elements and early captures | 25 | 29 | 54 | 61 |
| Bidirectional call traversal through 24 hops | 29 | 38 | 67 | 67 |

The final column is a label-informed ceiling for a restricted policy. It assumes unlimited promotion, perfect choice of when to abstain and no displacement of prior hits. It cannot be reported as a ranker. To reach 59/73 using only the expanded value traversal, one would have to rescue at least 36 of the 38 available prior misses while preserving all 23 prior hits. On tenth alone the corresponding ceiling is 33/41, exactly the threshold. Prior and expanded-distance both hit 23/73. LENS-342 enters and FALCON-829 leaves. Seven initial hits have no path even in the expanded traversal. Hard receiver filtering hits 15/73.

## Can an early shortlist fit the goal?

The [joint coverage table](results/shortlist.csv) replays each of the 456 edited declarations. Keep every prior Top-10 hit for free. For a miss, allow an oracle to promote an edited method only if **that same method** is within both the path depth and the initial rank limit. Use the existing worst rank among ties. A tie straddling a limit is ineligible as a group. These limits concern this particular shortlist convention. A different tie rule or a new candidate score can change them.

| Maximum possible hits on 73 | First 100 | First 500 | First 1,000 | All candidates |
|---|---:|---:|---:|---:|
| No path requirement | 41 | 56 | 63 | 73 |
| Receiver paths, 24 steps | 34 | 36 | 41 | 42 |
| Receiver paths, unlimited | 35 | 44 | 49 | 53 |
| With overrides, 24 steps | 36 | 41 | 46 | 47 |
| With overrides, unlimited | 38 | 49 | 56 | 61 |

With no path requirement the minimum initial rank limit for 59 possible hits is 543. With overrides the first feasible depth is 56 steps and needs rank 18,718. At 71 steps the required rank drops to 5,116. More steps never lower it further. On tenth alone the 33rd possible hit requires both 90 steps and a limit of 18,718. FALCON-2125 needs the depth for onEnd. BROOKLYN-108 needs the full zero-score tie for getInstallDir or getExpandedInstallDir. This does not recommend long paths as explanations.

The [FALCON-2125 review](tenth-reviews.csv) found only a logging and exception reporting change in production Java. It remains in the denominator. The 90-step requirement is a property of the edited-method benchmark. It provides no evidence that the underlying fault propagated through 90 steps.

ODE-65 illustrates the join. The best initialized target, createScope, is at position 536 but needs 43 steps. A shorter path to getProcess takes 17 steps and has position 796. Combining the best rank with the shortest distance would count a false recovery at 24 steps with a limit of 600. The [calculation](atlas/shortlist.pl) checks distinct target IDs and both cohorts' published target counts before searching. Reproduce with `perl atlas/shortlist.pl | cmp - results/shortlist.csv`. The table retains depth 24, every decrease in the minimum feasible rank limit and the unrestricted endpoint.

## Where the 50 prior misses go

The mutually exclusive diagnosis first checks old-line contact, then method contact, then longer paths, then dispatch and finally call connectivity. A path is a static possibility. The distances may pass through a guard or an unexecuted branch.

* Nine have a path to an edited old line. Three reach a method with old-line edits but touch other lines. Seven reach only a method with insertion sites.
* Eleven first become reachable beyond the original depth. Eight more first become reachable with dispatch. Of all 38 reached misses, 21 still rank below position 100 with the expanded distance rule.
* Eight show only a bidirectional call link under these checks. Four lack both an expanded value path and the bounded call link. Those four merit a closer look.

| Patch hypothesis | Reports | Prior hits | Old-line contact | Expanded path | Expanded hits |
|---|---:|---:|---:|---:|---:|
| Conversion or schema | 18 | 4 | 2 | 13 | 4 |
| Validation or configuration | 14 | 3 | 4 | 12 | 4 |
| Checkpoint or state | 9 | 3 | 2 | 7 | 3 |
| Lifecycle | 9 | 4 | 3 | 6 | 4 |
| Failure handling | 6 | 4 | 2 | 4 | 3 |
| Concurrency | 5 | 1 | 2 | 4 | 1 |
| Coordination | 4 | 2 | 2 | 4 | 2 |
| Network or retry | 4 | 2 | 0 | 3 | 2 |
| Uncertain | 4 | 0 | 0 | 1 | 0 |

## Four missing links

* [FALCON-577](https://issues.apache.org/jira/browse/FALCON-577). The failure names currentWeek. [resolveFunction](https://github.com/apache/falcon/blob/6bcefc3a44be8cf0622578d58459192081867e13/common/src/main/java/org/apache/falcon/expression/ExpressionHelper.java#L72-L78) scans methods declared on ExpressionHelper and throws when none match. The [patch](https://github.com/apache/falcon/commit/30b83d21a2726641435d9290320d5f54f47b3b95) adds currentWeek and lastWeek there. The sole existing-method target is getDayOffset in a different class. A diagnosis of the missing function can be correct while failing this metric. No pre-fix call to the missing declaration can exist.
* [LENS-427](https://issues.apache.org/jira/browse/LENS-427). The observed failure is in [initColumnFields](https://github.com/apache/lens/blob/954ee08c765e4648d3d81604bf307bb3117e8756/lens-query-lib/src/main/java/org/apache/lens/lib/query/AbstractOutputFormatter.java#L136-L146) during [super.init at line 72](https://github.com/apache/lens/blob/954ee08c765e4648d3d81604bf307bb3117e8756/lens-query-lib/src/main/java/org/apache/lens/lib/query/FileSerdeFormatter.java#L71-L98). The call to the serializer at 94 follows its normal return. The [fix](https://github.com/apache/lens/commit/c9edc68d85b37a33467d0010ff68dcccc6a8b101) guards a separate nullable property in CSVSerde.initialize. That later call cannot explain the earlier exception on that invocation. A deployed version difference or another execution remains possible.
* [ZEPPELIN-1833](https://issues.apache.org/jira/browse/ZEPPELIN-1833). [ClientFactory](https://github.com/apache/zeppelin/blob/6808bdc6966d6be5085003b47296bdc9917fd0a3/zeppelin-interpreter/src/main/java/org/apache/zeppelin/interpreter/remote/ClientFactory.java#L40-L78) stores a socket under a Client in create. A later pool callback probes the map using the PooledObject wrapper. The [fix](https://github.com/apache/zeppelin/commit/b2d4c36ddafa436ff42f4d137ae4e468fbde8f7e) unwraps that key. The observed transport failure occurs in create before the put. A previous cleanup failure is plausible. Current-stack traversal cannot establish resource exhaustion or the identity of a prior client.
* [JUDDI-985](https://issues.apache.org/jira/browse/JUDDI-985). The linked Java edit concerns a DDL generator. The report concerns replication. A shared issue key is insufficient evidence that any of the six labeled methods caused the symptom.

All four remain in the denominator. The labels in [ninth](ninth-reviews.csv) and [tenth](tenth-reviews.csv) were used only for analysis. To reproduce the cross-check run `perl atlas/path_diagnosis.pl | cmp - results/path-diagnosis.csv` from the atlas directory. The join verifies each graph fingerprint, parse and method count, all target rows, the unrestricted reference reach and the history control's starting rank.
