# Object ownership on eight new projects

**The frozen light score retrieved a changed method in the first ten for 7 of 21 difficult reports. Six hits include a substantive change.** The [freeze](https://github.com/moleus/cpg_rca/commit/36d2b30069da38c3502810b4cdd714145b228c85) preceded scoring. The threshold is 17. The ownership signal added no hits and the previous selective rule scored eight.

## Where the losses occur

The [population](results/carriers-population.csv) has 163 reports, 161 after [overlap checks](remote-replay.md#sixth-population). Java parsing agreed on all 570 changed spans in those 161. Another 404 of 1,318 hunks fall outside method spans. Eight reports have no mapped target and 78 have no resolved logger. Twenty modify a logging method, 12 share a file and two have a direct neighbor. Of 41 remote reports, 25 pass the older stack filter. The relaxed frame detector also excludes OFBIZ-1198, 2823, 3026 and 4263. The two repeated symptoms have no effect on the difficult set. All [25 reviews](sixth-reviews.csv) were assigned after scoring and remain hypotheses about the patches.

| [Sensitivity](results/carriers-summary.csv) | N | Any target retrieved | All retrieved | Missing | Ranked below ten | Top ten | Top ten with substantive changes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Frozen | 21 | 19 | 15 | 2 | 12 | 7 | 6 |
| Outside all frame files | 17 | 15 | 13 | 2 | 10 | 5 | 4 |
| One target | 13 | 11 | 11 | 2 | 8 | 3 | 3 |
| One target outside all frame files | 12 | 10 | 10 | 2 | 8 | 2 | 2 |

UIMA-5556 offers 84 chances for a match. In [JENA-1136](https://github.com/apache/jena/commit/0fa0e515f2) the ranked method obtain only reformats text. The new deleteOnExit operation is in takeLock. Treating every touched method as a cause would give false credit here.

[Per incident](results/carriers-audit.csv), 18 have a target in the prior pool, 19 after producer extraction, and 19 after each subsequent expansion. A field path exists for some candidate in 17 reports but reaches a changed method only in LOG4J2-311. None has the specific serialization trigger. Ownership alone scores zero. Light and soft succeed on exactly the same seven. Relative to selective, soft loses OFBIZ-2928 and adds nothing. [Paired counts](results/carriers-contrasts.csv) provide no evidence that light improves the ranking. The FELIX-6386 result does not transfer here.

## Two retrieval failures

* [JENA-1236](https://github.com/apache/jena/commit/a1c0532c8e4bab166048adcab132b59590dd6f73) reports loading, stopping, restarting and querying. The matched logger is QueryIteratorCheck.dump. Stack evidence points to TupleLib.triple. The fix adds synchronization before transaction commit in DatasetGraphMapLink. A traversal confined to the query sees a consumer in another process lifetime. The [report-time comparison](results/drift.csv) finds the pre-fix method unchanged at the same lines.
* [OFBIZ-2139](https://github.com/apache/ofbiz-framework/commit/d9fe893119d78c1531a3a6f300513d55a9f8e8e6) has a generic RequestHandler error in the extracted log. The report supplies the ISO timestamp and describes a SOAP round trip. That value is absent from the log input. The report predates the fix by more than 17 years. The 2026 converter file was absent on the [2009 first-parent snapshot](https://github.com/apache/ofbiz-framework/tree/8ed72242d93dbc443dd7294b778d08f1393f8e2e). The conversion logic then lived in ObjectType.simpleTypeConvert.

[The JVM probe](atlas/timestamp.py) runs the original timestamp branch from the early revision, later full convert methods and each version's date format helper. The harness supplies a typed caller and exceptions, using the default format and US locale. Each of three fresh JVMs per version checks seven inputs in UTC and GMT+03:00. Both older parsers reject UTC and offset instants. The fix accepts both as the same instant. Zone-free ISO still fails, SQL timestamps and plain dates still pass, and the 2009 parser rejects whitespace which the later converter trims. [All 42 conditions](results/timestamp.csv) are recorded. This isolates parser behavior under JDK 21. It does not recreate a running SOAP deployment or supply an extra prediction.

## How much does version drift explain?

For [526 reports](results/drift.csv), use the parent itself when its commit time precedes the report. Otherwise select the first reachable first-parent commit at or before the report time. Compare each pre-fix inclusive method span at the same path and allow a line shift. Whitespace, comments, renames, clock skew and deployment branch choices can affect this proxy. The report does not identify a running build. No fix commit predates its report. Four independent cases lack an ancestor in this history.

In the [original 271](results/drift-summary.csv), all target texts match for 208, some for 32, and none for 31. In the later 255 those counts are 213, 15 and 23 with the four unknowns kept separate. Even the 213 fully matching cases have only 42 hits. No attempt is made to attribute the misses to time alone.

## Sequential record

The [updated ledger](results/through-six.csv) applies the new frame exclusion to the earlier populations, keeps their original blind ranks and appends the sixth test. It combines five successively frozen procedures. It is not a test of the latest model on 255 fresh tickets. Among 26 projects contributing difficult reports there are **53 hits, 43 missing targets and 159 ranking misses**. There are 52 hits on substantive code. Only 16 of 121 single-target cases outside frame files succeed. The [breakdown](results/through-six-summary.csv) includes 12/70 conversion and schema cases, 5/32 lifecycle cases and 2/13 concurrency cases. The conversion pool already loses 15 of 70 before ranking, making 56 hits impossible at its current coverage. No result here establishes an upper bound for a different source of evidence.

## Replay

Follow the [frozen procedure](carriers-protocol.md#replay). In a clean directory, unpack the numeric archives under W. Use the checked-in metadata and review files. Ranking recreated five score tables and four numeric archives byte for byte. Run the following in the project directory.

```sh
python3 -Bm atlas.carrier_report
python3 -Bm atlas.through_six
python3 -Bm atlas.drift "$W" summarize
python3 -Bm unittest atlas.test_carriers
```

With the full source mirrors and report caches, regenerate the time audit and run the three-version JVM probe.

```sh
python3 -Bm atlas.drift "$W"
python3 -Bm atlas.timestamp "$W"
```
