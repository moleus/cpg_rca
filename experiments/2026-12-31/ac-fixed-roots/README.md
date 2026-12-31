# AC · Fixed structural roots with native CALL expansion

**Decision — keep the detector independent of the candidate budget.** AC retained all 19 baseline roots across two synthetic programs and passed an exact comparison of their log languages. It recovered T's broader candidate sets and kept all three Parcel log sites visible in the catalog. The existing entrypoint FSM still misses those logs when invoked through Parcel.send. This supports a small, isolated FLOW change for review. Full interprocedural log coverage remains open.

[Patch against the base](fixed.patch) · [Delta after applying T](from-t.patch) · [Checks](results/checks.txt) · [Parcel](results/parcel.json) · [Relay](results/relay.json) · [Timings](results/timing.json)

## The change

Three local snapshots use the same complete DOT graphs and the same depth limit of five.

- **Base** is [f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8](https://github.com/moleus/cpg_rca/tree/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8). It resolves a single full name.
- **T** applies [the native patch at ca2262040aa119410d7d33c56d9c96927edf93a0](https://github.com/moleus/cpg_rca/tree/ca2262040aa119410d7d33c56d9c96927edf93a0/experiments/2026-12-31/t-call-prototype). Both the detector and FLOW use the bounded native targets.
- **AC** restores the original [EntrypointDetector](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/entrypoint.py#L81-L117) and [EntrypointFlow.all_entrypoints](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/flow.py#L254-L264). Their pre-existing degree and ownership rules differ. Each is checked against its own baseline. AC retains T's method construction, expansion and semantic-unit changes. There is no per-fixture root list in the patch. The builder still calls its detector.

The base patch only touches method.py and flow.py. The incremental patch applies to a scratch tree with T's native.patch already applied. [verify_delta.py](verify_delta.py) checks the resulting trees for byte equality. Nothing in this branch changes the active project code.

Every variant uses a maximum of two candidates per call. The base returns at most one. T and AC consume only direct CALL edges to METHOD, keep the original full-name fallback on missing evidence and share the same filters, exact-name preference and lexical tie-break. No BINDING, local REF, ranking changes or new labels were introduced. Candidate maps for T and AC match at every internal call site on both graphs.

## Results

| Program | Variant | Structural edges | Roots | FLOW method entries | FSM states / transitions | Distinct visible / known sites |
|---|---|---:|---:|---:|---:|---:|
| Parcel | Base | 22 | 14 | 32 | 17 / 3 | 3 / 3 |
| Parcel | T | 26 | 9 | 28 | 10 / 1 | 1 / 3 |
| Parcel | AC | 22 | 14 | 37 | 17 / 3 | **3 / 3** |
| Relay | Base | 9 | 5 | 12 | 19 / 20 | 10 / 13 |
| Relay | T | 10 | 3 | 11 | 17 / 20 | 10 / 13 |
| Relay | AC | 9 | 5 | 16 | 19 / 20 | **10 / 13** |

FLOW method entries are summed across root builds. Replaying T's 12 marked Parcel sites against its pinned body observations gave **6/15** matches in 8 returned candidates for the base and **12/15** in 12 for both T and AC. In Relay, the base selects the Sink declaration. Both expansion variants select North.store and South.store, which the new Java driver exercises.

The [Parcel witnesses](results/parcel.stderr) contain three direct implementation runs and three calls through Parcel.send. The base and AC accept each direct one-event word at the correct root. T loses Air and Rail as roots. All three variants reject all three wrapper words. AC reaches two of the implementations from the wrapper in FLOW, but the [FSM extractor](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/finite_state_machine.py#L206-L224) only processes the root semantic graph. The two added reachable caller/log pairs are still invisible there. Catalog visibility and caller visibility answer different questions.

[Relay.java](fixture/Relay.java) is an independent program. Its driver ran zero, one, three and 21 loop iterations, both branch outcomes, a reachable recursive cycle, direct recursion, and a disconnected batch that emits two identical strings from different physical sites. All variants accepted all six [rooted Java words](results/relay.stderr) exactly. Island.ping and Island.pong form a component without a structural root. Alone.pulse is an isolated method. Their two witness runs have no catalog entry, accounting for three unreachable log sites. On the induced rootless graph the real builder returned an empty catalog in each variant. Explicitly expanding Island.ping visited two methods and reported one cycle.

## What equivalence means

[compare.py](compare.py) executes the real loader, template extraction, detector, FLOW, FSM and JSON writers. It compares root IDs, names, order, the full structural edge list and the alternate root API. It stops on an AC log-language or witness regression. The complete serialized FSMs are saved for [Parcel](results/parcel-fsms.json) and [Relay](results/relay-fsms.json).

[language.py](language.py) treats each root FSM as a nondeterministic automaton. All builder start states are initial and the builder's terminal states are accepting. Every transition consumes one event. For each root it runs breadth-first search over reachable pairs of state subsets. Each step checks both acceptance and existence of the current prefix. The search explores every outgoing label on either side until a difference or a fixed point. Missing roots fail independently, including silent roots.

- Physical symbols contain method ID, log call ID and exact template.
- Text symbols use the exact Java literal. The fixture-specific trailing template marker is removed after checking the DOT call text. No fuzzy matching is used.

The base and AC had identical languages and prefixes on 14/14 Parcel roots and 5/5 Relay roots. Each projection explored 17 and 15 reachable subset pairs respectively. This check has no trace-length cutoff. Worst-case subset-pair space is exponential in the combined FSM state count. The comparison intentionally excludes state annotations, hidden execution paths, guard satisfiability, timing and path multiplicity. Log equivalence on these exported automata cannot prove runtime completeness.

**Controls.** Swapping copy and sync on a saved Disk FSM preserves the event multiset, roots, states and transition count. Both projections detect the changed order. A synthetic renumbered state split preserves the language and passes. Other tests cover a changed terminal, a wrong branch join, a lost loop after 40 identical events, collisions between identical messages from different sites, repeated events, empty words and empty catalogs. The saved-artifact checks also accept a 100-tick valid word and reject malformed or incomplete traces.

## Size and runtime

| Program | Variant | FLOW JSON bytes | FSM JSON bytes | Own detector, ms | Same baseline roots, ms |
|---|---|---:|---:|---:|---:|
| Parcel | Base | 260,959 | 15,286 | 206.05 | 229.43 |
| Parcel | T | 204,154 | 9,659 | 187.29 | 279.68 |
| Parcel | AC | 303,649 | 15,372 | 236.35 | 272.87 |
| Relay | Base | 36,482 | 17,927 | 45.01 | 35.33 |
| Relay | T | 34,794 | 16,364 | 43.49 | 59.12 |
| Relay | AC | 42,770 | 18,044 | 57.05 | 48.45 |

Sizes sum the builder's per-root JSON files. Timings are medians of 12 rotated trials per variant after one warmup, on a shared Linux x86-64 cloud CPU. Each includes index creation, FLOW and FSM extraction. The first series also includes detection. The second bypasses detection and passes each variant the original roots. DOT loading, templates, serialization and comparison are outside the timed region. T can look cheaper when it builds fewer roots. With equal roots T and AC run the same expansion code. Variation between them illustrates noise. AC visits more methods than the base. The cap bounds emitted candidates but still requires reading a site's outgoing edges. Existing per-method scans of the graph for CFG and PDG can dominate.

## Verification and reproduction

- All 38 project tests passed in each of the three snapshots.
- The 11 original T tests pass on T. **Six pass and five fail unchanged on AC** at T's shared assertion that the detector follows semantic candidates. This is the coupling deliberately removed here. The runner records each failure and rejects any different failure set. [test_separation.py](test_separation.py) reuses all 11 test bodies with a helper that asserts the declared structural edge separately and retains the original expansion assertions. All 11 pass.
- Nine comparison tests and four independent checks of saved FSMs pass. Everything ran locally. There are no production traces, historical fixes, service inputs or third-party datasets.

From this directory, replay the saved evidence with Python 3.12 and no extra dependencies.

```sh
sha256sum -c SHA256SUMS
python3 -B -m unittest -v test_ac test_results
```

For the repository checks, use a clone of the public fork with the base and T objects available locally. From a standalone archive append `--repo /path/to/cpg_rca` to the Python scripts. If the checkout lacks T, fetch `research/rca-2026-12-31-t-call-prototype` from that fork. Use a fresh scratch directory.

```sh
python3 -B verify_delta.py
python3 -m pip install networkx==3.6.1 pydot==4.0.1 pyparsing==3.3.2
python3 -B reproduce.py /tmp/ac-replay
```

The full run also needs OpenJDK 21 with jdk.compiler and Scala CLI 1.20.0 on PATH. It uses T's pinned Export.scala with Scala 3.9.0, Joern 4.0.722 and Flatgraph 0.1.36. Optional Scala metadata warnings on the Gradle repository did not prevent dependency resolution. The runner verifies regenerated Java stderr, native edges and all DOT statements as multisets after replacing META_DATA.ROOT. It uses the saved graph order for deterministic comparison and writes fresh timings separately.

```sh
python3 -m pip install pytest==9.2.0 pandas==3.1.1 numpy==2.4.6 matplotlib==3.10.9 graphviz==0.21
python3 -Bu reproduce.py /tmp/ac-full --full --suite
```

[Relay DOT](results/export.dot) has 507 nodes, 1,885 edges and [58 native pairs](results/native.tsv). The pinned Parcel graph has 909 nodes, 3,189 edges and 95 native pairs. No source checkout or dependency binaries are redistributed. Use the patches with the referenced project's permissions. These two controlled examples do not measure accuracy on historical incidents or establish safe deployment.
