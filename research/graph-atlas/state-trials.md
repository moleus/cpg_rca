# What an extra runtime observation would tell us

The two fixtures replay selected Java fragments with controlled collaborators. Both versions ran twice in independent temporary directories in the cloud. The return fixture has seven inputs per version and the Synapse fixture has nineteen. Repeated outputs matched exactly. [Protocol and limitations](observation-probes.md) · [Independent table checks](atlas/state_trials.t)

| Report | What changed in the fixture | Smallest useful observation for this intervention |
|---|---|---|
| COCOON-2076 | The cached map can outlive its context | Compare the context generation at the cache fill with the one at use |
| WAVE-332 | A local can hold an alias to the subscriber's collection | Compare identities at return and record structural changes before the next iterator read |
| SYNAPSE-887 | The same log pair covers distinct property states | Record the destination key, write operation and whether the previous container was retained |
| SYNAPSE-692 | A previously enabled hook can remain enabled across reuse | Record manager reuse and the flag before and after the assignment |

## Same static path, different outcomes

[Cache state](whole/results/return-trial/cache.csv) · [Wave views](whole/results/return-trial/views.csv) · [Build and output digests](whole/results/return-trial/replay.csv)

In Cocoon the old getter read the bean once in each scenario. The new getter read it twice only when the replacement context had a later startup time. Replacing the context while holding startup time fixed returned the stale object on both revisions. A timestamp alone cannot resolve these two states in this test.

In Wave, only the original personal query returned the subscriber's map by identity. Inserting a third key between the first and second iterator reads raised ConcurrentModificationException there. The all-user path copied data on both revisions and no exception occurred. The new personal query also copied the map. This controlled interleaving shows a local return carrying mutable state across a method boundary. It makes no claim about concurrent updates during the copy.

## Same messages, different results

[Property trials](whole/results/synapse-trial/properties.csv) · [Manager trials](whole/results/synapse-trial/managers.csv) · [Digests](whole/results/synapse-trial/replay.csv)

All 32 property rows have one digest for the two captured messages. In exactly two of 16 paired inputs the final readback differs. They both start with an existing A and add children to A. The parent replaces the value with a list. The fix preserves the container and appends one or two children. Setting a different key or requesting replacement leaves the measured result unchanged. A log-only rule using those two messages cannot identify these inputs. Even the trace of key accesses alone cannot distinguish replacement and child addition with the same destination.

The manager test starts with three states. Only reusing an enabled manager changes the final flag between versions. Reusing an already disabled manager also adds a write, with no change in outcome. Merely seeing a write does not establish that it caused the symptom.

These observations measure a mechanism in reviewed code. No incident inputs, user payloads, scheduling traces or production identities were observed. The fixtures were designed with knowledge of the patches and confer no independent ranking credit.

```sh
prove atlas/state_trials.t
```
