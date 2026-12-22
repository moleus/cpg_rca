# Which Synapse patches actually change behavior?

[Per-edit checks](results/synapse-effects.csv) · [Pinned inputs](results/eleventh-pairs.csv) · [Reachability and ranks](results/strict-depth.csv) · [Reproducer](atlas/synapse_effects.pl)

Four Synapse reports in the historical difficult group have six mapped edits. Only one report reaches Top 10. Two reports concern logging itself. One concerns shutdown and one concerns an update to a property. Keep all four in the original evaluation. These interpretations use the reports and the fixes after scoring.

| Report | Nearest mixed call walk | Best registered rank | What changed |
| --- | --- | ---: | --- |
| [SYNAPSE-131](https://issues.apache.org/jira/browse/SYNAPSE-131) | None | 497 | Remove an extra header message and name the script return value in a trace |
| [SYNAPSE-136](https://issues.apache.org/jira/browse/SYNAPSE-136) | None | 139 | Log certain connection closures at debug level |
| [SYNAPSE-692](https://issues.apache.org/jira/browse/SYNAPSE-692) | 3 | 5 | Disable a competing shutdown hook for reused managers too |
| [SYNAPSE-887](https://issues.apache.org/jira/browse/SYNAPSE-887) | None | 78 | Preserve the existing property when inserting a child and clarify a configuration error |

## Diagnosing the missing paths

**131.** The report quotes both changed messages. Neither quote survives the frozen line parser. The worker name precedes the severity and there is no timestamp. The 21 other accepted lines do not substitute for these two observations. The header method has two reporting paths and the fix removes one. The script change makes a boolean easier to interpret. A study of off-stack behavior should retain a separate tag for reporting-only edits.

**136.** The accepted line names ServerHandler. The decorator in LoggingNHttpServiceHandler uses the wrapped object's class to choose its logger at line 49. The IOException overload at lines 67–70 logs the message. The other overload uses a similar template. The fix treats a forcibly closed connection as a possible keepalive closure. It does not repair the connection. The report establishes the exception text but cannot establish which peer ended the connection or why.

**692.** The stack shows shutdown already in progress during hook removal from ListenerManager.stop. The old code disables a separate manager hook only inside the branch creating a manager. Moving that call past the closing brace also covers a manager obtained from the configuration. The discriminating runtime observations would be the returned manager's identity and hook setting before startup, then that same identity at shutdown. The trace alone leaves the earlier branch unknown.

**887.** PropertyMediator records setting Action at default scope. EnrichMediator logs entry and exit through traceOrDebug at lines 73 and 93. The body calls Target.insert at line 87. In the property branch at lines 137–139, the pre-fix code replaces the property with the source list. The patch reads the previous object, converts it if needed, appends the child when requested, and writes the container back. The added test sets a property, calls the mediator, then checks the parent and child names on readback. The other edited method improves a configuration error. The report supplies the property, so that edit is a poor explanation of this symptom.

A log of the envelope before and after the operation is a different observation from reading back the named property. The caller's two constant strings carry no property value. A useful trace would connect context identity, property key, old and new object identity, operation, child count and the later read. This review checks source, configuration, logs and assertions. No deployed execution or execution of the upstream regression test is claimed.

## Controls

[The four-way check](atlas/wrapper_probe.py) will compare original observations, adding the caller as a logger, recognizing the traceOrDebug wrapper, and doing both. Run each with the full graph and the main-tree view of [the scope diagnostic](scope-probe.md). Retain every other source tree in that diagnostic. Check the actual invocation's binding and hold every graph and site digest fixed within a scope. A direct call can become visible even when the value remains unobserved. This single caller is selected after reading the report and cannot count as new independent evidence.

```sh
ELEVENTH_INPUTS="$CACHE/eleventh" prove atlas/synapse_effects.t
perl atlas/synapse_effects.pl "$CACHE/eleventh" | cmp - results/synapse-effects.csv
export PYTHONPATH="$PWD:$PWD/whole" RUN="$OLDW"
ATLAS_INTAKE=eleventh python3 -Bm atlas.wrapper_probe "$OLDW" /dev/shm
```

The first two commands use the original Jira pages and bare mirror. The last requires the eleventh scope run and the historical cloud work directory. The CSV counts specific signatures per edit, including the two caller messages for the insertion. Case ranks repeat across edits and must be counted once per report. See the [observation probes](observation-probes.md) for controlled runtime and source checks.
