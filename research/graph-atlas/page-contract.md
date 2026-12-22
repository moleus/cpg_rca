# How a local buffer crosses a missing call in DRILL-1948

A positive read count can be smaller than the requested length. In the direct branch the new loop checks progress through the position of the same ByteBuffer. In the fallback branch that position can reach the limit even when only part of the range came from the stream. **A full position alone cannot certify a full read.**

The [caller check](atlas/page_read.t) reconstructs the [change](https://github.com/apache/drill/commit/30769783ec22503d4ab0265da0b449df46a856fd) on the [parent](https://github.com/apache/drill/blob/02d51ddaad0e8940cf4a3ab1384b7fac31d482cb/exec/java-exec/src/main/java/parquet/hadoop/ColumnChunkIncReadStore.java#L143-L150). The [module POM](https://github.com/apache/drill/blob/02d51ddaad0e8940cf4a3ab1384b7fac31d482cb/exec/java-exec/pom.xml#L147-L149) pins parquet-hadoop and [parquet-encoding](https://github.com/apache/drill/blob/02d51ddaad0e8940cf4a3ab1384b7fac31d482cb/exec/java-exec/pom.xml#L207-L209) to com.twitter 1.5.1-drill-r4. The parent POM blob, both artifact digests, six method descriptors and each selected instruction stream are checked independently of the ranking. The source archive for parquet-hadoop returned HTTP 404. The binary and its published SHA-1 were available. Both JARs matched the repository checksums. The [reader](atlas/PageContract.pm) requires pinned SHA-256 values before inspecting class data. No third-party classes are loaded or executed.

## Source and bytecode witness

[Resolved sites with descriptors and bytecode offsets](results/page-contract.csv) · [Reader checks](atlas/page_contract.t)

| Step | Evidence | Possible dependence |
|---|---|---|
| Local view | Caller 146–147 | The caller passes the local buffer as the second argument. It ignores the return. |
| Direct | helper 20–33 | When useV21 is true, the stream reads into this buffer at offset 28. Slot 4 receives the count. |
| Fallback | helper 36–60 and 63–84 | An unsupported direct operation, or disabled useV21, selects a new byte array. Both paths store the count in slot 4. Both put calls load the requested length from slot 2. |
| Return | helper 85–101 | Only count zero explicitly throws EOFException here. The other arm returns the supplied object. A negative result can pass this test. |
| Capture | from 8, bridge 4, capture 6, 11, 16 | BytesInput captures this object, zero offset and requested length in instance fields. |
| Decode | decode 4, 25 and 28 | The non-null codec path requests a ByteBuffer and wraps it as input. The null path returns the BytesInput. |
| Consumer view | window 8, 16 and 25 | The override sets position to the captured offset, takes a slice and sets its limit to the captured length. The earlier position does not restrict this range. |

The storage chain uses an argument, a mutation, a retained reference and instance fields. No global variable is necessary. A [call operand](runtime/VariableGraph.java) can point into an invocation without representing the changed contents on return. A caller-to-callee edge cannot by itself encode how much of a view was written. Preserve separate evidence for the contents, cursor and limit. Keep the indirect branch conditional on the actual receiver and implementation.

## Count model

The [model](atlas/page_trials.pl) assumes a fresh view starting at position zero, ordinary Java [relative bulk put semantics](https://docs.oracle.com/javase/8/docs/api/java/nio/ByteBuffer.html#put-byte:A-int-int-), a direct read advancing by the positive count, and a fallback filling a fresh array from the start. An unsupported direct attempt makes no change in this model. The same branch is used throughout each positive trial. These are synthetic inputs. They carry no probability weights.

All 128 ordered partitions of eight into positive counts are tested for both caller versions in all three modes. In the original direct case only the single eight-byte read fills the window. After the change all 128 direct cases fill it. In each array case, including an unsupported direct read, **only one of 128** fills it in either version. For a schedule of three then five, the direct fix reads twice. The fallback puts eight bytes on the first attempt, of which five lack stream data. Its loop exits. The [800 rows](results/page-trials.csv) include these 768 comparisons and separate edge conditions.

A zero result throws. A hypothetical minus one without direct progress leaves the loop condition true. The model stops at that point. A zero-size fix avoids a call. A separate hypothetical change of support on the second attempt after a short direct read can exceed the remaining capacity. These controls describe the modeled execution only. We have no trace showing the selected mode, codec, counts, or cause of the reported failure. No credit is added to the [historical rank](path-rescue.md).

## Reproduce from the atlas directory

Use a fresh scratch directory P. W holds the historical mirrors. Only the two required artifacts and the pinned module descriptor are needed for binary replay.

```sh
set -eo pipefail
mkdir -p "$P"
curl -fsS https://raw.githubusercontent.com/apache/drill/02d51ddaad0e8940cf4a3ab1384b7fac31d482cb/exec/java-exec/pom.xml -o "$P/java-exec.xml"
base=https://repository.mapr.com/nexus/content/repositories/drill/com/twitter
v=1.5.1-drill-r4
for lib in parquet-hadoop parquet-encoding
do
  curl -fsS "$base/$lib/$v/$lib-$v.jar" -o "$P/$lib-$v.jar"
done
perl atlas/page_contract.pl "$P" | cmp - results/page-contract.csv
perl atlas/page_trials.pl | cmp - results/page-trials.csv
FOURTEENTH_INPUTS="$W/fourteenth" DRILL_ARTIFACTS="$P" prove atlas/page_read.t atlas/page_contract.t
```
