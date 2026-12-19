# Sixth freeze — object ownership and persistence paths

## Correction to the difficult population

The [earlier result](values-results.md) used a stack parser that requires a literal `at` and a line number. In FELIX-1433 a pasted frame names the changed method ResourceImpl.put and omits the prefix. [A second pass](results/raw-frames.csv) matches a file stem and method with optional prefix or line, handles native and unknown sources, decodes HTML twice and maps constructor and lambda names. It also flags IOTDB-4117 and KYLIN-4307 among the 237 independent tickets, plus five Flink development tickets. This conservative exclusion can discard unrelated overloads and namesakes.

All three independent matches were misses. Keeping their original ranks, the revised sensitivity is 46/234 overall and 37/197 outside frame files. The original 46/237 and 37/200 stay in the historical ledger. Tests cover the three forms of input. For new evaluations retain the old exclusions and discard any further frame method match. Mask the matching methods in the displayed ranking as well.

## What was observed in a successful run

In the [FELIX-6386 intervention](values-results.md#a-test-of-the-persistence-boundary), monitor a normal write and successful restore while both modules are visible. [ObserveStream](runtime/ObserveStream.java) uses the object stream replacement hook, returns each object unchanged and records identity with the original argument, class and active custom writers. In [12 executions](results/observed-paths.csv) the bytes matched the ordinary uninstrumented writer. The active application methods were Config.writeObject, ConfigList.writeObject and AbstractState.writeObject. The original argument reaches the stream by identity on the parent. The repaired revision writes a separate object. The probe was designed for this incident and supplies no independent score.

## Generalization to code

[The static search](atlas/carriers.py) begins at up to twelve observed frame methods and six logging methods. Traverse classes reached via instance fields, generic element types and superclasses. Track whether a candidate retains a parameter directly, transforms it, changes container contents or clears a field. Look for its field in root readers and custom writers. Keep up to 55 owner and file pairs, depth two or four with serialization evidence. Prefer same-package definitions and skip fan-out above two class files per type. Attach a code path and numerical evidence to each candidate and add up to 200 methods. The type paths approximate ownership. Paths can conflate distinct instances, overshadowed names or different condition branches. Implicit writes in field initializers and generated code can still be missed.

[Primary scoring](atlas/carrier_rank.py) uses **light**. The baseline soft combines state with the earlier field, literal and nearby evidence. Add 0.035 times the weighted field score. Add 0.55 when the symptom concerns serialization and a nontransient container retains a parameter and is passed to writeObject or writeUnshared. The score is independent of the runtime probe, titles and test fixes. Compare to soft on the same input, to the previous selective rule retrained here and to boundary without the small general field boost. Preserve wide, stream, retained and ownership-only controls.

| Development replay | N | Any target before / after | Selective | Soft | Light | Wide |
|---|---:|---:|---:|---:|---:|---:|
| [Second](results/carriers-early.csv) | 97 | 90 / 90 | 23 | 23 | 23 | 23 |
| [Third](results/carriers-late.csv) | 72 | 63 / 63 | 20 | 20 | 20 | 19 |
| [Fourth](results/carriers-fourth.csv) | 37 | 31 / 31 | 7 | 7 | 7 | 7 |
| [Fifth](results/carriers-fifth.csv) | 28 | 23 / 23 | 6 | 8 | 9 | 10 |

Only the design example FELIX-6386 changes the soft hit count under light, moving from 1229 to 1 after the revised training filter. The wide variant also gains FELIX-6180 and loses CXF-1969. No new incident has its first target retrieved. Only 27 of 234 have any candidate writer matching a target. The two Wicket serialization reports show that a custom writeObject rule can miss default serialization.

## Locked test

[89af2ec](https://github.com/moleus/cpg_rca/commit/89af2ec91906c634efb03477330c8432693bb59b) fixed [163 pairs](results/sixth-pairs.csv). The [overlap audit](remote-replay.md#sixth-population) leaves 161 before measuring difficulty. Train once on 308 previous cases (74 study and 234 later). Neither test batch is used to train the other. Extraction was completed before this freeze. Test ranks and strict outcomes have not been used. Report clean strict Top-10 hits with worst ties and missing targets counted as failures. Keep all denominators, raw sensitivity, frame-file exclusion and cause labels assigned after scoring. The threshold remains 80% overall and per mechanism.

## Replay

Use the [source preparation instructions](remote-replay.md), then run the following. For offline replay unpack remote, producer, handoff, gaps, valueflow and carriers archives under W and run the carrier_rank loop with the tracked metadata. Only source extraction and JVM reproduction need external checkouts.

```sh
export PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1
python3 -Bm atlas.raw_frames "$W"
python3 -Bm atlas.persist "$W"
python3 -Bm atlas.observe "$W"
for p in flink zookeeper storm accumulo wicket kylin tajo curator openjpa cxf karaf james-project syncope qpid-jms tika tez flume bookkeeper atlas jackrabbit-oak iotdb ratis giraph oozie logging-log4j2 jena uima-uimaj axis-axis2-java-core myfaces sling-org-apache-sling-engine ofbiz-framework avro felix-dev; do
    python3 -Bm atlas.carriers "$W" "$p"
done
for w in libraries containers; do
    for m in compare snapshot changes verify_remote substance experiment scorecard transfer; do
        python3 -Bm "atlas.$m" "$W" "$w"
    done
done
for phase in early late fourth fifth test; do python3 -Bm atlas.carrier_rank "$W" "$phase"; done
python3 -Bm unittest atlas.test_values atlas.test_carriers
```
