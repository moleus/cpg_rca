# What the 41 difficult reports actually repair

The [review ledger](tenth-reviews.csv) records a hypothesis for each issue after reading the linked changes and issue summaries. All 190 modified production Java file pairs were available for inspection at the [pinned revisions](results/tenth-pairs.csv). The review input excludes additions, deletions and most nonproduction code by design. That is a limitation of the reference labels. The full graph uses every tracked Java file in the parent revision.

The [independent strata](results/tenth-intake-reviews.csv) keep 41 reports in the primary population. Eight have no retrieved method in the old candidate pool. Only 20 contain every label there. JUDDI-91 alone has 113 labeled methods for a namespace change. There are 16 single-target cases, with two prior Top-10 hits. Outside Falcon the prior hits nine of 22. In Falcon it hits three of 19. [Observed class names](results/tenth-names.csv) contain a changed production filename stem in four primary reports, a qualified name in two and a logger prefix in none. The intersection of no stem and no target in a frame file contains 34 reports with nine prior hits.

Treat three links as uncertain. The production change in [FALCON-2125](https://issues.apache.org/jira/browse/FALCON-2125) is a logging change. [HAMA-950](https://issues.apache.org/jira/browse/HAMA-950) includes a POM change alongside a Java edit that guards vertex setup. [JUDDI-985](https://issues.apache.org/jira/browse/JUDDI-985) links to a DDL generator update. The Java edits alone do not explain the reported symptoms. Keep the primary denominator fixed. The 38 clearer links form a separate sensitivity check. All three uncertain links lack a retrieved method in the old pool.

## GOBBLIN-905 — a final field read too early

[JobScheduler](https://github.com/apache/gobblin/blob/9e619697467841af213faa5c3a1fe4b8f0f58c9a/gobblin-runtime/src/main/java/org/apache/gobblin/scheduler/JobScheduler.java#L141-L180) passes itself into a listener at line 173 before it assigns its final resolver at line 180. The generated getter is requested by a field annotation. The [listener constructor](https://github.com/apache/gobblin/blob/9e619697467841af213faa5c3a1fe4b8f0f58c9a/gobblin-runtime/src/main/java/org/apache/gobblin/scheduler/PathAlterationListenerAdaptorForMonitor.java#L55-L79) immediately saves the getter result into its own final field at line 61. The later assignment on the scheduler cannot refresh that copy.

On a later file event the listener passes its copy at line 79 into [SchedulerUtils](https://github.com/apache/gobblin/blob/9e619697467841af213faa5c3a1fe4b8f0f58c9a/gobblin-runtime/src/main/java/org/apache/gobblin/util/SchedulerUtils.java#L131-L182), which forwards it at line 139 and dereferences it at line 182. All three locations occur in the reported frames. Both constructors have returned. The [fix](https://github.com/apache/gobblin/commit/ea524ed1c9d49d430bfdd744240840c0bbd53eda) moves one assignment. A path from the later write to the earlier read would give the wrong explanation. Recovery needs constructor order, an exposed receiver, the default value, a getter summary and a second object storing a copy. The prior already ranks the changed method second, so explaining this flow earns no additional Top-10 hit.

## FALCON-1402 — the list is present but one element is missing

The [replication coordinator](https://github.com/apache/falcon/blob/5a474ffab766a964e44096633016f6463537fd0a/oozie/src/main/java/org/apache/falcon/oozie/feed/FeedReplicationCoordinatorBuilder.java#L84-L114) returns null for a disjoint date range. Its caller at line 93 adds the result directly to a list. A [factory](https://github.com/apache/falcon/blob/5a474ffab766a964e44096633016f6463537fd0a/oozie/src/main/java/org/apache/falcon/oozie/OozieCoordinatorBuilder.java#L70-L80) selects the replication builder. [FeedBundleBuilder](https://github.com/apache/falcon/blob/5a474ffab766a964e44096633016f6463537fd0a/oozie/src/main/java/org/apache/falcon/oozie/feed/FeedBundleBuilder.java#L42-L59) checks the returned list and copies its elements with addAll. In [OozieBundleBuilder](https://github.com/apache/falcon/blob/5a474ffab766a964e44096633016f6463537fd0a/oozie/src/main/java/org/apache/falcon/oozie/OozieBundleBuilder.java#L68-L88) a nonempty list passes the guard. The loop can dereference a null element at line 80. The [fix](https://github.com/apache/falcon/commit/20f2acec7c0c2819da9c8005a3b3d443cebc349f) both rejects disjoint dates and guards insertion.

The stack says line 82. In both inspected versions this is a call to setName on a newly allocated coordinator, two lines away from the first element dereference. The [coordinate check](whole/results/tenth/alignment-records.csv) calls this a match. It cannot certify the failing instruction. This remains a plausible data path with a concrete discrepancy. Keep the prior rank of 126. A replay of this mechanism must treat a list containing a null entry differently from a null list and an empty list.

## Replay

Run the [request checks](project-requests.md#replay) first and then run the following from the atlas directory. Only the evaluation step reads the review table.

```sh
perl atlas/project_observations.pl --tenth "$W" 5 --names | cmp - results/tenth-names.csv
perl atlas/ninth_gate.pl --reviews --tenth whole/results/tenth | cmp - results/tenth-intake-reviews.csv
```
