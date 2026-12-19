# Seventh freeze — what survives after a call returns?

The [variable audit](variables.md) found an off-stack decrement on the same Java object before a later snapshot. Two methods can communicate through a field long after the first invocation returns. A pre-existing test might also relate a writer to a reader in a different class. Evaluate those predictions on the same difficult population as [v6](carriers-protocol.md).

## Locked procedure

Use all 329 earlier strict reports for training, with the wider frame exclusions from v6. Score both groups of [ten disjoint projects](seventh.json) together, with no retraining between groups. [Provenance and duplicate rules](remote-replay.md#seventh-population) leave 245 of 246 pairs before difficulty selection. Keep raw sensitivity, exclusions, all unanchored reports, coverage at each pool, worst-tie Top-10 including retrieval failures, substantive changes, outside every reported frame file, single-target results and retrospective causes. No easy same-logger, same-file, immediate-neighbor or visible-frame credit. Goal remains 80% overall and per mechanism. Extraction preceded this freeze. Seventh ranks are unexamined.

1. Retrieve up to 40 [parent tests](atlas/scenarios.py) by symptom and stack terms with at least two matching terms. Resolve their calls using receiver evidence or a downweighted unique name and arity. Include the strongest 240 new candidates, still excluding the old masks and parsed frames. A call in a test supplies evidence of possible use. Lexical order in a test does not establish receiver identity, branch order or production execution.
2. Select [parent Java files](atlas/slice_inputs.py) using six log anchors, ten frames and five more distinct files from log or exception features. No roots means no slice. Run [javac](runtime/VariableGraph.java) without annotation processing. [Search backwards](atlas/slice_features.py) up to 24 edges from frame expressions and log calls. Preserve competing paths. When tracing a failing check, prefer observed callers for its formal parameters. This restriction applies only to the check feature. Diagnostics and omitted files travel with each record. One training case, TIKA-4739, triggered a compiler assertion on a switch expression with an incomplete classpath. Isolate that file by batch bisection and record its exclusion. Abort on unrecognized errors.
3. Primary score **upstream** uses v6 light plus 0.07 times the direct-test feature (strongest call plus 0.3 times strongest typed call plus 0.1 times log1p of summed strength). Add 0.075 times the sum of path, 0.35 computation, 0.15 logger, 0.35 check or throw, 0.45 field write and 0.2 cross-file features. Each feature takes the maximum of 4/(3 + distance) over its matching paths. New candidates start at zero prior strength. [All controls](atlas/scenario_rank.py) are diagnostic, including direct tests alone over light, forward and reversed test order, and sign-matched versus opposite updates. No target methods, titles, fix data, later regression tests or JVM probe inputs enter these new features.

## Development only

| Progressive evaluation | Strict | Light | Direct | Ordered | Reverse | Upstream |
|---|---:|---:|---:|---:|---:|---:|
| [Second](results/scenarios-early.csv) | 97 | 23 | 23 | 22 | 22 | 25 |
| [Third](results/scenarios-late.csv) | 72 | 20 | 21 | 20 | 20 | 21 |
| [Fourth](results/scenarios-fourth.csv) | 37 | 7 | 7 | 7 | 7 | 7 |
| [Fifth](results/scenarios-fifth.csv) | 28 | 9 | 9 | 9 | 9 | 9 |
| [Sixth](results/scenarios-sixth.csv) | 21 | 7 | 7 | 7 | 7 | 7 |

Upstream gains TEZ-682, OAK-2815, OAK-716 and OOZIE-3219 over light, loses FLUME-286. Only the two Oak cases cross the threshold when adding slices to direct. There are 16 reports with a path to any target, nine field writers and one checked writer. None has a target with an identified sign matching the symptom. In [FLINK-10482](atlas/test_scenarios.py), a design case outside those 255, the sign distinguishes both decrementing methods from the increment. No incident gains its first retrieved target from test calls. The stronger ordered bonus falls to 52/255. These comparisons informed the choice of score.

## Replay

Follow the [seventh population commands](remote-replay.md#seventh-population) and earlier preparation. For offline scoring extract the remote, producer, handoff, gaps, valueflow, carriers, scenarios and slices ZIPs into W. Use the committed results metadata and run only the phase loop below. Set the environment as in earlier protocols.

```sh
export PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1
for p in flink zookeeper storm accumulo wicket kylin tajo curator openjpa cxf karaf james-project syncope qpid-jms tika tez flume bookkeeper atlas jackrabbit-oak iotdb ratis giraph oozie logging-log4j2 jena uima-uimaj axis-axis2-java-core myfaces sling-org-apache-sling-engine ofbiz-framework avro felix-dev; do
    python3 -Bm atlas.scenarios "$W" "$p"
done
for group in training test; do
    python3 -Bm atlas.slice_inputs "$W" "$group"
    python3 -Bm atlas.slice_features "$W" "$group"
done
for w in engines tooling; do
    for m in compare snapshot changes verify_remote substance experiment scorecard transfer; do
        python3 -Bm "atlas.$m" "$W" "$w"
    done
done
for phase in early late fourth fifth sixth test; do python3 -Bm atlas.scenario_rank "$W" "$phase"; done
python3 -Bm unittest atlas.test_scenarios
```
