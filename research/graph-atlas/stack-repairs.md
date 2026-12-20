# Which off-stack cases actually name an edited method?

[1,157 reports](results/wrapped.csv) · [Sensitivity counts](results/frame-sensitivity.csv) · [Original frame projections](results/stack-original.tsv) · [Parser](atlas/WrappedFrames.pm)

## Test against source positions

The original 271 builds used the prior links. The later intakes use [a more permissive check](atlas/raw_frames.py) for eligibility, with a different [expression root extractor](atlas/diagnose.py). Check all three layers independently. Preserve the published predictions and eligibility. Use the same frozen ranks for the nested subsets below. These are retrospective sensitivity checks. No change of denominator counts towards the prospective target.

The replay reads the unmodified Jira description, decodes entities twice and recognizes source, unknown-source and native frames, including constructors and common generated lambda names. Compare file stem and method with every edited pre-fix declaration. Count a line contact only if the positive reported line falls inside that declaration. Also check the separate title for an explicit file stem followed by a method name. No title is supplied to the scorer.

The first pass reproduces both frame-contact flags on every one of the 886 later reports. All 44 reports with no method labels remain in the intake. The second pass joins a broken frame starting with an explicit at marker only when the continuation is contiguous, the result parses as a numbered Java frame and the filename agrees with the class or enclosing class. It never joins through a blank line. The unwrapped frame and the old evidence are both retained for exclusion. A same-name match can overexclude overloads or identical stems in distinct modules. Source positions can drift between a deployment and its recorded parent.

| Group | Frozen | No matching method | No matching file | Prior Top-10 on no method | Any receiver path on no method | Bidirectional call reach on no method |
|---|---:|---:|---:|---:|---:|---:|
| Original | 60 | 55 | 44 | 15 | 43 | 54 |
| Ninth | 32 | 32 | 26 | 11 | 18 | 29 |
| Tenth | 41 | 41 | 37 | 12 | 27 | 38 |
| Eleventh | 45 | 45 | 37 | 11 | 17 | 38 |
| Twelfth | 26 | 25 | 23 | 8 | 10 | 23 |

On the 55 remaining original reports, ordering by unrestricted receiver distance gives zero pessimistic Top-10 hits. A policy confined to reachable edits could at most recover 43 reports. Reaching the target would require 44 hits. Across the four later groups the initialized score hits 42 of 143, the hard filter hits 24 and unrestricted receiver paths reach 72. At least 115 hits are required. The corresponding counts when even file contact is excluded are 34, 18 and 58 of 123. A call route can span unrelated methods. Prior refers to the published producer list for the original reports and initialized for the four later intakes. Distance in the table file uses unrestricted receiver distance for the original study and the archived distance score for the later waves.

## Where the old decision fails

Five original strict Flink reports have six contacts with edited methods, each corroborated by a line in the method. FLINK-16262 and FLINK-20944 have generated lambda names for abortTransactions and createClusterClientProvider. FLINK-9842 has two more for handleRequest and uploadJobGraphFiles. FLINK-9458 has a frame with the at marker following the location. FLINK-29816 has restoreInternal at line 690 without the required prefix on that line. FLINK-16262 and FLINK-20944 were both prior hits.

The second pass joins 181 frames in 14 later reports. Of those joins, 169 start on lines 80 characters long. Four reports acquire new method contact, JUDDI-566, MASSEMBLY-49, MRELEASE-663 and MRELEASE-232. Only the last belonged to a frozen primary group. It also names getPomBackup in the title. The [parent method](https://github.com/apache/maven-release/blob/3cc491dfd8142aefff46e5b5cc767615c21ea91c/maven-release-manager/src/main/java/org/apache/maven/shared/release/phase/AbstractBackupPomsPhase.java#L34-L49) dereferences the project file to construct its backup path. The [fix](https://github.com/apache/maven-release/commit/8ef54f62896daf869751a1c02adc23e554d9cd53) handles an absent file and guards the backup check. All 17 repaired frames break at column 80, including getPomBackup at line 38 and deletePomBackup at line 43. The old initialized rank was 153. Treat this as a parsing failure before investigating missing data paths.

## Replay

Set W to the parent of the original Jira pages and the numbered intake directories. The scripts use the existing field digests for the later waves. Only the method, stem and source line projections are kept alongside the per-description hashes. Zero as a projected line means the trace did not give a usable line. The projections are formed before matching any edits.

```sh
prove atlas/wrapped_frames.t
STACK_PROJECTIONS="$W/stack-original.tsv" perl atlas/wrapped_frames.pl "$W" original > "$W/first.csv"
perl atlas/wrapped_frames.pl "$W" ninth tenth eleventh twelfth > "$W/next.csv"
cmp "$W/stack-original.tsv" results/stack-original.tsv
(cat "$W/first.csv" && tail -n +2 "$W/next.csv") | cmp - results/wrapped.csv
perl atlas/frame_sensitivity.pl results/wrapped.csv | cmp - results/frame-sensitivity.csv
```
