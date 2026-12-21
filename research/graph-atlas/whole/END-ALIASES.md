# Do mismatched end lines hide declarations?

The seven saved method unions contain **18,087,148 candidates in 1,534 reports**. A prior-only row has an ID starting with `u`. Exactly 139 rows have that form. Of these, 104 have no numeric declaration sharing the exact path, starting line and method name. The other 35 have one numeric match and one prior record including all previously matched records. None of those candidates already has a prior score. No ambiguous groups occurred. The [tests](test_end_aliases.py) cover multiple declarations, competing prior records, exact matches and previously occupied candidates, including a zero score.

[All prior-only keys and numeric matches](results/end-aliases/aliases.csv) · [Coverage by wave](results/end-aliases/coverage.csv) · [Replay](end_aliases.py)

The candidate table keeps both identifiers and original names per match. A blank numeric ID indicates that no declaration matched. The count of prior rows includes the old record itself. Each numeric method is considered even when it has no prior score. Multiple matches would produce multiple rows with the same old ID. Automatic linking requires a unique record on each side, differing only in the end line, with no prior value on the numeric side. These are potential aliases. A recovery in the parser can alter the meaning of the span.

Of the 35 pairs, two occur in wave nine, 32 in wave fourteen and one in wave fifteen. The saved R records show positive expression counts for 32 pairs. No pair has a positive distance in either value or receiver mode in the all-roots view, even without the depth bound.

There is only **one edited prior-only key**, in REEF-200. The original `u1` identifies `LibLoader.java:92-190 loadCLRBridgeDLL`. Numeric method 71 ends at line 107. Both spans contain the [changed line 96](https://github.com/apache/reef/blob/4f0ecf499989be903298e7993d9474041741f9ef/lang/java/reef-bridge-java/src/main/java/org/apache/reef/javabridge/LibLoader.java#L92-L107). The latter record contains 42 expressions and has no positive path. It lies outside the primary cohort.

| Coverage in the seven waves | Exact | With diagnostic aliases |
|---|---:|---:|
| Mapped in union | 5,479 | 5,479 |
| Unique numeric declaration | 5,478 | 5,479 |
| Numeric method with expressions | 5,447 | 5,448 |
| Reports with a declaration and reports with an expression, each | 1,457 | 1,458 |
| Edited methods reached by values | 1,715 | 1,715 |
| Edited methods reached by receiver paths | 1,952 | 1,952 |

The 240 primary reports contain 59 prior-only keys including 11 potential aliases and no edited prior-only keys. All original rankings, keys and coverage tables are unchanged. The diagnostic only asks how many targets could be assigned a declaration. It does not merge candidates or remove competitors.

Run from the atlas directory with LAB pointing to the existing cloud cache root. The [reader](stored_graphs.py) accepts restored streams under `$LAB/ninth/w/prospective[-WAVE]/graphs-all/` or the retained packed copies. The three published tables per wave suffice for matching and path distances. Expression counts on numeric candidates require R rows from saved graphs. Gzip SHA-256 values are checked against the published graphs.csv. Where a graph is packed, the reader checks the decompressed bytes and regenerates the original gzip in memory for verification. This requires zstd, matching Python and zlib versions and the existing Python environment.

```sh
(cd whole && python3 -Bm unittest test_end_aliases)
python3 -B whole/end_aliases.py "$LAB" "$RUN/aliases"
diff -r whole/results/end-aliases "$RUN/aliases"
```
