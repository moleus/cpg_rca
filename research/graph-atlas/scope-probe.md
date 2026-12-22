# Do parallel source trees hide real edges?

A [coverage check](distant-coverage.md) identified two concentrations of failures. This paired diagnostic uses the same pre-fix files and the same observations under three conditions. It leaves all original graphs, scores, target labels and source paths intact. No application is built or started.

* Reconcile the original all-root graph from its recorded file, method, root and graph identifiers.
* Compile the same inventory together, adding the [coverage visitor](whole/Coverage.java), [variable checks](whole/VariableCoverage.java) and [call observer](whole/OrderProbe.java). Synapse was originally processed without the coverage visitor. The JDO baseline already includes it. Require the exact historical JDO graph digest and distances.
* Repeat the instrumented build with the same files partitioned by visible source layout. Keep every non-scratch Synapse file together. Group scratch by the first directory below scratch, taking one more directory for the separate asankha trees. For JDO, group top-level directories ending in 11 and 20 by that suffix, keeping other paths together. All files and declarations must appear exactly once. These directory rules are hypotheses about source layout. They do not reconstruct the class path deployed in production.

Use all five Synapse reports in the 228-report historical set including the nearby control SYNAPSE-1015. Use JDO-246 separately because of its two conformance-test labels. For each file check the declaration and explicit invocation counts. Compare individual source calls by path, start, end and syntax kind. Report how many remain absent, resolve to a different source method, acquire a symbol or lose one. Resolve the same method coordinates including duplicates and require equal root roles. Count variable trees, graph mappings, bound and unbound accesses in each condition. Keep a union of reachable method identities and report new and lost paths separately. We never splice walks from incompatible compilations. The observation sets and method labels are unchanged.

The [probe](atlas/scope_probe.py) first checks an example with two declarations of the same top-level class and a control where the packages differ. It recompiles only the lab observer in temporary storage. Replaying the historical cases requires the original cached mirrors, observations and streams described in [route replay](whole/ROUTE-REPLAY.md). Set OLDW to the work directory containing eleventh and thirteenth and LAB to the archive root.

```sh
export PYTHONPATH="$PWD:$PWD/whole" RUN="$OLDW"
ATLAS_INTAKE=eleventh python3 -Bm atlas.scope_probe "$OLDW" "$LAB" /dev/shm
ATLAS_INTAKE=thirteenth python3 -Bm atlas.scope_probe "$OLDW" "$LAB" /dev/shm
```

The probe will record hashes, site transitions, aggregate coverage and edit distances. The replay has no ranking objective. Even a recovered edge has to match a feasible invocation and carry evidence that distinguishes the edit from unrelated methods.
