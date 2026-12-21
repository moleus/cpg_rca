# A logging method that passed the remote filter

**MRELEASE-618 changes the method that emits two accepted INFO lines.** Its historical worst-tie rank goes from 13 to 1 if that method is promoted. This would count as an apparent gain on a remote report. Keep the original result, flag the report for sensitivity analysis and give the data-flow algorithm no credit for this gain.

## From observation to source

In this [pre-fix source](https://github.com/apache/maven-release/blob/fb6409145a57401a3c2e4fb2430c01d29b140319/maven-release-manager/src/main/java/org/apache/maven/shared/release/phase/AbstractRunGoalsPhase.java#L60-L95), line 71 logs the goals before execution. Both literals around the dynamic argument match observations 32 and 42 of 71 in order. Neither observation names the owning class or file. The configuration names a non-default POM and the nested build later expects the default filename. The [patch](https://github.com/apache/maven-release/commit/8aa4c11fd73ae0a2abf17289f31521a87263c005) passes the configured POM filename to goal execution. The INFO line establishes that the phase ran. It does not expose the missing argument or identify the failure by itself.

The [historical matcher](atlas/diagnose.py#L18-L47) rejects an unnamed two-word phrase even when supplied with both words. This is a sufficient obstacle for this template. The first rejected intermediate representation was not preserved. The [logger replay](whole/LOGGER.md) only recognized additional calls inside methods with an existing logging role. Both views in the [saved target table](whole/results/logger/targets.csv) show no role, 48 expression positions, no unrestricted receiver-inclusive path and a mixed call distance of two. A complete method inventory cannot correct a missing observation in this step.

## Controls

[All five assessed Maven Release reports in the difficult subset](results/short-owner.csv) contribute 717 Java paths, 530 distinct source objects, 275 log entries and 5,452 candidates. Two unassessed reports are outside this review. The [probe](atlas/short_owner.pl) verifies each parent manifest, source object and input digest. It searches every Java path for a standalone, one-line severity call with two literal fragments, one variable and an optional first argument. It requires two distinct alphanumeric words of at least four characters each and a nonempty value between exact fragments. The first severity must agree. A unique matching site and unique enclosing production method without a prior log role are required for promotion. Repeated entries count separately. The existing score and pessimistic ties apply within each tier.

- All five snapshots contain a matching source pattern. Four log entries in three reports identify that phase. Only MRELEASE-618 edits it. The other four ranks remain 63, 153, 7 and 55.
- Swapping each log with each other report from the same project still promotes a method in 12 of 20 ordered pairs. Two swaps still pick the changed method for MRELEASE-618. This recurring event is weak evidence of a fault.
- [Tests](atlas/short_owner.t) reject the wrong severity, missing or inverted suffixes, empty values, ambiguous matches and already recognized owners. This narrow text scan can miss multiline expressions and can match text inside a block comment. Validate broader owner changes against compiler locations before using them to define a new evaluation set.

This review was prompted by a known miss. It changes no frozen scores or eligibility records. The other cases need their own owner checks.

## Reproduction

Use the [twelfth intake layout](twelfth-inputs.md) with the pinned Maven Release repository and matching Jira pages. Start in this directory.

```sh
perl atlas/short_owner.pl "$W/twelfth" --objects > "$W/short-blobs" &&
git -C "$W/twelfth/maven-release.git" fetch --no-tags --no-write-fetch-head \
  https://github.com/apache/maven-release.git --stdin < "$W/short-blobs" &&
TWELFTH_INPUTS="$W/twelfth" prove atlas/short_owner.t
```

Once the mirror is populated the replay is offline. The same test without the environment variable checks the synthetic controls and saved tables.
