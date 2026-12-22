# How much could perfect selection among old rankings recover?

For the 145 difficult historical reports, [the recorded orders](recurrent-results.md) include a direct route to a Top-10 hit for 52 reports if a selector can consult the answers. Separately, a positive deep_receiver route exists to at least one labelled method in 58 reports. Give the selector every one of these 58 for free, even when a route is ambiguous, traverses uncertain edges, or does not carry the incident's value. Count a report once. Keep the earlier labels and worst tied ranks throughout this diagnostic.

| Historical set | Reports | Needed | Best of old lists at 10 | With free routes | At 100 with free routes | Depth needed with free routes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Difficult | 145 | 116 | 52 | 92 | 111 | 163 |
| Archive disjoint | 101 | 81 | 39 | 58 | 76 | 200 |
| Single edit | 63 | 51 | 19 | 34 | 44 | 322 |
| Conversion | 40 | 32 | 14 | 28 | 31 | 142 |

The last column assigns a rank of zero to reports with a route, then finds the smallest historical cutoff that covers the required number. This bounds only selection between complete old orders with the measured route bonus. Mixing candidates, adding evidence or changing their order can exceed it. All columns use hindsight. None is an independent result.

Among the 34 reports with neither a route nor an old Top-100 hit, 27 have a mixed call connection, 18 have at least one target in the old retrieval pool and 19 have only one labelled edit. A larger call radius alone cannot explain the failures. The [case table](results/path-rescue-cases.csv) and [breakdown](results/path-rescue.csv) preserve the distinctions. The groups overlap.

## A local buffer with a missing external operation

In [DRILL-1948](https://github.com/apache/drill/commit/30769783ec22503d4ab0265da0b449df46a856fd) the parent contains 1,600 Java paths and 18,119 declarations. Method 10253 has a mixed distance of five, no recorded receiver route and a best historical rank of 1,033. Neither ColumnChunkIncPageReader nor CompatibilityUtil appears in the recognized frames. The imported parquet.hadoop.util.CompatibilityUtil implementation has no matching Java file in the pinned tree.

The caller creates a local ByteBuffer view at the expected compressed length on line 146. Line 147 passes it to getBuf. BytesInput.from then consumes the full requested range for decompression. The [parent and child check](atlas/page_read.t) reproduces the entire file change by wrapping that single call in a loop while the buffer has remaining capacity. If the operation advances only part way, the original code can consume a range that has not been filled. The loop depends on progress or an exceptional exit. The [binary check](page-contract.md) follows the missing call into two pinned dependencies and tests the consequences of copying more bytes than were read. The incident's actual input and branch are unknown.

A local reference can expose mutable storage to another method. An analysis should track the view, possible mutation via an argument, a progress check and the later consumer of the same range. Linking every external argument to every subsequent read would also link read-only operations. Track possible writes separately and test against read-only, unrelated-buffer and no-progress controls before using this evidence for ranking.

## Replay

From the atlas directory, set W to the mirrors root. The source checks require the intake 14 report and Git mirror.

```sh
perl atlas/path_rescue.pl | cmp - results/path-rescue.csv
perl atlas/path_rescue.pl details | cmp - results/path-rescue-cases.csv
FOURTEENTH_INPUTS="$W/fourteenth" prove atlas/path_rescue.t atlas/page_read.t
```
