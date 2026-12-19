# Eighth freeze — do object writes explain later failures?

## Independent test

Freeze before computing or inspecting ranks on [200 newly linked reports](remote-replay.md#eighth-population). Remove the two cross-project symptom repeats before difficulty selection, preserve a raw sensitivity and all unmapped or unresolved reports. Two Jira keys for TomEE count as one repository. Fit once on the same 329 historical cases as [v7](scenarios-protocol.md) plus 58 difficult reports from v7. Use all 387 only for training. Keep analytics and applications disjoint from training and score both without updating the model. Input extraction may precede the freeze.

Keep the v7 candidate pool, severity and log rules, raw-frame exclusions and worst-tie rank. The primary metric is at least one labeled parent method in the first ten on reports with a resolved log, no changed method in an anchor file, no direct typed neighbor and no changed method in any resolved stack frame. Retrieval failures count as misses. Also report substantive hits, single targets, results outside every recognized frame file and groups by repository and retrospective mechanism. The target is 80% overall and per mechanism. No report title, human diagnosis, patch, label, later test or probe output enters the new scores.

**Primary score, initialized.** Start with upstream from v7. Add 0.18 times the strongest field write in a constructor upstream of the first matching frame method in the existing stack candidate ordering. Frame roots here are call or throw expressions on reported lines. Strength is 4 divided by 3 plus path length, with the entire sum in the denominator. Add 0.24 when a selected path includes a matched absolute ByteBuffer write and read. All other variants are diagnostic. Do not remove any earlier candidate or overwrite the v7 score. The [implementation](atlas/receiver_rank.py) includes separate controls for each signal.

## The missing edges

[Ancestor selection](fields.md) alone recovered bindings. It did not connect an explicit receiver such as buf to the result of buf.capacity(). The [compiler](runtime/VariableGraph.java) now records this optional dependency separately for resolved instance calls and unresolved calls. Resolved static calls do not get a receiver edge. These are possible effects, outside the value-preserving graph. The original visitor stays the default.

[Additional may-dependencies](atlas/receiver_graph.py) connect a resolved void call to later uses of the same receiver declaration in the method when its local reaching definitions match. A cast can wrap the receiver. The operation may leave it unchanged. A change of branch, different object, field reassignment or alias can invalidate this approximation. Connect absolute Java ByteBuffer put and get on the same receiver declaration and static offset declaration across methods or in increasing line order. Matching offsets do not guarantee the same bit. Ordinary array elements, map keys and indirect aliases are still incomplete.

[The search](atlas/receiver_features.py) keeps up to 16 ancestor files beyond the existing slice and walks backwards at most 24 edges. For the cell signal check shortest witnesses from selected checks and throws, first matching frame calls or throws, and all observed expressions and logs. A longer alternative can be missed. Source selection and rank masks precede target evaluation. Unresolved compiler dependencies and ambiguous roots are tracked. These are possible paths in incomplete programs.

## ASTERIXDB-1481

The [patch](https://github.com/apache/asterixdb/commit/fd1d460da73397de9f44d7b098543f7897844794) moves setLargeFlag(true) before an early return. The [parent](https://github.com/apache/asterixdb/commit/d1e2a9953420d262737dd2083ea73d8abcf7c955) only sets the flag for nonpositive growth. On positive growth the source buffer expands but the later split can skip resizing the destination. The same file occurs in the stack. The earlier growCapacity invocation is absent there.

[Three graph views](results/page-paths.csv) use the exact failing arraycopy at line 257. The original graph with ancestors could reach another expression on that line from the changed method. It could not connect either tested source to arraycopy itself. Explicit receivers recover a four-edge path from the buffer assignment at 321. The wider search recovers 17 edges from the boolean at 308 through the flag parameter, conditional store at byte 21, read and mask, decision on the destination, potential mutation, local right and destination array. One receiver edge is unresolved. The flag write path is possible in the code and **absent on the failing positive-growth branch**. An executed path through that write would misdescribe the fault.

[The isolated JVM experiment](atlas/page.py) extracts the original header constants, both flag methods, growCapacity and lines 250–257 of split. The [harness](runtime/PageProbe.java.in) supplies a copying resize, empty slots and the non-append split branch. No ingestion process, cache eviction or production input is recreated. Run three fresh JVMs per revision with page sizes 64, 4096 and 131072, five deltas each, original behavior and forced set or clear. All repeats agree across [90 conditions](results/page.csv). Nine positive-growth cases fail on the parent with ArrayIndexOutOfBoundsException in arraycopy called by split, without growCapacity on the stack. Setting the bit rescues all nine. The fix passes all fifteen natural cases. Clearing just that bit on the fix restores all nine failures while preserving the other flag. The six nonpositive cases in each arm fit regardless of the bit.

## Development only

[Progressive replay](results/receivers-development.csv) covers the 313 previously tested difficult reports. Each prior group was rescored with earlier groups available for training. The 89 v7 baseline hits here differ from the 73 first-time hits across six distinct historical freezes. They cannot be combined. Extending ancestors reaches a labeled candidate in 24 reports, resolved receivers in 28, the wider graph in 31. Fourteen reach a labeled field writer, eight a constructor write to a first-frame expression. Just one report has a candidate with a matched buffer slot. There are four such candidates in that report, including setSmFlag, which changes a different bit.

| Reranker | Hits in 313 |
|---|---:|
| Upstream | 89 |
| Ancestor alone, resolved receivers, or all paths | 88 each |
| Field writes | 85 |
| Writes to first frame | 90 |
| Constructor writes only | 91 |
| Buffer slots only | 90 |
| Initialized | 92 |
| Combined checks and writes | 87 |
| Wider combinations | 86 and 83 |

Initialized gains TEZ-2798 (null validation), IOTDB-3340 (deserialized map) and ASTERIXDB-1481. All three informed the design. Fifteen of the 31 path cases were already hits. A perfect positive-only promotion of reached methods, keeping all other scores and the pool fixed, could get at most 105/313 on this replay. Reaching 80% requires 251. This is a bound for one restricted reranking family on these records. It does not bound other forms of RCA.

## Replay

Use the [source cache](remote-replay.md#eighth-population) and earlier v7 extraction. For numerical replay extract the training and test feature archives from previous stages and receivers-training.zip into the cache. Use the same environment as v7. The test archives replace extraction after release.

```sh
export PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1
for group in training eighth; do
    if test "$group" = eighth; then
        python3 -Bm atlas.slice_inputs "$W" eighth
        python3 -Bm atlas.slice_features "$W" eighth
    fi
    python3 -Bm atlas.receiver_inputs "$W" "$group"
    python3 -Bm atlas.receiver_features "$W" "$group"
done
python3 -Bm atlas.page "$W"
python3 -Bm atlas.receiver_rank "$W" past
for w in analytics applications; do
    for m in compare snapshot changes verify_remote substance experiment scorecard transfer; do
        python3 -Bm "atlas.$m" "$W" "$w"
    done
done
python3 -Bm atlas.receiver_rank "$W" test
python3 -Bm unittest atlas.test_receivers
```
