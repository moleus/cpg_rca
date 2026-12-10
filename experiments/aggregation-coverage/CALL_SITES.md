# Call sites and probe cost

This experiment asks two separate questions:

1. Can call counts inside a method show a change that method-entry counts miss?
2. Do those counts improve the existing blind ranking on the suspect build?

The second result need not be positive. The formulas and candidate scope below are fixed before the new run.

## Probe

`CallSiteAgent.java` extends the measurement approach in `MethodEntryAgent.java`. The original agent is unchanged and remains the baseline. Both agents select server classes in `org.opensearch.search.aggregations.*` with the same class loader. Neither agent has a list of symbols from the fix.

The new agent puts one atomic counter before each invocation instruction. It covers virtual, interface, static, special, and dynamic calls. It counts calls to all target packages from the selected callers. A call that throws still contributes one attempt. A counter does not prove that the call returned.

Each site records the caller name and descriptor, SourceFile, source line, invocation ordinal, opcode, and declared callee. A dynamic site also records its bootstrap method. The probe does not resolve the runtime receiver class.

The default counter array has 262,144 slots and uses 2 MiB for counter values. Site strings, transformed bytecode, and JVM objects use additional memory. The old array has 65,536 slots and uses 512 KiB for values. Capacity and transformation errors are persistent snapshot errors. The runner rejects them.

The reset is atomic for each counter, but not for all counters together. Queries run in sequence and finish before export. An idle window checks background activity. The agent listens on container loopback port 6302. Port 6301 remains the method-entry endpoint.

## Fixed inputs and controls

The experiment uses the same OpenSearch 2.14.0 image digest, source revision, 226 documents, and four query shapes as the earlier runs. The source revision is `aaa555453f4713d652b52436874e11ba258d8f03`. Both builds recompile the same two production files. The fixed build applies their changes from commit `9b2ebbdb49621f25ff4bcb7736ce8ce2d281395a`.

Each query follows two complete fixture warmups and a counter reset. Three rounds change query order. Each round includes an idle window. The suspect build must return the original doubled counts for breadth-first with the sibling minimum. The fixed build must return the correct counts for all queries.

The patched comparison groups sites by caller, opcode, declared callee, and bootstrap. It sums counts within each build. It does not match ordinals or source lines across builds, because a patch can change them. This grouping can merge several sites with the same declared edge. The raw sites remain available.

## Blind ranking

Let `B`, `BM`, `D`, and `DM` be counts for breadth-first, breadth-first plus minimum, depth-first, and depth-first plus minimum. The ranker reuses both existing scores:

```text
absolute = abs((BM - B) - (DM - D))
r = ((BM + 1) * (D + 1)) / ((B + 1) * (DM + 1))
ratios = max(r, 1/r) - 1
```

The ranker uses exact fractions. It scores all sites observed in the four query windows. It then takes the maximum site score for each caller method and each source file. Each level reports its own candidate count. Zero scores have no rank. Positive scores use the full best-to-worst interval for ties. The top list includes the complete tie at position ten.

Only suspect counts enter the blind ranking. Patch symbols enter the report after scoring, for evaluation. The fixed build is a control. The aggregation package and query shapes are already specific to this historical case; this is not a blind search over an unknown application.

A symmetric change can remain invisible to the interaction formulas. For example, `[1, 3, 1, 3]` and `[1, 2, 1, 2]` both give zero for both formulas. A changed call count after the fix is not, by itself, a better blind rank.

## Overhead protocol

The overhead job uses one compiled **suspect** `server.jar` for all modes. Using the fixed build would change the amount of application work and confound probe cost.

| Round | First JVM | Second JVM | Third JVM |
|---|---|---|---|
| 1 | No agent | Method-entry | Call sites |
| 2 | Method-entry | Call sites | No agent |
| 3 | Call sites | No agent | Method-entry |

All nine JVMs run in sequence on one Actions runner. Each gets the same image, 768 MiB initial and maximum heap, new index, 1,500 warmup cycles, and 3,000 measured cycles. A cycle contains all four queries. One HTTP client uses a persistent connection. Request caching is disabled. Every reply must preserve the suspect fixture result.

The first run used 100 warmup cycles and 300 measured cycles. Its timed windows lasted only 1.7–1.8 seconds. CPU differences changed sign between repeats. The longer run addresses this observed measurement limit. The pilot data are retained. The ranking formulas and replay protocol are unchanged.

The longer run still has within-block latency drift. Its results describe this fixed warmup protocol, not verified steady-state cost. See the [measured results](RESULTS.md) for all paired values and limits.

The job records every client latency, p50, p95, throughput, server CPU time, RSS, peak RSS, startup time, and snapshot time and size. Linux `/proc` provides CPU time for the OpenSearch JVM, excluding the separate Performance Analyzer JVM and snapshot client. CPU still includes server background work. The snapshot and reset run outside the query timer. Every mode has a pause of at least two seconds after warmup.

Overhead is `100 * (instrumented / no-agent - 1)` within each round. The report retains all three paired values and their median and range. A zero baseline CPU tick delta gives a null ratio. RSS differences include heap and JIT variance. Snapshot time includes Docker exec and client JVM startup. These data describe this small fixture on one runner, not production load.

## Reproduce

The [workflow](../../.github/workflows/aggregation-call-sites.yml) runs local checks, suspect/fixed replay jobs, and the overhead job. It accepts a manual dispatch. The Linux integration steps require Docker, Java 17, and Python 3.11 or newer.

Local checks use only Python and a JDK:

```bash
python3 -m unittest discover -s tests -p 'test_aggregation_*.py' -v
python3 experiments/aggregation-coverage/verify_call_site_agent.py
```

The Java check enables `-Xverify:all`. It checks all invocation opcodes, wide arguments, constructors, recursion, throwing calls, duplicate calls on one source line, stable IDs, reset, concurrent counters, package and loader filters, missing debug data, and capacity failure.

For integration, check out the pinned OpenSearch source into `release`. Use a new work directory and a clean source checkout for each build. The workflow shows the full container command. The preparation and replay commands are:

```bash
bash experiments/aggregation-coverage/prepare_call_sites.sh callsite-result release suspect
# Start the container as shown in the workflow, and set PORT to its HTTP port.
python3 experiments/aggregation-coverage/call_site_replay.py callsite-result suspect --source release
```

The Actions artifacts contain JSON reports, raw TSV snapshots, input hashes, source changes, and logs. A saved report can be recalculated without OpenSearch:

```bash
python3 experiments/aggregation-coverage/call_site_replay.py \
  --analyze suspect.json --output recalculated.json
python3 experiments/aggregation-coverage/call_site_replay.py \
  --compare suspect.json fixed.json comparison.json
```

The overhead command starts and removes all nine containers. It needs a new prepared suspect directory:

```bash
bash experiments/aggregation-coverage/prepare_call_sites.sh overhead-result release suspect
python3 experiments/aggregation-coverage/call_site_overhead.py overhead-result
```
