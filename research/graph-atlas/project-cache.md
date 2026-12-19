# LENS-439 — a writer that has already returned

The [parent](https://github.com/apache/lens/blob/1b811def33feee58b2e58d7445d0e19e24aa57d2/lens-cube/src/main/java/org/apache/lens/cube/metadata/CubeMetastoreClient.java#L1084-L1103) has an instance field allHiveTables shared by calls on the same client. Its entries are concurrent. The variable tbl belongs to one invocation. A write to the map cannot update an earlier local copy of null.

1. At line 1088 the reader misses. It waits for the map monitor at 1090.
2. A second invocation stores a table for the same normalized name at 1094 and releases the monitor.
3. The reader now finds the key at 1091, skips the entire load and returns the previous local value at 1102.
4. The caller at 1176 passes it through the other isCube overload at 1177. Line 1209 dereferences it. The two isCube frames are in the report. The producer getTable has already returned.

The [fix](https://github.com/apache/lens/commit/057872b3b3780c221c667eccbf3188f253087970) reloads the value in the missing branch. Among the six labeled methods the nearest reachable return in getTable is two edges away. The path alone fails to show the other thread, the equal key and the skipped assignment. Other getters have equally short paths. This case was examined after the ninth freeze and contributes no new independent prediction.

## Controlled replay on JDK 21

The [harness](atlas/cache_probe.py) verifies the parent relationship and both complete source digests. It copies the original three methods at their original line numbers, checks the exact two added lines and rejects other differences within the slices. The [fixture](runtime/CacheProbe.java.in) substitutes a map, deterministic Hive client and table metadata. A monitor owner waits for ThreadMXBean to confirm that the reader is blocked on this very map in getTable. Only then does the owner call the same code reentrantly and release the reader. A timeout fails the test.

The same-key collision should produce an NPE in the parent and succeed after the fix. Cold and warm calls, a different key and caching disabled should succeed in both versions. A non-null table returning null metadata should fail in both at the same two source lines as a null table, adjusted for the patch. Counting calls to getParameters distinguishes the two mechanisms. This last control is synthetic. The test can establish a possible execution and its response to the patch. It cannot identify the interleaving or metadata on a deployed system.

Run in the cloud with the ninth full Lens mirror, irrespective of the selected intake. The driver requires all 36 rows across two versions, three fresh JVMs per version and six conditions per JVM. Execution results are pending at this checkpoint.

```sh
python3 -Bm atlas.cache_probe "$W" > "$RUN/cache-probe.csv"
```
