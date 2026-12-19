# Portable input checkpoint for the eighth evaluation

The [scoring freeze](receivers-protocol.md) is fe1ecfb6da5fd59319e492476be67dce16b3a2a4. The [completed replay](receivers-results.md) and [test features](receivers-eighth.zip) are now available. The [28 reviews](eighth-reviews.csv) precede the full raw-frame exclusions. Preserve all [200 reports](results/eighth-pairs.csv) at input, including two normalized symptom duplicates and 55 with no file seed. Use only the prespecified subset for the primary score.

## Inputs

* [Source bundle](eighth-parent.zip) contains 2,231 unmodified Java files selected by the slice and ancestor rules for 145 reports. The [tab-separated manifest](eighth-files.tsv) gives issue, upstream path and Git blob ID in compiler order. For each issue join the [parent table](results/eighth-pairs.csv) by key and use repository apache/REPO at the parent commit. For every path the Git object ID from that commit matched the file on disk. The bundle preserves the original headers. See upstream/ISSUE/index in the bundle for the locations of each included Apache LICENSE and NOTICE.
* [Frame projection](eighth-frames.json) contains only file stem, normalized method and line matching the ten retained stack candidates. Synthetic frame syntax makes this readable by the existing root matcher. Constructors use their class name. Other class qualifiers, report text, paths on the extraction host, timestamps and runtime values are absent. This projection is for receiver and virtual root selection only. The earlier features still use the original reports as specified in [source replay](remote-replay.md#eighth-population).
* The two groups include the existing remote, producer and handoff inputs. Five further archives hold per-report numerical features and witnesses. Carrier filenames from the raw stack are hashed before inclusion. Repacking identical feature members may change ZIP metadata. Compare the decompressed data when validating a repack.

## Cloud replay

Use JDK 21, [pinned packages](requirements.txt) and a fresh cache. Run in this directory. The stream extracts only one report at a time, verifies every source blob, builds with annotation processing disabled and removes the temporary graphs after each case. Sufficient scratch space is still required for the largest generated Java file. The original source workflow remains available. Do not mix intermediate directories across runs.

```sh
export PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1
mkdir -p "$W"
for f in remote-*.zip producer-*.zip handoff-*.zip gaps-*.zip valueflow-*.zip carriers-*.zip scenarios-*.zip slices-*.zip receivers-training.zip; do
    unzip -qo "$f" -d "$W" || exit 1
done
python3 -Bm atlas.eighth_stream "$W" &&
python3 -Bm atlas.receiver_rank "$W" test &&
python3 -Bm atlas.receiver_report "$W" &&
python3 -Bm atlas.virtual_audit "$W" report
```

For a numerical replay after release, unzip receivers-eighth.zip too and omit the stream. Replay the historical scores separately with `python3 -Bm atlas.receiver_rank "$W" past`. Compare the resulting 313 rows against [the frozen table](results/receivers-development.csv).

## Extraction limits

The initial batch audit attempted to consume AIRAVATA-2290 before its graph existed. No partial score was accepted. The stream now consumes each file only after the compiler exits and the graph reader requires a final diagnostics record. A generated 212,870-line registry stub made repeated declaration lookup costly. For units of at least 1 MiB the visitor now indexes declarations once, keeping the previous lookup as fallback. For batches over 4 MiB of input the JVM heap cap is 2,560 MiB. On AIRAVATA-3293 the old and indexed slice graphs had 321,658 nodes, 316,477 edges and 46,439 partial-build diagnostics. With just the input directory replaced by SOURCE their SHA-256 digests both equalled cd9c85bb1bb3f90927b56f0f476bcdd1ec6a0634bd119221d601f5a1215ef362. This is a one-case equivalence check. It does not establish a general speedup or complete symbol resolution.
