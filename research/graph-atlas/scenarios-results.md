# Seventh evaluation — variable paths and parent tests

The [frozen score](https://github.com/moleus/cpg_rca/commit/cd978b19e589aecc4327e5a479608af3d18c387d) found a changed method in ten for **20 of 58** hard cases (estimated 34.5%). V6 light found exactly the same 20. The development improvement did not transfer. The 80% target requires at least 47 hits here.

## Where the losses occur

[Ten projects](remote-replay.md#seventh-population) contributed 246 pairs. MNG-4035 duplicates a normalized symptom. The [clean census](results/scenarios-population.csv) has 14 unmapped reports, 111 without a resolved log anchor, 28 logger hits, ten in the same file, two adjacent and 80 remote. Of the 80, 59 survive the first stack test and 58 survive the broader frame test, which also removes MNG-8229. Raw and clean strict cohorts coincide. Eight projects supply those 58. The estimate is conditional on a resolved anchor and a mapped method.

The independent Java parser agrees on all 984 target spans in the clean set. **890 of 2,536 diff hunks fall outside method boundaries.** Agreement on spans cannot establish method-level causality.

| Stage | Reports with at least one target |
|---|---:|
| Initial retrieval | 49 |
| After producer expansion | 50 |
| After handoff | 55 |
| Value matching, carrier expansion, test expansion | 55 at each step |
| All annotated methods retrieved | 45 |
| Top-10 with worst ties | 20 |
| Top-10 after requiring a substantive method change | 20 |

The [per-report audit](results/scenarios-audit.csv) identifies three retrieval failures. MNG-4518 normalizes JVM version components. MNG-6636 handles missing source locations in the reporting model. MNG-8469 changes interpolation precedence. The other 35 misses occur at ranking. [Outside all frame files](results/scenarios-summary.csv) there are 19/49 hits, or 12/29 when only a single method changed. With exactly one target regardless of file, the score is 13/35.

## Does the graph explain the result?

In the 58 cases, tests directly call a changed method in seven. A lexical write-before-read pairing reaches one of the proposed target methods in zero cases. The reverse order also gives zero. The [order controls](results/scenarios-contrasts.csv) change no Top-10 decisions, and the stronger weight loses four. A test sequence lacks trustworthy production ordering.

All 58 have at least one log or frame seed. Only 28 have any remaining candidate with a backward path and only four have such a path to a changed method. The paths in [slices-test.zip](slices-test.zip) include the following.

| Report | Evidence | Rank with direct tests → with slices |
|---|---|---:|
| HUDI-3521 | Two deserializer-name field writes feed class lookups. The fix changes the representation sent to configuration. | 6 → 2 |
| WW-3558 | A URL classifier result controls a branch in another file. | 2 → 2 |
| WW-3950 | A list returned by readUrls reaches a local variable in the caller. | 84 → 45 |
| ARIES-1567 | A constructor writes beanFactory. The missing refresh step in that constructor is absent from the parent graph. | 9 → 3 |

Only two reports have a changed field writer. No target is reached from a logging call alone by this slice. No sign-specific update reaches a target. The path can identify a useful method while pointing at a different statement than the edit. The [59 patch reviews](seventh-reviews.csv) are retrospective. Build dependencies score 1/10, checkpoint state 1/9, conversions 3/14 and validation/configuration 9/12. The small groups cannot support a stable per-mechanism success claim.

## HUDI-1200 — losing data between calls

The [patch](https://github.com/apache/hudi/commit/e4931744ebcb6380ec967636213c406fd80a735f) removes one blank line in CustomKeyGenerator.getPartitionPath and removes transient from KeyGenerator.config. The blank line creates the sole method target, ranked 188. This remains a miss. The declaration is a different kind of target.

The [probe](runtime/KeyProbe.java) compiles seven unchanged Hudi sources per revision, including the inheritance chain and TypedProperties. Spark, Avro, annotations and unrelated helpers use [stand-ins](atlas/transient.py). Configuration key names are synthetic. The record helper returns the selected field name. Java serialization, the constructor chain and the failing dereference execute on the JVM. Each revision ran in three fresh JVMs with identical [results](results/transient.csv).

| Intervention | Parent | Fix |
|---|---|---|
| Direct call, or call on original after copying | OK | OK |
| Deserialize once or twice | NullPointerException | OK |
| Restore the lost field after reading | OK | OK |
| Explicitly erase it on an unmodified object | NullPointerException | NullPointerException |

Both graphs connect KeyGenerator's constructor assignment on line 48 to the instance field on line 44, the inherited read in CustomKeyGenerator, the SimpleKeyGenerator parameter and its dereference on line 35 column 17. The stream descriptor omits config before the patch and includes it afterwards. A round trip replaces the receiver. Following the original write across that boundary without checking the descriptor gives the wrong answer.

The reproduced stack is SimpleKeyGenerator:35, CustomKeyGenerator:129, BuiltinKeyGenerator:75. The [reported](https://issues.apache.org/jira/browse/HUDI-1200) middle line was 128. The deleted blank line shifts this location. This isolates a sufficient failure mechanism. Neither the deployed revision nor the reporter's serializer has been established. The probe was designed after reading the patch, so it contributes no ranking credit.

## Cumulative evidence and replay

[Six prospectively evaluated scores](results/through-seven-summary.csv) on different batches give **73/313** (estimated 23.3%) on 34 projects with strict cases, 72 substantive, 46 retrieval misses and 194 ranking misses. The outside-file sensitivity is 61/263. These are historical decisions by different models. Achieving 80% on these 313 would require 251 hits. The [ledger](results/through-seven.csv) preserves the failures.

Follow [the frozen instructions](scenarios-protocol.md#replay). The archived features regenerate all six ranking tables and seven feature packages byte-for-byte. The report command validates candidate masks, pools, witnesses and aggregates from the archives. The JVM experiment additionally requires the Hudi repository and cached report from the source preparation step.

```sh
python3 -Bm atlas.scenario_report "$W"
python3 -Bm atlas.transient "$W"
python3 -Bm unittest atlas.test_scenarios
```

The shared column in the frozen ranking tables is a control rank. The separate carrier_shared flag in the audit is reconstructed from the carrier archive. The older v6 report retains its original column names.
