# Values and persistence on five new projects

[0f60137](https://github.com/moleus/cpg_rca/commit/0f601378757b32e44ad3e9e4d74d2926a5cbeb4b) fixed the model and denominator before scoring. **7 of 29** strict cases have a method in ten, an estimated 24.1%. State finds the same seven. Five have no candidate, 17 miss by ranking. Reaching the target would require 24 successes, every retrievable case in this sample. The answer remains a pre-fix method touched by the repair.

## Stage audit

Of [169 clean reports](results/values-population.csv), 5 have no mapped target and 64 lack a resolved anchor. The remaining categories are 17 logger, 14 same file, 4 adjacent and 65 remote. Removing 36 with a decoded frame match leaves 29. Javac and the source index agree on all 554 matched method spans. 424 of 1,363 diff hunks fall outside method spans. This agreement does not establish true runtime coverage.

| [Strict population](results/values-summary.csv) | N | Any target retrieved | All targets retained | State | Selective |
|---|---:|---:|---:|---:|---:|
| Clean | 29 | 24 | 20 | 7 | 7 |
| Outside every frame file | 22 | 17 | 14 | 5 | 5 |
| Related Jackrabbit, separate | 7 | 7 | 6 | 3 | 3 |
| Raw including related | 36 | 31 | 26 | 10 | 10 |

The original pool and producer slice each cover 23 of the 29. Handoff gets 24. The value search adds no newly covered strict ticket. [All 29 have some exact fragment](results/values-audit.csv). Seven have a fragment in a changed method. Twelve have a distinctive match and nine have exactly one. Only one distinctive match reaches a target, FELIX-1847. Two candidates qualify there, so the primary rule withholds promotion. Diagnostic soft spreading gains that ticket (14 to 8) and QPIDJMS-49 (12 to 2) with [two-sided paired p = 0.5](results/values-contrasts.csv). The prespecified primary stays unchanged. Two reports in the entire [215-case JVM check](results/factory-coverage-evaluation.csv) mention the serialization exception. Neither type matches the probe table. No strict case benefits.

[Review notes for all 36](fifth-reviews.csv) describe hypotheses based on summaries, failure context and changed lines. Felix contributes 21 clean cases and four hits. Tika contributes three hits in three cases. Neither James case makes the pool. In JAMES-3026 a catch-all SMTP exception handler sees heap exhaustion. The repair touches 26 JPA methods. The line carries no allocation or retention history. FELIX-6180 changes how an executor captures a logger in its constructor, long before the failure. FELIX-6817 involves a content path populated while its revision closes. A type-correct call graph can still miss the schedule, instance and lifetime.

## A test of the persistence boundary

FELIX-6386 ranks **1129**. The report shows a read of state.ser failing with unexpected block data. The [parent Config constructor](https://github.com/apache/felix-dev/blob/e8fbf5bae0b736e187f603ae05d5b2ebeafb7973/configurator/src/main/java/org/apache/felix/configurator/impl/model/Config.java) retains its Dictionary argument. State inherits a map of ConfigList from AbstractState. Each list can contain a Config. Custom writeObject methods traverse that chain and preserve the concrete class of the dictionary. The [patch](https://github.com/apache/felix-dev/commit/532788d81e2f63f487b2da98678d7b5df13a3126) copies the entries into a Hashtable.

[The experiment](atlas/persist.py) compiles six unchanged model sources and the corresponding cm.json OrderedDictionary into separate class paths, with no framework stubs. Each writer runs in a separate JVM. Two independent readers open the **same bytes**, with and without cm.json available. SHA-256 is checked after each read. A second intervention changes the caller's dictionary after construction. Each combination is repeated three times on Corretto 21.

| [48 reads](results/persist.csv) | Dictionary implementation visible | Implementation absent |
|---|---|---|
| Parent, OrderedDictionary | 6 succeed | 6 fail with StreamCorruptedException and unexpected block data |
| Parent, Hashtable | 6 succeed | 6 succeed |
| Fix, OrderedDictionary | 6 succeed | 6 succeed |
| Fix, Hashtable | 6 succeed | 6 succeed |

All readable parent runs after mutation see the changed value. The repaired instances keep the original string. This tests shallow ownership only. Missing class visibility suffices to produce the exact failure on an intact file. We do not know the reporter's class loader configuration. This retrospective test cannot add a hit. It identifies what to measure on successful pre-runs — the concrete classes crossing a persistence boundary and which earlier assignments retained those objects.

## Cumulative check and replay

[Four separately frozen procedures](results/through-five-summary.csv) produced 46 hits in 237 strict incidents across 20 projects with eligible cases. Of 191 misses, 42 were missing and 149 were retrieved below ten. Outside every frame file the sequence has 37 hits in 200. Conversion has 10 in 64, concurrency 1 in 12, lifecycle 4 in 29 and coordination 5 in 28. These are historical outcomes of different models. None establishes 80% generalization. [Ticket ledger](results/through-five.csv).

Follow [the protocol](values-protocol.md). With the committed result inputs and numeric archives a clean offline replay reproduced four rank tables, both value ZIPs, the fifth gaps ZIP and six audit tables byte for byte. The persistence intervention separately requires the pinned Felix repository.

```sh
python3 -Bm atlas.persist "$W"
python3 -Bm atlas.value_report
python3 -Bm atlas.sequence fifth
python3 -Bm unittest atlas.test_values
```
