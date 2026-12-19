# Fourth freeze — missing writes and protocol steps

The main hypothesis follows from the [two intervention tests](handoff-results.md). A reset or cleanup can leave a state variable stale. An override can omit one step in a protocol. Conventional def-use edges favor executed writes. A missing operation leaves indirect evidence in the other operations on the same state.

## Independent population

[225 pairs](results/fourth-pairs.csv) were fixed at [a4960c0](https://github.com/moleus/cpg_rca/commit/a4960c06af8a2b3f0b55b6618b1d27a3796cbfff), before extraction of these new features. Tajo, Kylin 4 and Curator form dataapps. Wicket and OpenJPA form frameworks. The other attempted project, Helix, gave zero eligible reports. The [updated peer catalogue](https://github.com/moleus/cpg_rca/blob/4d42f7c2bb52ee56e1292ed628fae5ccc7e159f5/research/rca-evidence/quality/catalog.csv) now includes all 374 earlier pairs with identical parents, fixes and report digests. [No projects, Jira keys, revisions or field digests overlap with the new 225](results/fourth-lineage.csv). The [separate symptom check](results/fourth-overlap.csv) excludes TAJO-1190, TAJO-1249 and WICKET-700. Report both the 222 clean and the 225 raw populations.

The strict criterion, 80% target, unit of analysis and worst-tie convention follow the [third freeze](handoff-protocol.md). The primary model is **state**. Use one fixed fit across the two batches, trained on the earlier 249 strict cases. Keep test outcomes unseen through this freeze. Report strict off-stack hits, retrieval failures, sensitivity to frame-file exclusion and cause labels assigned only after scoring. Also count unresolved and unmapped cases. No title channel enters the models.

## Scoring and controls

Keep the previous blind candidate pool. Build document frequencies over that pool only. Add class, method, path and body overlap measured separately against log and exception lines and against Java frames. The baseline fusion adds reciprocal ranks with a constant of 10 across the earlier bridge classifier, a retrained classifier with all new channels, the original lexical ranking and a context-weighted text ranking. Compare to the same fusion with no explicit promotions.

Within the receiver types and links reached from the observations, inspect cleanup and reset methods. Promote a candidate if it assigns multiple fields used in another method's conditions while skipping a field that a sibling updates alongside one of them. The second promotion compares an override to the parent method with the same name and arity. Require at least two calls in common, no explicit delegation and an omitted local mutation or cleanup call. Both rules give a fixed 0.5 boost, greater than the fusion range. Preserve pre-fix code witnesses and all false positives. Conditions can be distinct within a reader. Field identity, parent class identity, instance equality and call semantics are approximate.

Matching opposite operations with a common constant or string key and simple receiver type is a separate ablation. The key itself is omitted from exported data. A key match can join independent maps and can be common across many methods. The primary ranking allows learning from such features but never explicitly promotes a key alone.

## Development checks

| Evaluation after design | N | Legacy | Text | Full classifier | Fusion | State | State plus keys |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Training on 79](results/rerank-early.csv) | 98 | 19 | 20 | 19 | 24 | 25 | 24 |
| [Training on 177](results/rerank-late.csv) | 72 | 16 | 18 | 14 | 17 | 18 | 17 |

The only two Top-10 changes between fusion and state are the two design examples. The override in TEZ-1912 moves from 522 to 1 and the partial clear in KARAF-3906 from 853 to 1. This is a regression test. It provides no evidence yet of a transferable gain. Promoting all matching keys gains CXF-5436 while losing OAK-9162, OOZIE-1622 and CXF-9195. Keep these controls even if the primary model fails.

## Replay

From the [source preparation](remote-replay.md) run the following. In a clean offline replay unpack all remote, producer, handoff and gaps ZIP files into W, skip the first loop and the source-only lineage check, and run the three rerank commands from this folder. The training ZIP includes all 249 development examples, including those used in early.

```sh
export PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1
for p in flink zookeeper storm accumulo tez flume bookkeeper atlas jackrabbit-oak iotdb ratis giraph oozie karaf cxf curator tajo kylin openjpa wicket; do
    python3 -Bm atlas.gaps "$W" "$p"
done
git fetch origin research/rca-evidence-2026-12-19
python3 -Bm atlas.fourth_lineage
python3 -Bm atlas.rerank "$W" early
python3 -Bm atlas.rerank "$W" late
for w in dataapps frameworks; do
    for m in compare snapshot changes verify_remote substance experiment scorecard transfer; do
        python3 -Bm "atlas.$m" "$W" "$w"
    done
done
python3 -Bm atlas.rerank "$W" test
python3 -Bm unittest atlas.test_remote atlas.test_report atlas.test_study atlas.test_transfer atlas.test_gaps
```
