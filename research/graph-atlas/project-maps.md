# Two failures with the same socket map and stack frame

[All 73 cases](results/project-maps.csv) · [Both proposals](results/project-maps.tsv) · [Path audit](path-diagnosis.md) · [Detector](atlas/MapLifecycle.pm)

## What changes between reports

In [ZEPPELIN-1833](https://issues.apache.org/jira/browse/ZEPPELIN-1833), an attempt to open a connection fails with an address allocation error. [ClientFactory.create](https://github.com/apache/zeppelin/blob/6808bdc6966d6be5085003b47296bdc9917fd0a3/zeppelin-interpreter/src/main/java/org/apache/zeppelin/interpreter/remote/ClientFactory.java#L40-L78) opens a socket at line 51 and stores it in the instance field clientSocketMap under a Client at line 60. The pool callback destroyObject takes a PooledObject of Client and uses the wrapper directly at lines 73–75. The [change](https://github.com/apache/zeppelin/commit/b2d4c36ddafa436ff42f4d137ae4e468fbde8f7e) unwraps all three lookups. The cleanup method is at position 130 in the full initialized ranking. Even with dispatch, collection elements and early captures, the original backward traversal never reaches it.

The failed open precedes the write on that attempt. A leak explanation needs an earlier successful creation, an attempted cleanup on the same factory and enough retained resources to affect the later open. The report does not trace those identities or measure their effect. A path through a possible earlier execution must stay separate from a value dependency within the failed call.

[ZEPPELIN-449](https://issues.apache.org/jira/browse/ZEPPELIN-449) has the identical ClientFactory blob and the same create frame. The trace reports a refused connection. Its [fix](https://github.com/apache/zeppelin/commit/a4f9f6bad83251d5a0b839b5e73bbe44f7468569) changes startup handling and leaves the map untouched. The detector flags both parents and only the second report's fixed revision. This is a useful control against inferring incident relevance from a genuine coding defect. The allocation and refusal messages occur in exception text. The strict logger extracts alone do not supply that contrast.

## Retrospective test

Use every stack method in the [ninth](whole/results/ninth/alignment-records.csv) and [tenth](whole/results/tenth/alignment-records.csv) primary groups. Across 73 reports, 38 had at least one such method, with 397 distinct report-method pairs across 175 report-file pairs. A report without any frame remains in the output with zero proposals. The full graph and ranking pool remain unchanged. The additional diagnostic reads just the files containing the relevant writes.

Within each file, look for a uniquely named map declaration with a simple key type K, a put or putIfAbsent in a stack method and a method taking a parameter of type W<K> used directly for containsKey, get or remove on that map. Read target declarations only after proposal generation. A path, name and enclosing declaration span must agree. The lexical detector cannot prove receiver identity, equality behavior, absence of shadowing, execution order or aliasing. Multiline signatures, nested types and cross-file calls may be missed.

Only the two reports above produce proposals. One matches an edited method. Both are prior misses, with best target ranks 130 and 32. Moving each sole proposal to the front would therefore recover one known example and leave the other a miss. This is a diagnostic developed after inspecting ZEPPELIN-1833. It contributes no independent score and removes no candidate.

The [14 cloud results](whole/results/ninth/pool-lifecycle.csv) were identical across three JVM invocations. With the same client and factory and capacity one, a wrapper lookup retained one open resource and the next allocation returned FULL. Unwrapping removed the entry, closed the resource and allowed that allocation. With capacity two, the leak remained but both allocations succeeded. With no earlier success, a refusal occurred for either key. Skipping cleanup or using a different factory or client exhausted the modeled pool for both keys. The distinction between retained state and visible failure is testable even when the reported failing call is identical.

## Replay

The [synthetic Java probe](runtime/PoolLifecycleProbe.java) models one earlier allocation and one later attempt. It uses no sockets and no application code. It varies the key, whether an earlier creation and cleanup occurred, whether the factory and client agree, available capacity and an independent refusal. The physical resource is tracked independently of the map entry. FULL is a modeled capacity result. It cannot identify the operating system failure from ZEPPELIN-1833. Run the controls in a disposable cloud workspace using `java -XX:ActiveProcessorCount=1 runtime/PoolLifecycleProbe.java`.

Use the Git caches from the [intake](ninth-inputs.md#replay). Ensure the referenced parent blobs and the two post-change ClientFactory versions are present first. The replay disables lazy fetching and verifies blob identities.

```sh
ATLAS_MAP_CACHE="$W" prove atlas/map_lifecycle.t atlas/map_pair.t
perl atlas/project_maps.pl "$W" "$W/maps.tsv" ninth tenth > "$W/maps.csv"
cmp "$W/maps.csv" results/project-maps.csv
cmp "$W/maps.tsv" results/project-maps.tsv
```
