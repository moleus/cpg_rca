# Why a full source inventory can still miss a cause

The [frozen intake](whole/results/eleventh/intake-gate.csv) includes 45 primary reports across eight projects. The old pool contains 77 of 171 labeled methods. At least one survives in 39 reports and every label survives in 25. The old Top 10 hits 11, including 8 in 23 Qpid reports and 3 in the other 22. Even perfect reordering within that pool would need to get 36 of the 39 represented reports right to reach 80% overall.

The [review ledger](eleventh-reviews.csv) records hypotheses for 45 reports. I read the linked changes and summaries for 44 and retained QPID-8477 as unassessed. Five labels are uncertain, including a change to the reporting of connection errors and a change to trace conditions. All five stay in the denominator. The [group audit](results/eleventh-intake-reviews.csv) is diagnostic. The ranker has no access to the labels or change notes.

## Three small causal checks

The [controls](results/eleventh-controls.csv) test implications of specific pre-fix and post-fix Java expressions with synthetic inputs. The [script](atlas/qpid_controls.pl) verifies those expressions in the pinned Git blobs before evaluating the examples. These are models of positions, comparison results and schedules. They do not execute the projects or establish which inputs occurred at runtime.

**[QPID-6968](https://issues.apache.org/jira/browse/QPID-6968) — why 65?** The [decoder](https://github.com/apache/qpid-broker-j/blob/9268bd1b991a03fef7d9e738f120d81945c743d1/common/src/main/java/org/apache/qpid/codec/AMQDecoder.java#L150-L175) marks the stream, looks ahead at the body size, resets it and reads the type. The [input object](https://github.com/apache/qpid-broker-j/blob/9268bd1b991a03fef7d9e738f120d81945c743d1/common/src/main/java/org/apache/qpid/bytebuffer/QpidByteBuffer.java#L880-L904) saves a relative position in an instance field but writes it directly to the absolute buffer cursor. With eight header bytes and relative mark zero, the next byte is the initial A in AMQP, decimal 65. This matches the reported unsupported type. The corrected formula reads 1. Both agree at offset zero. With offset eight and mark eight, the old read yields a legal but wrong type 1 where 8 was expected. A detector that looks only for out-of-range values would miss this case. The prior retrieved the right method at rank 1,541.

**[QPID-8130](https://issues.apache.org/jira/browse/QPID-8130) — a callback hidden behind a library sort.** The trace reports getLogFileDetails at line 130. In the [parent](https://github.com/apache/qpid-broker-j/blob/e8efe5624d5459a45bd10a887dfaa97ee55f9069/broker-plugins/logging-logback/src/main/java/org/apache/qpid/server/logging/logback/RolloverWatcher.java#L118-L131), that line belongs to getFileDetails. The sort is at 123. The comparator held in a static field at lines 46–51 narrows a long difference to int. At 2³¹ milliseconds the two comparison directions both give a negative result. At 2³² they both give zero for unequal dates. The corrected comparison preserves date order in all four controls. A sign error is sufficient to explain inconsistent ordering. No particular TimSort run is guaranteed to throw. Prior rank 726.

**[QPID-3498](https://issues.apache.org/jira/browse/QPID-3498) — an ordering constraint.** [The parent](https://github.com/apache/qpid-broker-j/blob/a2e71e69c10bd0e41ae143833c8570cbbca4643d/common/src/main/java/org/apache/qpid/transport/network/io/IoNetworkConnection.java#L55-L59) starts the receiver R before the sender S. A receive callback C is possible after R. This permits RCS and RSC. Reversing the starts permits only SRC under the same three-event model. It rules out a callback before the sender is started, without guaranteeing that the sender is ready. The first related label in the old pool ranks 1,058.

## Which observations can constrain a path?

* The [log table](results/eleventh-observations.csv) contains 351 retained lines in the 45 reports and 299 distinct lines when deduplicated within each report. [Five reports](results/eleventh-names.csv) contain a changed file stem, three contain a qualified name, and none matches the tested logger prefix pattern. In 32 reports the changed file is outside the broader stack and its stem is absent from log lines. The old ranking hits 5 of those 32.
* [Five UUIDs](results/eleventh-opaque.csv) repeat on distinct unambiguous lines across three reports. None has two different parsed clock values. Such tokens alone cannot justify deleting other paths based on a supposed request order.
* [Git time alignment](results/eleventh-versions.csv) compares 97 modified Java paths in the primary group against the latest first-parent snapshot found by the recorded report time. Of these, 73 have identical blobs, 23 differ and one path is absent. QPID-8130 has the same file at both dates, so switching to that snapshot would leave the frame mismatch in place. The deployed binary remains unknown. Outside the primary group QPID-1 has no earlier snapshot and is counted as unknown.

## Reproduction

Use the [eleventh cache](eleventh-inputs.md) with the pinned Git objects and Jira fields. The observation checks validate the issue digests, production file counts and log counts. The three observation tables for the tenth intake also reproduced byte for byte with this version.

```sh
perl atlas/project_observations.pl --eleventh "$W" 5 | cmp - results/eleventh-observations.csv
perl atlas/project_observations.pl --eleventh "$W" 5 --names | cmp - results/eleventh-names.csv
perl atlas/project_observations.pl --eleventh "$W" 5 --opaque | cmp - results/eleventh-opaque.csv
perl atlas/project_versions.pl "$W" 14 eleventh | cmp - results/eleventh-versions.csv
perl atlas/ninth_gate.pl --reviews --eleventh whole/results/eleventh | cmp - results/eleventh-intake-reviews.csv
perl atlas/qpid_controls.pl "$W" | cmp - results/eleventh-controls.csv
```
