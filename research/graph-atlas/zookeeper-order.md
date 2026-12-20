# A data path without the order of two writes

[Additional patch readings](zookeeper-reviews.csv) · [Earlier strict readings](original-reviews.csv) · [Per-method distances](whole/results/original/zookeeper-targets.csv) · [State transitions](results/epoch-order.csv)

The review tracks all 40 ZooKeeper reports. The earlier 11 were strict. Of the 29 extra entries, 27 have a patch observation and a proposed contrast. Two remain unassessed. Seven of the 40 have only root edits, six have no matched seed, 22 have a value path, two need a receiver edge and three have only a bidirectional call connection. The first matching category wins. Neither reaching a declaration nor touching it in a patch proves causality.

## ZOOKEEPER-2307

In the pinned [parent](https://github.com/apache/zookeeper/blob/20daae7d5fa934629e7825ed72e66ad76a94d6aa/zookeeper-server/src/main/java/org/apache/zookeeper/server/quorum/QuorumPeer.java#L2101-L2110), the accepted and current epoch setters assign to a field before invoking a fallible file operation. In the [fix](https://github.com/apache/zookeeper/commit/19d85670a3c87565bc63a5f84169e4c6c72e2915) both setters reverse those statements. The helper also changes visibility. A method-level evaluation can reward that helper even when the relevant ordering is in a caller.

Both setters have a value distance of three from the observations. With broad frame roots 44 non-root methods are closer and 57 are at most as close. With log calls alone there are zero closer and four through distance three. The changed helper is one outgoing call away but lacks a value route. Preserving separate observation channels matters even with identical source coverage.

The [learner](https://github.com/apache/zookeeper/blob/20daae7d5fa934629e7825ed72e66ad76a94d6aa/zookeeper-server/src/main/java/org/apache/zookeeper/server/quorum/Learner.java#L448-L463) takes different branches for a larger epoch and an equal one. On startup the peer reloads both files and rejects an accepted epoch below the current one. The [small model](atlas/epoch_order.pl) reads both revisions and checks those code patterns before testing the following conditional sequence.

1. Start with accepted and current equal to one. Propose two. Fail the accepted epoch write before it commits.
2. Keep the peer object and retry with two. In the parent the in-memory accepted epoch is already two. The equal branch skips the file write. In the fix the accepted epoch remains one and the retry writes two.
3. Assume later synchronization succeeds and persists current epoch two. On restart the parent reads accepted one and current two. The fix reads two for both.

Only that combination produces a rejection in the 16 modeled cases. Reloading state before the retry, using a strictly larger proposal, or succeeding on the first attempt removes the contrast. The model assumes an unchanged disk on failure, a retry, and successful subsequent synchronization. It does not show that the cluster followed this schedule. No ZooKeeper process was run. This example was selected after reading the patch and contributes no independent hit.

## Replay

From the atlas directory use the pinned mirror root from the [full graph protocol](original-graph.md).

```sh
perl atlas/epoch_order.pl "$O" | cmp - results/epoch-order.csv
```
