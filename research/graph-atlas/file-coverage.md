# How much of each parent can the graph describe?

The [repository graph](atlas/file_graph.pl) includes every path, directory, link and nested Git tree in the 70 parents. It connects each compiled Java path to the digest of the code property graph for that snapshot. File membership, syntax, resolved names and plausible execution paths are different measurements. Only the Java layer currently has the compiler's data and call edges. File edges have no effect on the frozen scores.

The [receipts](results/nineteenth-files.csv) cover 308,563 parent entries and 803 additional files behind the eight Git links. The 46 symbolic links include 42 resolved aliases and four nonportable targets. Links retain their own identities. Seven Java links point to ordinary files already in the graph. The additional Git trees contain no Java source. Each snapshot contributes its own file occurrences, including unchanged files across revisions.

| Path category | Occurrences | Parents with any |
|---|---:|---:|
| Regular Java source | 140,369 | 70 |
| Native source or header suffix | 49,772 | 42 |
| Other JVM suffix | 122 | 26 |
| Script or SQL suffix | 10,740 | 67 |
| Other regular paths | 108,309 | 70 |

The [suffix definitions](atlas/FileKind.pm) are coarse. For example, a header can be a declaration and a script may only run tests. Membership includes tests, examples and generated code. The graph has 378,487 nodes including a project root and a Java graph reference per parent, and 518,758 edges. Each containment edge addresses a path, even if its blob is shared. Each alias resolves to a path within that version. Each parsed edge uses the exact sorted manifest verified against both graph passes.

## Are the Java changes the repair?

The [full diff census](results/patch-scope.csv) replays 298 commit pairs using raw tree changes without rename inference. Each modified Java count must match the admission record under that intake's production rules. For other file types we count **all** changed paths, including additions, removals and tests. Of 228 historical cases, CELEBORN-1424 and MRELEASE-618 also touch a non-Java JVM file. Among the 70 new parents, five Trafodion fixes touch a native or script file. Those counts alone establish no causation. The only such case among the six primary reports is TRAFODION-5.

The identities also show that the WAVE-332 fix is the exact parent of WAVE-333. The reports describe different failures and remain in the registered evaluation. Treat their outcomes as one project block for statistical comparisons. In the older panel CONTINUUM-1217 and CONTINUUM-1219 have the same direct relation.

## TRAFODION-5

The [report](https://issues.apache.org/jira/browse/TRAFODION-5) describes a newly created table that cannot be used. The [commit](https://github.com/apache/trafodion/commit/f483bad50e3178b52477890eabcbd2299b2426a7) changes two files. Replacing a single misspelling in one cancellation message reproduces the entire new Java blob. The behavior change is in the two C++ generators in [CatSQLShare.cpp](https://github.com/apache/trafodion/blob/ed5d34378092a83f8308a4347b53981fa6af755c/core/sql/sqlshare/CatSQLShare.cpp#L81-L155). That parent contains 731 Java files and 3,807 native files or headers.

The [layout check](atlas/uid_layout.pl) reads both original and revised objects. The old high field placed eight thread bits below the node number. A further left shift of 49 puts node bit six at position 63. Node 63 with thread 1 gives high field 16,129 and a clear sign bit. Node 64 with the same thread gives 16,385 and a set sign bit. The revised high field is bounded by 16,383. All [36 probes](results/uid-layout.csv) check the high field before the timestamp and any later increment. This is a fixed-width layout calculation. It neither executes the database nor observes the actual node ID in the incident.

A Java-only ranking can get credit here by selecting the message typo. It cannot return either native generator. Keep the official score, identify this case separately and test future inventories against function-level changes across languages.

## Native declarations and value paths

[Reconciliation](results/native-audit.csv) across all 70 file graph hashes finds 42 trees containing native paths. All 49,772 blobs were verified by path. The [first syntax pass](whole/NATIVE.md) processed 988 C and 46,658 C++ paths. It recorded 337 error roots and 19,455 files with diagnostics. The other paths consist of 1,555 Go, 483 Rust, 86 Objective-C and two Objective-C++ extensions. These are counts across snapshots, including repeated blobs.

It recorded 1,367,722 locals, 135,639 globals, 415,494 fields and 83,972 unknown declarations. Storage qualifiers can overlap these groups. Of 4,971,918 named calls only 797,942 have a single syntactic candidate. A matching name alone cannot establish the receiver, reaching definition or execution order.

The [source check](results/uid-paths.csv) joins the edited ranges to [two parent functions](whole/results/native/uid.csv), each with three write IDs in the range containing the calculation. In both, `highOrderBits` is a function-local static qualified by `THREAD_P`. The build definition of the macro matters for thread scope. On a cold call, the guard checks for −1. The monitor call receives addresses of local variables including the node and thread IDs. Subsequent invocations can use cached state even if the earlier call is absent from the stack.

* In `6902.4`, node and thread inputs on lines 118 and 121 converge at 123. Line 126 shifts the result. The storage paths include lines 153 or 155 followed by 157 before the return on 162. The failure branch assigns 1 to `monProcessId` instead of `lnxOsTid`. The fix sets the latter on 117 and combines the IDs on 120.
* In `6902.118`, lines 214 and 217–219 feed 222, then 241 and the return on 243. Its fallback already sets the thread ID on 210. The fixed calculation is on 210 of the new revision.

These line sequences are source witnesses. The first graph gives containment and possible accesses. Neither the runtime inputs nor a path from either return value to Java method `36115` has been established. The Java-only edit to the error message is a spelling correction.

The [UID value graphs](whole/UID-FLOW.md) separate assignments, argument addresses, potential writes, reaching definitions and returns for all four witnesses. The [storage overlay](whole/storage_overlay.py) tests a second parse of four specific macro sites against the raw bindings, preserving their original offsets. Run `python3 -Bm unittest whole.test_storage_overlay` and `python3 -Bm whole.storage_overlay "$P" whole/results/storage-overlay` with the UID scratch directory P. [The replay](whole/results/storage-overlay/storage.csv) reproduces the 38 known bindings and recovers eight accesses to lastTime in generateUniqueValue. Two former reads are declaration initializers. The other six now have a lexical declaration. This is a local overlay with its own IDs. The [additional language checks](whole/LANGUAGES.md) retain syntax diagnostics by language and blob.

## Repeat from the atlas directory

W contains the retained partial mirrors under the intake names. Git must have the raw tree objects. The layout check also needs the four specific blobs named in the driver. Lazy fetching and Git replacement objects are disabled.

```sh
perl atlas/file_graph.pl "$W/nineteenth" | cmp - results/nineteenth-files.csv
perl atlas/patch_scope.pl "$W" | cmp - results/patch-scope.csv
perl atlas/uid_layout.pl "$W/nineteenth" | cmp - results/uid-layout.csv
NINETEENTH_INPUTS="$W/nineteenth" prove atlas/nineteenth_files.t
perl atlas/native_audit.pl | cmp - results/native-audit.csv
perl atlas/uid_paths.pl "$W/nineteenth" | cmp - results/uid-paths.csv
prove atlas/data_paths.t
perl atlas/file_graph.pl "$W/nineteenth" TRAFODION-5 > "$W/trafodion-5.tsv"
```

The optional issue argument emits the graph instead of a summary. Node records contain a snapshot-local ID, kind, object digest and hex-encoded Git path bytes. Other rows contain the relation and two node IDs. The file graph digest commits to the entire stream, including order. No source or raw incident text is embedded.
