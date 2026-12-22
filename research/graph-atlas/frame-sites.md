# Which stack sites can be recovered?

[Per-report counts](results/frame-sites.csv) · [Reader](atlas/FrameSites.pm) · [Projection](atlas/frame_sites.pl) · [Tests](atlas/frame_sites.t)

The earlier [method matcher](atlas/diagnose.py) can miss a space before the opening parenthesis or a frame without the leading `at`. A stack can also name a class from a different package with the same filename. The new reader accepts wrapped, spaced and bare frames, requires the package path suffix, source stem, method name and an inclusive line match, and abstains if multiple declarations qualify. It handles named inner constructors and the enclosing name of a lambda. These are source approximations. There is no runtime class identity check.

| Intake | Reports | Existing stack | Would lose entire stack if replaced | Neither method root | Recovered | Of which direct edit | Primary |
|---|---:|---:|---:|---:|---:|---:|---:|
| 15 | 91 | 47 | 25 | 30 | 2 | 1 | 8 |
| 16 | 27 | 16 | 4 | 8 | 0 | 0 | 3 |
| 17 | 81 | 48 | 11 | 15 | 0 | 0 | 10 |
| 18 | 35 | 19 | 2 | 12 | 4 | 3 | 4 |
| Total | 234 | 130 | 42 | 65 | 6 | 4 | 25 |

“Neither” refers to the original logger and stack method lists. The raw expression channel is separate. Of 3,045 accepted frame shapes, 2,164 lack a matching declaration, one is ambiguous and 21 match only a nonproduction declaration. The 859 production matches comprise 820 compact, 21 spaced and 18 bare occurrences, spanning 555 distinct method and line pairs in 524 methods across 94 reports. Keep all occurrences for provenance and append each previously unseen method once. Preserve all original logger, stack and expression observations. Adding raw line triples would discard package identity.

[BCEL-328](https://issues.apache.org/jira/browse/BCEL-328) and [MRESOLVER-413](https://issues.apache.org/jira/browse/MRESOLVER-413) have spaced frames, including a changed method, and had no raw lines. [TUSCANY-1567](https://issues.apache.org/jira/browse/TUSCANY-1567) has a bare frame and an existing raw path. LIVY-571 also names an edit. METAMODEL-151 and MRESOLVER-305 gain method observations without directly naming an edit. A direct match may be incidental. Eleven of the 25 historical primary reports have strict production matches, with zero direct edit matches. These observations do not measure ranking improvement. Keep the historical eligibility and scores fixed.

## Replay

Run from the atlas directory with W pointing to the private input cache. The reader checks the issue field hashes, parent identities and full declaration counts. It keeps unmatched retrieval candidates in the pool audit, excludes them from declaration matching and makes predictions before opening the target and evaluation tables. The ids field lists the first occurrence of each resolved method as id/ordinal/kind/line. The hash covers every accepted TSV row for that issue, including repeats, with UTF-8 and LF and no header. The column named `first` is the one-based index of the first matching declaration in that deduplicated list or zero if absent. It is not the RCA rank.

```sh
set -eu
prove atlas/frame_sites.t
for w in fifteenth sixteenth seventeenth eighteenth; do
  FRAME_SITES="$W/$w-seeds.tsv" perl atlas/frame_sites.pl "$W" "$w" > "$W/$w-sites.csv"
  awk -F, -v w="$w" 'NR==1 || $1==w' results/frame-sites.csv | cmp - "$W/$w-sites.csv"
done
```

For a label-free overlay, set ORIGINALS to the directory of the original compressed root files for one intake. FRESH must be a new directory. All original root receipts are checked before writing. The output is private and can be discarded after comparison. Regenerate the all projection for each changed root set from the full parent and check the same manifest, method order, structural digest, candidate set and preexisting reach before interpreting any changes.

```sh
FRAME_ONLY=1 FRAME_ORIGINALS="$ORIGINALS" FRAME_UNION="$FRESH" \
  FRAME_SITES="$W/$w-seeds.tsv" perl atlas/frame_sites.pl "$W" "$w"
```
