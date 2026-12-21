# Do other reachable expressions touch the edit?

**On the eight held-out reports, no selected start touched an edited line.** Searching every saved positive expression finds contacts on two reports. Every saved chain for those contacts connects an argument in one file to a return at a different call site in another file. No start is adjacent to a pure insertion on the eight. This check uses the fixes **after evaluation**. The [registered result](FIFTEENTH.md) remains one Top-10 hit in eight.

[Per edit](results/fifteenth-contacts/targets.csv) · [Summary](results/fifteenth-contacts/summary.csv) · [Search coverage](results/fifteenth-contacts/graphs.csv) · [Chains, gzipped TSV](results/fifteenth-contacts/chains.tsv.gz) · [OODT-7](results/fifteenth-contacts/oodt.csv)

## All 403 keys in 91 reports

A cell gives edited keys and distinct reports in parentheses. The arrow goes from the selected start to any eligible start including the selected one. Keep the 12 reports without an edit key in the denominator. The old-side test uses deleted or replaced lines. For a pure insertion after line g, the separate proximity test accepts g or g+1 within the method. These outcomes can overlap. Of the 403 keys, 22 have no old-side change and 83 have at least one insertion site.

| Root list | Search | Old-side contact | Old-side contact with no detected call conflict, any start | Beside insertion |
|---|---|---:|---:|---:|
| Limited | Values | 40 (16) → 89 (33) | 82 (31) | 7 (7) → 17 (15) |
| Limited | Receiver | 59 (18) → 120 (37) | 106 (35) | 10 (7) → 26 (18) |
| All | Values | 42 (16) → 90 (33) | 83 (31) | 7 (7) → 17 (15) |
| All | Receiver | 61 (18) → 121 (37) | 107 (35) | 11 (8) → 27 (19) |

The two lists use the same available evidence. Limited (`prior`) keeps at most six logger and ten stack methods. All (`all`) removes those caps. Removing the limits on matches adds no report with an old-side contact in either mode and loses none. It adds receiver proximity to an insertion in HOP-3942. [Earlier text loss](ROOT-RETENTION.md) acts before these limits. Neither comparison estimates the fraction of a running application's events present in Jira.

Only the six positive expression kinds from [Whole](Whole.java) count, at distances 1 through 24 inclusive. P has no owner ID. Require one exact numeric method and a single enclosing numeric range at the expression's file and line. Keep overlapping starts in the audit and withhold credit even if one range is narrower. Six keys in four reports have overlaps, including two selected starts per view and mode. UNOMI-113 loses one previously counted selected line contact in each combination. The historical all-root counts are 43 and 62 before this filter. A start on the same line can refer to a different expression. Multiline expressions can start outside the edit.

## The eight reports and 20 keys

Both root lists give the same contact counts. Values reach 10 edited methods, receiver reaches 11, each covering five reports. None of their selected starts touches an old line or borders a pure insertion. No range ambiguity occurs here.

| Report | Keys touched out of edited keys, values | Keys touched, receiver | Eligible expression starts, values / receiver | Starts without a detected conflict |
|---|---:|---:|---:|---:|
| HOP-4059 | 2 / 9 | 4 / 9 | 4 / 32 | 0 / 0 |
| HOP-4489 | 1 / 1 | 1 / 1 | 2 / 2 | 0 / 0 |
| Other six combined | 0 / 10 | 0 / 10 | 0 / 0 | 0 / 0 |

**OODT-7** rose from rank 61 to 7. The retained start is call 82230 at line 61, 15 steps from the log. All four searches also contain local 82257 at line 69 and read 82268 at line 72 for `binPath`. The latter reaches the log in 20 steps. It passes the argument to `origPath` in PathUtils, then returns to call 82230 on lines 61–62, where the program sets `workingDirPath`. These are [separate invocations](https://github.com/apache/oodt/blob/496915f43ce717c218ecccbe904bae8c07d52964/metadata/src/main/java/org/apache/oodt/cas/metadata/extractors/ExternConfigReader.java#L61-L79). No positive expression starts on line 79 where [the fix](https://github.com/apache/oodt/commit/e574ac08cba9d976ea1bffdf51d9b1e683e5750b) trims the path before escaping spaces. Finding the method or even the same variable name does not trace the changed value to this log.

## How to read the evidence

* The [scan](fifteenth_contacts.py) verifies the archived gzip hashes, graph receipts, all 364 P counts against S and the published counts, parent links, depths, root equality and node inclusion across modes. It checks all 1,071,811 positive R witnesses for the two modes against expression kind and distance. Across 182 graphs, 14,201,702 P records include 21,998 roots and 12,332,379 positive expressions. Counts repeat points across lists and modes. This tests the saved trees against their own receipts. It cannot discover an edge missing from the original extraction.
* Recompute the same [hunk intervals](fifteenth_lines.py) from pinned local blobs and require the earlier diff hashes, selected points and transfers. Each chain records one saved route for a selected start, contact or OODT probe. P records one successor per node. Other possible routes from the same start cannot be ruled out. `other_old` and `other_gap` count eligible starts besides the selected one. `gained_*` counts newly covered keys. A report might already have another key covered.
* Pair argument and return transfers as nested calls, stopping at stores and loads as in [Detail](Detail.java). The saved points lack invocation IDs. Flag different files or an argument line outside every matching invocation's argument span in the pre-fix syntax tree. Missing spans in the same file remain unknown. The [graph builder](../runtime/VariableGraph.java#L275-L286) also adds a direct operand edge from an argument to its own call. A shortest path through the callee and back to that very call would have a shorter alternative. This helps explain why balanced transfer pairs are uncommon in the saved shortest paths.
* Among 3,527 retained chains, 296 have a flagged pair. Of 350 pair occurrences, 278 differ by file and 72 fail the argument span check. The remaining 3,231 chains have **no paired transfer to check**. Thus `unrefuted_*` means absence of this particular contradiction. It cannot verify runtime feasibility, request identity, arithmetic or cause. No counts here are ranking improvements.

## Replay

From the atlas directory, the first command uses only the published tables and the Python standard library. The unit tests use the lab Python environment. The full scan additionally needs the existing packed or restored streams, local Git objects, zstd, tree-sitter and tree-sitter-java. Use the same environment as the [alias audit](END-ALIASES.md), set LAB to the lab root and RUN to a fresh output directory. No Apache program or graph build is involved.

```sh
python3 -B whole/check_contacts.py
(cd whole && python3 -Bm unittest test_fifteenth_lines test_end_aliases test_rank_limits)
(cd whole && python3 -Bm unittest test_fifteenth_contacts)
python3 -B whole/fifteenth_contacts.py "$LAB" "$RUN/contacts"
diff -r whole/results/fifteenth-contacts "$RUN/contacts"
```
