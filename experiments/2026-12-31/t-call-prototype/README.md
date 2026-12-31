# T · Carrying native Joern call targets into FLOW

**Decision — keep the patch experimental.** On the new Parcel program, the prototype recovers 12 of 15 observed call-site/body pairs at two candidates per site, up from 6. Changing structural roots at the same time cuts the number of distinct log sites visible in the generated FSMs from 3 to 1. The next controlled comparison should keep roots fixed and require visibility of callee logs from their callers.

[Patch](native.patch) · [Parcel results](results/parcel.json) · [H replay](results/h-replay.json) · [Raw timings](results/timing.json) · [Run record](results/checks.txt)

The patch applies to [moleus/cpg_rca at f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8](https://github.com/moleus/cpg_rca/tree/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8). Only this experiment directory is added to the branch. All executions were local, in disposable snapshots of the pinned tree. The inputs are original synthetic Java and small graph controls. There are no historical incidents, fix labels, service graphs or production traces here. The experiment measures candidate enumeration and a specific failure in log visibility. It cannot establish historical recall or RCA ranking quality.

## What survives ingestion

| Stage on the pinned base | Observation | Prototype |
|---|---|---|
| [DOT loader](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/builder.py#L24-L49) | pydot supplies quoted attributes. The loader strips ID quotes and adds all edges to a NetworkX MultiDiGraph. | Unchanged. The graph already contains direct edges. |
| [EntrypointDetector](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/entrypoint.py#L81-L117) | METHOD → CONTAINS → CALL, then METHOD_FULL_NAME in the internal FULL_NAME index. Roots have no incoming calls and at least one outgoing call. | Use the same ownership and root rule with bounded outgoing targets. |
| [MethodConstructor](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/method.py#L304-L322) | Collect calls from the AST subtree and retain a scalar declaration. | Add a defaulted tuple of distinct direct METHOD node IDs to each CallSite. Keep the original field. |
| [EntrypointFlow](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/flow.py#L308-L334) | Expand by the scalar field. Separate name lookups also occur in all_entrypoints and [semantic units](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/flow.py#L480-L495). | Share the selector across all three. Keep depth, stack and expanded-method guards. The existing JSON lists carry selected names on surviving units. |

The distinction between AST and CONTAINS ownership remains. The two root APIs also retain their different degree rules. Candidate evidence stays on the in-memory CallSite. Exported semantic units can combine multiple sites, so the JSON lists alone cannot identify each candidate's provenance.

[Export.scala](Export.scala) builds a real Joern 4.0.722 Java CPG with base, controlflow, typerel and callgraph overlays. It writes every raw CALL edge to METHOD through `_callOut`, then calls the whole-graph Flatgraph 0.1.36 DotExporter used by Joern's all representation. This uses the frontend and exporter libraries directly. It skips the CLI's extra dataflow overlay. See [JoernExport.scala in the CLI sources](https://repo.maven.apache.org/maven2/io/joern/joern-cli_3/4.0.722/joern-cli_3-4.0.722-sources.jar) and [DotExporter.scala in Flatgraph](https://repo.maven.apache.org/maven2/io/joern/flatgraph-formats_3/0.1.36/flatgraph-formats_3-0.1.36-sources.jar).

[Parcel DOT](results/export.dot) has 909 nodes and 3,189 edges. Only META_DATA.ROOT was replaced with `fixture`. The loader preserved the entire multiset of [95 native pairs](results/native.tsv). H had 955 nodes, 3,039 edges and 77/77 preserved pairs. On both graphs, every marked site had exactly one internal CONTAINS owner and was found by its real AST traversal. Graph statement order can vary between exports.

## Candidate policy

1. Read only outgoing edges labelled CALL from a CALL node to METHOD nodes. Deduplicate by destination ID. The selector checks the actual indexed ID before returning a name. An index collision can drop a target, but cannot substitute a different node for that edge.
2. Keep indexed internal methods, excluding generated names, the caller and methods with direct AST MODIFIER children labelled ABSTRACT. Prefer a concrete declaration matching the field, then lexical full name. Keep at most two per site. This order is deterministic and arbitrary among equally supported implementations.
3. Without native evidence, use the old field lookup. The old positional CallSite constructor works. With direct evidence, never pad from the field, short names, REF or BINDING. If only excluded targets remain, an unknown declaration can still appear in the external-call diagnostics. Explicit stubs cannot promote an unrelated internal method. Incomplete native edges can still displace a correct declaration. Suppressing a self edge keeps it out of expansion.
4. The graphless fallback is a selector compatibility path. The full builder still requires a graph. Deleting all 95 CALL edges before construction reproduced the baseline selections at all 12 sites, method-edge count, roots and measured pipeline outputs.

## Candidate results

[Parcel.java](fixture/Parcel.java) is the only new frontend input. [Observe.java](Observe.java) supplies receiver values separately. The reached body returns its stack frame owner, method and runtime descriptor through a common helper. For recursion the driver uses one recursive step. The delegated supplier body and the self-call remain in the denominator even though the policy misses both. The external Math call is checked for its result and has no expected internal body. [Observations](results/observed.tsv) contain 15 distinct positive pairs and one negative control.

[measure.py](measure.py) reads actual depth-one FLOW entries by via_call_node_id before [score.py](score.py) joins the witnesses. Each caller has only one marked site, avoiding first-visit suppression of shared targets across marked calls. The reference checks derive the bounded set independently from DOT attributes. K=1 and uncapped rows are diagnostics from the ordered eligible pool. Exact counts include empty sets. Returned counts measure actual occupancy under a common ceiling. Extra unobserved candidates may still be feasible.

| Fixture and policy | Matched / observed | Returned | Covered sites | Ambiguous sites | Exact sets |
|---|---:|---:|---:|---:|---:|
| Parcel · field | 6/15 | 8 | 8/12 | 0 | 6/12 |
| Parcel · native K=1 | 9/15 | 9 | 9/12 | 0 | 7/12 |
| Parcel · patched K=2 | **12/15** | **12** | 9/12 | 3 | 9/12 |
| Parcel · uncapped | 13/15 | 13 | 9/12 | 3 | 10/12 |
| H · field | 14/28 | 19 | 19/20 | 0 | 11/20 |
| H · native K=1 | 16/28 | 16 | 16/20 | 0 | 12/20 |
| H · patched K=2 | **19/28** | **20** | 16/20 | 4 | 13/20 |
| H · uncapped | 20/28 | 21 | 16/20 | 4 | 14/20 |

Parcel gained at four sites, tied at eight and lost at zero. The base and override of Desk.fee both survive. The inherited call names an external LateDesk.record stub but reaches Desk.record via its native edge. Both Seal implementations survive. Air and Rail take the two Route slots, leaving Van out. Object and String overloads remain separate. Supplier.get has only an external native target. A local METHOD_REF points at Label.ready, which would require a separate inference.

The [H replay](https://github.com/moleus/cpg_rca/tree/bb886b7aa730f79e17cef41607927ffea70118df/experiments/2026-12-31/h-cpg-semantics) regenerates the graph and reuses H's pinned execution witnesses. It gains at four sites, ties at 16 and loses at zero. H's direct policy returned 25 candidates for 19 hits. This patch removes five abstract declarations while retaining those hits. H's 25/28 **hits** required subtype BINDING and local METHOD_REF inference. Those are derived links outside this patch. H and Parcel are reported separately and were both designed to probe dispatch.

## Root selection can hide logs

Three implementations write different log literals. The real builder created all entrypoint artifacts without errors. [controls.py](controls.py) swaps one consumer at a time in disposable snapshots. The standard [coverage metric](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/eval/coverage.py#L25-L53) counts a log as reachable when its method appears in FLOW and visible when its CALL ID appears in an FSM transition.

| Detector | FLOW | Roots | Distinct reachable / visible logs across roots | Reachable / visible from Parcel.send |
|---|---|---:|---:|---:|
| Original | Original | 14 | 3 / 3 | 0 / 0 |
| Original | [Patched](results/old_entrypoint.json) | 14 | 3 / 3 | 2 / 0 |
| Patched | [Original](results/old_flow.json) | 9 | 1 / 1 | 0 / 0 |
| Patched | Patched | 9 | 3 / 1 | 2 / 0 |

Air.send and Rail.send acquire incoming edges and cease to be roots. Van.send remains a root only because it falls outside the cap. The [FSM extractor](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/finite_state_machine.py#L206-L224) uses the graph of the entrypoint. Its segment records Air and Rail as direct methods, but their logs never become transitions from Parcel.send. Changing only FLOW is the safer comparison for further research. A candidate cap used to rank bodies is a poor basis for deciding which methods have no callers.

There is a second limitation. All 12 Parcel call IDs survive in serialized assignment units. All 20 marked H calls occur inside returns and **none** survive as call IDs on serialized units, on either snapshot. The [existing return merger](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/flow.py#L694-L750) replaces return units with a fresh node. Their callees can still appear in FLOW's discovery sequence. Preserving individual return anchors and modeling callee transitions are separate changes.

## Cost and limits

[bench.py](bench.py) warms each variant once and alternates their order for 11 paired samples on one Linux x86-64 cloud machine (4 CPU quota, 16 GiB memory limit). Entries are medians in milliseconds per operation. The same parsed graph is shared by the two snapshots. GC runs before measurements. Initialization and detection use 10 iterations per sample, FLOW uses one and synthetic collection uses three. See [all samples and counts](results/timing.json). Parsing, Joern startup, JVM execution and file I/O are excluded. Single DOT parse times are recorded separately in the run log.

| Operation | Base ms | Prototype ms |
|---|---:|---:|
| FLOW index initialization | 0.48 | 1.11 |
| Structural detector | 1.40 | 3.97 |
| FLOW for 12 fixed Parcel callers, depth 5 | 163.09 | 195.56 |
| 256 sites × 1 outgoing target | 1.05 | 3.64 |
| 256 × 4 | 1.18 | 5.83 |
| 256 × 32 | 1.33 | 27.79 |
| 256 × 256 | 1.08 | 145.82 |
| 1,024 × 4 | 7.49 | 28.78 |

Fixed-root FLOW visits 27 versus 34 method entries across independent builds, with about 20% higher median elapsed time. The benchmark includes additional useful work. Synthetic rows isolate call-site extraction and selection after indexing, using the same concrete methods at all sites. Their output saturates at two names per site while reads keep growing. These are noisy local measurements, with no speed or scalability guarantee.

For M indexed methods, indexing concrete bodies scans at most M nodes plus their outgoing adjacency, taking O(M + E_method) time and O(M) extra space. The old selection used expected O(1) hash lookup per call. For C sites, let D be the sum of *all* outgoing degrees of those CALL nodes, U the sum of distinct direct METHOD endpoint counts per site and K the cap. The extra extraction and selection work is expected O(C + D + U log(K+1)), linear for K=2. This assumes ordinary hash costs and bounded name lengths. Stored IDs take O(C + U) space, with O(K) selection space per call beyond deduplication. Repeated evidence resolution in FLOW and semantic construction adds a constant factor. The existing call-site sort still costs O(C log C). Each expanded method also scans the graph for [CFG](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/method.py#L325-L345) and [PDG](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/method.py#L518-L535). For R reached methods those passes alone can cost O(R(V+E)). A per-site cap does not bound the full reachable set.

## Reproduce

Use Python 3.12 and Git with the exact base commit available locally. Run from this directory. The archive can be unpacked separately with `--repo /path/to/cpg_rca`. Use a fresh output directory for each run. The runner extracts only code and tests via git archive, checks the patch, applies it to scratch copies and compares the deterministic JSON to the saved measurements.

```sh
python3 -m pip install networkx==3.6.1 pydot==4.0.1 pyparsing==3.3.2
python3 -B reproduce.py /tmp/t-parcel-local
```

The above uses the saved whole-graph DOT, pre-export native pairs and runtime observations. It runs [11 controls](test_native.py) including duplicates, absent graph, old constructors, external stubs, conflicting evidence, recursion, depth, multiple calls sharing a target and REF-only decoys. For the project tests and full regeneration use the following in a virtual environment. The H ref is needed only for `--full`. Run the fetch from a checkout with the public fork as origin.

```sh
python3 -m pip install pytest==9.2.0 pandas==3.1.1 numpy==2.4.6 matplotlib==3.10.9 graphviz==0.21
git fetch origin research/rca-2026-12-31-h-cpg-semantics
python3 -B reproduce.py /tmp/t-parcel-full --full --suite --bench
```

Full regeneration uses OpenJDK 21.0.13 with the compiler module, Scala CLI 1.20.0 on PATH, Scala 3.9.0, Joern 4.0.722 and Flatgraph 0.1.36. Maven Central and the Gradle release repository serve the pinned dependencies. Scala CLI may report missing optional Scala metadata on the Gradle repository. Both exports completed using the declared dependencies. The H run reads only the Java fixture and saved observations from commit `bb886b7aa730f79e17cef41607927ffea70118df`. The timing run can be selected independently via `--bench`.

The 38 original project tests passed on each snapshot. The full rerun reproduced the two comparison JSON files and both mixed controls byte for byte. Timings are intentionally excluded from equality checks. [SHA256SUMS](SHA256SUMS) records the source, diff and evidence. The archive contains no project checkout or third-party binaries. The patch is specific to the pinned source and grants no additional license to it.
