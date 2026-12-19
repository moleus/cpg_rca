# Do frame lines identify the same code in two snapshots?

Follow the file-level [chronology audit](../project-limits.md) with a method and line check for all 215 ninth reports. Use the same first-parent ancestor no later than report creation and the exact pre-fix parent. Verify both commit IDs and the ancestor selection in Git. Neither revision is a confirmed deployment. Work from the frozen observation inputs before joining outcomes. Keep this analysis outside ranking.

* Check all distinct pre-fix logger and stack method IDs in the prospective root cache, retaining each role separately. Parse the two files at the same path with tree-sitter. Compare a unique exact pre-fix path, inclusive range and method name to the same method bytes in the earlier file. Distinguish unchanged files, byte-identical methods in changed files, shifted identical methods, no identical method at that path, absence and ambiguous or unsupported parses. A nonidentical method can be a formatting change or rename. Unchanged bytes do not guarantee unchanged dependencies. Repeated matches are observations within a report.
* Independently look up all distinct projected file stem, method name and line triples in all Java blobs with the same file stem at both snapshots. Preserve missing and ambiguous matches. For unique matches in both, compare the exact path and line bytes and separately the method bytes. File stems lack packages. Count a report once for any unique match and separately for any changed line among matched pairs. Do not equate any source line with a verified stack or executing expression.
* Keep all reports in the inventory, including those without usable frames. Retain no raw message or source text. Summarize paired results at report level. No correction to the held-out scoring rules is allowed.

## Ninth alignment results

All 215 snapshots matched the first-parent selections. The cache contains at least one normalized frame in 159 reports. Across them there are 3,324 distinct triples counted per report. The two snapshots are proxies and cannot determine the actual running binary.

| Within the Java sources | Report-time ancestor | Pre-fix parent |
|---|---:|---:|
| No file with this stem | 2,288 | 2,288 |
| File present, no matching method name | 53 | 57 |
| Name found, line outside all matching spans | 164 | 217 |
| Multiple declarations contain that line | 21 | 19 |
| Unique matching declaration | 798 | 743 |
| Reports with at least one unique match | 149 | 147 |

Absent stems include library and framework code, generated classes, other languages and renamed paths. A missing stem does not measure collection loss. A report-weighted average over the 159 reports with frames gives a 2.93 percentage point increase in the uniquely matched fraction at the ancestor, with a 95% project-resampled interval from 1.10 to 4.30 points. This descriptive comparison has eight projects. The increase of two reports with any match is weak and the exact project sign test gives p = 1.

Of the 741 triples that map uniquely at both times, two switch file paths. Another 94, across 43 reports, point to different line bytes within a file. Ten have identical line bytes but different method bytes. The remaining 635 have identical method and line content. Identical line text may still appear at a different offset.

For a narrower check we required identical method bytes, a unique destination of those bytes in the original path, a line shift and equality of line bytes at the transferred offset. This found 74 shifted locations across 35 reports. In 25 the old line no longer maps uniquely. In the other 49, across 28 reports, the old number still maps uniquely but points to different text. These are potential misalignments under the report-time snapshot assumption. There is no binary version oracle.

For [JSPWIKI-1197](https://issues.apache.org/jira/browse/JSPWIKI-1197), line 287 of [the ancestor](https://github.com/apache/jspwiki/blob/31f539a1fdadc0401af70bb39732c110e128eaea/jspwiki-main/src/main/java/org/apache/wiki/attachment/DefaultAttachmentManager.java#L286-L289) returns the result of listAllChanged. In [the pre-fix parent](https://github.com/apache/jspwiki/blob/7bf6657511dfd7224dcabac2482f6171a21276f8/jspwiki-main/src/main/java/org/apache/wiki/attachment/DefaultAttachmentManager.java#L286-L289) it tests attachmentsEnabled. The original statement is at line 288.

Among 434 candidate logger methods, 286 are in unchanged files and 28 remain identical at the same span in edited files. A further 47 shift without changing, 68 have no identical bytes in the same path and five have no earlier file. Among 1,523 stack candidates the respective counts are 1,215, 56, 137, 110 and three, with two ambiguous earlier matches. These role counts include method candidates from the extraction pipeline and are distinct from raw triples.

[Per-report data](results/ninth/alignment.csv) · [Records](results/ninth/alignment-records.csv) · [Breakdown](results/ninth/alignment-summary.csv) · [Paired contrasts](results/ninth/alignment-contrasts.csv) · [Frame counts](results/ninth/alignment-frames.csv)

Run `python3 -B versions.py "$W"` with the ninth mirrors and root cache, then `python3 -B alignment_stats.py` for the offline audit. The classifier checks Java methods and constructors and treats a declaration with syntax errors as unusable. SHA-256 covers syntax node bytes in each method, excluding preceding comments and outer indentation. The line comparison ignores the line terminator.
