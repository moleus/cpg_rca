# Fifth freeze — values visible at failure

## Population and decision

[6598c80](https://github.com/moleus/cpg_rca/commit/6598c805be94288695de24d0714a350a82cc98af) pins [215 reports](results/fifth-pairs.csv). The [lineage and overlap checks](remote-replay.md#fifth-population) leave 169 after excluding Jackrabbit as related and SYNCOPE-103 as repeated. Fit once on the 287 previous strict cases. Evaluate all three batches together after this freeze. Extraction preceded the freeze. Report the related cohort and unfiltered sensitivity separately.

The primary endpoint is **selective** Top-10 on the clean strict subset, using [the prior definition](handoff-protocol.md#primary-endpoint). Compare paired hits to **state** trained on exactly the same tickets. Count lost candidates as misses. Include the subset with no patch method in any frame file, report unresolved and unmapped separately, then assign mechanism hypotheses from the reports and changes. The target remains 80% in the hard cohort and by cause. A patch match does not establish cause.

## Scoring

Search the parent tree for string fragments of at least five characters visible in log or exception text. Split format placeholders, ignore comments and skip fragments with more than 64 method postings. Also match a serialization failure's simple type to nonstatic, nontransient field declarations and references. Spread evidence one hop to callers, callees and the same file. Add up to 300 candidates, preserving the existing blind pool and masking anchor, neighbor and frame flags. No titles or patch data enter the score.

Start with [state](gaps-protocol.md), zero for additions. Add 0.50 for the field match and 0.15 for a matched write. Add 0.38 only if exactly one candidate without a detected log has an exact, space-free fragment with a letter, a character from `$?/=:_-` and at most two method postings. Use worst-tie ranks. Compare field alone, symbol alone, unrestricted promotions, softer spreading, exact values alone, a learned model and additional rank votes as diagnostics. Simple types can collide, a thread name can appear in unrelated failures and matching text may be copied from nested exceptions. A literal match cannot establish value identity.

| Replayed strict cohort | Previous retrieval | Expanded | State | Unrestricted | Selective |
|---|---:|---:|---:|---:|---:|
| [98 cases](results/values-early.csv) | 90 | 91 | 25 | 24 | 24 |
| [72 cases](results/values-late.csv) | 62 | 63 | 18 | 17 | 19 |
| [38 cases](results/values-fourth.csv) | 32 | 32 | 5 | 7 | 7 |

Design examples include WICKET-1701 (148 to 2) and WICKET-3387 (16 to 1). KARAF-4655 moves from 13 to 1. IOTDB-2693 falls from 10 to 11. Unrestricted promotion also loses RATIS-2137 and OOZIE-3219. All three rows are development results.

## What a JVM can add before the incident

[Isolated runs](results/serialization.csv) use the affected nested stream class and button image class from their respective revisions with minimal surroundings. Three JVMs per variant exercise cold and warm caches, default and explicitly set fonts. In WICKET-1701 serializing the cache fails on SoftReference. Making it transient alone leaves a null cache on first access after restore. Reintroducing serialization of the cache restores the failure. Both historical repairs survive the round trip in these probes. In WICKET-819 the setter stores the result of Font.getAttributes in a Map. The JVM reports sun.font.AttributeMap. This implementation detail depends on the JDK.

A [separate probe](results/factory-types.csv) samples 14 JDK factories in three JVMs. Join observed nonserializable concrete types to direct field assignments by receiver type, name and arity. Only [two of 287](results/factory-coverage-development.csv) development tickets have this exception. [Four assignments](results/factory-development.csv) match the cache type, including the actual writer. One matches the font failure, pinpointing setFont even though its static field type misses. These examples informed probe design. Measure its reach in the new population separately. It supplies no primary score and cannot prove that a particular instance flowed into a failed request. No production inputs are required.

## Replay

Follow [source preparation](remote-replay.md). The Apache importer now loads its own build.py by path because loading the graph builder first could otherwise select the wrong module. The probes used Corretto 21. For offline replay unpack remote, producer, handoff, gaps and valueflow ZIPs under W and run only the value_rank loop. All exported value proofs omit literal text.

```sh
export PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1
dev="flink zookeeper storm accumulo wicket kylin tajo curator openjpa cxf karaf tez flume bookkeeper atlas jackrabbit-oak iotdb ratis giraph oozie"
held="felix-dev syncope james-project tika qpid-jms jackrabbit"
python3 -Bm atlas.serialization "$W"
python3 -Bm atlas.factory "$W" types
for p in $dev $held; do
    python3 -Bm atlas.valueflow "$W" "$p"
    python3 -Bm atlas.factory "$W" "$p"
done
for group in development evaluation; do python3 -Bm atlas.factory "$W" "$group"; done
for w in content infra related; do
    for m in compare snapshot changes verify_remote substance experiment scorecard transfer; do
        python3 -Bm "atlas.$m" "$W" "$w"
    done
done
for w in early late fourth test; do python3 -Bm atlas.value_rank "$W" "$w"; done
python3 -Bm unittest atlas.test_values
```
