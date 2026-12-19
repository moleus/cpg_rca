# A byte count can locate the writer outside the failing stack

In [FLINK-10204](https://issues.apache.org/jira/browse/FLINK-10204), the reported exception is an unexpected tag, 127. The parent stack projects to two overloads of deserialize in [StreamElementSerializer](https://github.com/apache/flink/blob/505dca174128ebb3bf765778ee36d58f680d6a1e/flink-streaming-java/src/main/java/org/apache/flink/streaming/runtime/streamrecord/StreamElementSerializer.java#L138-L248). The failing branch at line 219 tests the next tag. Its throw site cannot tell us whether the tag is actually a tag.

| Role in the parent | Lines | Payload after tag 3 | Bytes |
|---|---|---|---:|
| Serialize | 187–192 | long, long, long, int | 28 |
| Copy | 157–160 | long, int, int | 16 |
| Deserialize | 215–216 and 242–243 | long, long, long, int | 28 |

The writer stores the timestamp, lower and upper parts of the operator ID and a subtask index. Even though the copier matches every read with a write, it consumes only the timestamp and the lower part. The next input byte belongs to the upper part. A reader of an isolated copied record would instead run out of bytes. With further output it could consume bytes from the next record. Without the runtime buffers we cannot identify which sequence produced the reported exception.

The [change](https://github.com/apache/flink/commit/89609881c1fa66294713bbb307e9bdfd03e57d9c) replaces one int transfer with two long transfers. It separately changes equality in LatencyMarker. Only the copy method is identified by the layout check. The report title already names it. Neither the title nor the narrative is used to select the method.

## What was measured

The [detector](atlas/StreamLayout.pm) joins literal operations by a common marker within the same outer class. It requires a writer, an observed reader and an unobserved, tag-forwarding copier. It looks at braced, fixed-width branches, requires the recognized readers and writer to agree and checks byte counts. Its lexical rules miss aliases, nested classes, helpers, variable-length encodings and some control-flow shapes. They cannot establish object identity, type resolution or which branches executed. Equal sizes can still hide a field-order error.

The [replay](atlas/project_streams.pl) checks each selected Git blob and reads only files with a projected frame, separately from complete-tree construction. All reports stay in the [denominator](results/project-streams.csv). The original 271 use the same first ten projected methods as the original graph. Across 165 reports with frames, this covers 1,194 distinct report-method pairs in 709 report-file pairs. The two later development cohorts contribute 73 reports, including 38 with frames, 397 method pairs and 175 file pairs. The algorithm proposes before joining edits.

There was [one proposal](results/project-streams.tsv) across 344 reports, the example used to develop this check. It disappears on the post-fix blob. The other 343 reports provide zero additional confirmations. This is a retrospective mechanism check. It cannot be counted as an independent Top-10 gain.

## Counterexamples and replay

The [synthetic controls](results/stream-bytes.csv) use big-endian integers and a following watermark with tag 2. At the old offset, a deliberately chosen high byte of 127 returns 127. A high byte of zero looks like a valid tag. A high byte of 2 even matches the intended next tag at the wrong offset. With a 28-byte copy the cursor lands on the actual marker in all three cases. A four-byte status payload remains aligned. These inputs are constructed, with no inference about the real operator ID.

Use the [original](original-graph.md) mirrors directly under W and the [later](ninth-inputs.md) mirrors under W/ninth and W/tenth. No project code runs.

```sh
ATLAS_STREAM_CACHE="$W" prove atlas/stream_layout.t
perl atlas/project_streams.pl "$W" "$W/streams.tsv" > "$W/streams.csv" &&
cmp "$W/streams.csv" results/project-streams.csv &&
cmp "$W/streams.tsv" results/project-streams.tsv
perl atlas/stream_bytes.pl | cmp - results/stream-bytes.csv
```
