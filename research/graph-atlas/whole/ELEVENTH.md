# Eleventh intake of pre-fix Apache projects

[Input specification](../eleventh-inputs.md) · [Frozen test transfer](../project-witness.md) · [Independent replay](ninth_replay.py) · [Cohort checks](eleventh_check.py)

These 313 reports are new. The [historical study](PAST-RANKING.md) happened to have the same size. All runs here use JDK 21, without project builds or annotation processing. No Apache test, snippet or user-provided program runs. A hit means that at least one identified edit in the patch is among the first ten methods, counting ties at their worst position. This endpoint measures localization of edits. It cannot certify the cause of the incident.

## Source and input checks

* All 11 Git pins and the hashes of the 313 selected Jira fields were checked. Replaying all 9,540 records gives 747 with recognizable messages, 391 with unique links, 391 meeting chronology and 313 modifying production Java. Both the project funnel and per-issue links matched the frozen files byte for byte.
* The 313 distinct parent trees contain 523,275 regular Java file occurrences. All matched the published manifests. Qpid contributes 110 reports and 259,492 occurrences. The counts include tests, checked-in generated files and repeated content between parents.
* The cloud cache did not have all the first eight intakes. We reacquired 3,285 issue records in batches by key with the original field projection. All available field commitments matched. Seven project histories were available. For the other 52, depth-two Git fetches of the pinned fixes with the blob:none filter supplied both trees and the old blob IDs. This filter applied only to the historical overlap audit. The 313 new parent trees use complete mirrors and every Java blob is read and hashed. The restored history and the previous 395 reports allowed the original Perl checker to reproduce the complete overlap table byte for byte. It checks the prior 3,680 cases plus the independent 9,066-entry catalogue and its 3,356-entry subset.
* SUREFIRE-694 and QPID-8659 are excluded from the clean group. The resulting 311 include 12 reports with an internal repeat. There are 299 without repeats before difficulty selection. Every input remains in the full denominator.

### Parser correction before viewing any new ranks

The historical parser counted LF only. Java also recognizes standalone CR. The old cache gave multiple overloads a common name and line range, aborting both Surefire and Roller. In [the legacy adapter](../atlas/typed.py) we map each isolated CR to a single LF before both indexing and lazy reads for those two repositories. This preserves byte positions, CRLF and all other bytes. Both affected parse caches and their partial feature projections were set aside and rebuilt. The full compiler always reads the original Git bytes. No weights or label rules changed.

[Line ending audit](line_endings.py) scans the affected legacy production inventories. In Surefire 14 distinct blobs contain standalone CR across 32 file occurrences in 14 parents. Eight blobs had duplicate method keys. In Roller 23 distinct blobs appear 51 times in five parents, with three blobs containing collisions. All keys in these files are distinct after conversion. No such file intersects a changed path in the corresponding fixes.

## Reproduction

Use the [eleventh commands](../eleventh-inputs.md) and its W and RUN variables, including the pinned prior and local prerequisites. For parallel prior jobs isolate the compiler output under vars for each active repository. Projection directories, mirrors and the typed cache remain shared, with disjoint report IDs. From graph-atlas after the feature stage and after copying the three intake CSVs, run the following.

```sh
export PYTHONPATH="$PWD:$PYTHONPATH"
for repo in maven-surefire roller
do
  python3 -B whole/line_endings.py "$W" "$repo" || exit 1
done
(cd whole && python3 -B eleventh_check.py --eligibility)
```

### Input availability and frozen population

The [freeze at b5c5704](https://github.com/moleus/cpg_rca/commit/b5c57044e58b9fc643895dc8fddc9f185ce18f02) contains only [eligibility](results/eleventh/eligibility.csv), [root counts](results/eleventh/root-counts.csv) and [intake checks](results/eleventh/intake-gate.csv). The unchanged historical procedure reproduced all 200 control values. Graph generation could run concurrently because it has no access to patch labels or ranks. Full-graph scoring began only after checking the freeze against the remote ref.

[Counting reports with each type of input](results/eleventh/inputs.csv) shows where representation is lost. A logger means a method matched to a recognized message using template words and severity. A stack match uses the Java file stem and method name, with line proximity affecting order. A line frame is a distinct file stem, method name and positive line number extracted from a description, before project resolution. These counts do not measure complete stack traces, separate requests or original event volume.

| Reports | n | Logger match | Stack match | Line frame | Neither prior match | No expanded input | Old pool Top-10 |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 313 | 139 | 185 | 205 | 88 | 72 | 66 |
| Primary | 45 | 45 | 24 | 28 | 0 | 0 | 11 |
| Primary except Qpid | 22 | 22 | 9 | 12 | 0 | 0 | 3 |
| Qpid primary | 23 | 23 | 15 | 16 | 0 | 0 | 8 |
| No repeat, primary | 43 | 43 | 22 | 26 | 0 | 0 | 10 |
| Outside broader frames | 37 | 37 | 16 | 20 | 0 | 0 | 8 |

The prior view takes up to six logging methods and ten stack matches. The expanded view removes both limits and includes line frames. Inputs change in 207 reports including 29 primary reports. Of the 88 without prior matches, only 16 gain an input. A frame need not resolve. All 45 primary reports have a match to a logger by construction. The 80% target requires 36 hits across eight projects. This population cannot estimate performance on unmatchable logs. Jira contains excerpts selected by reporters. Only paired original and exported streams can identify losses in transport. See also the [historical context audit](CONTEXT.md).

### Two compiler recoveries

* JDK 21 crashed in Types.sideCast on seven reduced Qpid receiver projections. The [legacy retry](../atlas/slice_inputs.py) expands the same parent lookup beyond 16 added files only for this exception. [The file audit](results/eleventh/legacy-recovery.csv) shows 56 additions. All original paths in each of 95 projections were retained in order. Only QPID-8106 of the seven belongs to the primary group. Both whole-project views already read all files independently of this projection.
* Missing Log4j types led to an assertion in javac Attr.visitYield in KNOX-3519 and KNOX-3252. We supplied a [type-only declaration](../atlas/knox.py) for org.apache.logging.log4j.Level without members, outside the project. Its source and class digests enter the worker fingerprint. The placeholder cannot resolve actual library behavior. Neither report is primary. A separate diagnostic build of KNOX-3519 matched the prior graph digest. No input Java file was dropped.

Run the graph commands in the [specification](../eleventh-inputs.md) per repository. For Knox use the commands below in place of the ordinary graph worker. They handle all 39 parents, with the type supplement restricted to those two revisions.

```sh
python3 -Bm atlas.knox "$W" prior &&
python3 -Bm atlas.knox "$W" all
```
