# Which value changed in the eight difficult reports?

[Independent score](whole/FIFTEENTH.md) · [Review labels](fifteenth-reviews.csv) · [Git checks](results/fifteenth-review-audit.csv) · [All starting lines](whole/results/fifteenth-lines/locations.csv) · [Paths](whole/results/fifteenth/variable-census/paths.csv)

I compared the 12 modified production Java files in the eight fixes against their pinned first parents. Each observation below describes a possible mechanism inferred from the report and the patch. A patch can include unrelated changes. These reviews followed the locked evaluation. They cannot be used to select a new independent result on these reports.

The two numbers beside each report are the best edited method's initialized and locked ranks among all candidates, counting ties at their last position. The path evidence uses the expanded roots and permits receiver flows. A shorter witness may start on a different statement than the edit.

## Cases with no qualifying data path even without a depth limit

* [CELEBORN-2248](https://github.com/apache/celeborn/commit/deb7538f23c739292030748abd99001f4aede225) **6 → 34**. Class loading can fail before the first normal call into a utility. The patch moves two reflective constructors and the skew lookup into separate static holder classes. The three labelled methods are consumers. Initialization of a field outside their bodies is the critical event to test. Record the first active use of the class, the failing initializer and the lookup target. All three labels survived retrieval.
* [OODT-427](https://github.com/apache/oodt/commit/61eb0954bc9bb3af6d11574e5ec6241e3b6d0395) **335 → 338**. If the iteration has no entries, the accumulator stays empty and the old substring end is −1. The fix joins a list of values. This predicts a failure on the zero-iteration branch without a last metadata value that could propagate to the observation. Compare empty and one-entry inputs, including the branch that selects the formatter. No stack method was identified.
* [PLC4X-163](https://github.com/apache/plc4x/commit/94bba6cf8d787d62eacc29907cbdad1e896c5e29) **6,157 → 1,937**. The first retrieval missed both edits. The patch reverses a comparison of requested and remaining bytes and separately handles primitive arrays in COUNT. The direct-memory symptom alone does not distinguish those two edits or establish a leak. Measure progress of the read position, requested size and allocations over repeated reads before assigning either cause.

## Cases with a selected path

* [CELEBORN-1424](https://github.com/apache/celeborn/commit/cbaef742efec136cf4ed550223ad6d2d72f9301d) **169 → 80**. At line 447 the patch changes a worker dereference to a direct host lookup on the location. The 18-edge witness starts at line 457 with pbStreamHandler, passes five parameter nodes and two instance declarations, and uses an unresolved receiver. The decisive check is whether the worker was absent when the local-read predicate ran.
* [HOP-4059](https://github.com/apache/hop/commit/b2d48f221ff032d0955d2bf38b104f33a7fba101) **67 → 43**. The issue reports a missing JAX-RS class. The patch migrates REST and server client code between Jersey generations. Seven of nine edits have paths. Two pass the field called method from a write to a read in three edges. Five have an argument and return that need a call-site check. None of these transfers identifies which jar provided a class. A resource name, defining loader and artifact version would test this hypothesis.
* [HOP-4189](https://github.com/apache/hop/commit/3f8989d31dd6b0868af5421777fb0da1b96562d1) **47 → 33**. A union branch gains a conversion from Float to double. The two edges start at the return of hopValue on line 221. There is no expression in the old method for the missing branch. The input type and the branch actually taken would separate an absent conversion from an unrelated return.
* [HOP-4489](https://github.com/apache/hop/commit/45c53f32724b304ce7f8484adf4abf87e311a5ef) **115 → 48**. Serialization formerly used file.encoding with a fallback. The fix always uses the XML constant at line 127. After restoring all observation methods the five-step witness becomes a two-step return from line 170. Neither start identifies the character encoding. Compare the writer's effective charset with the reader's declared charset on the same payload.
* [OODT-7](https://github.com/apache/oodt/commit/e574ac08cba9d976ea1bffdf51d9b1e683e5750b) **61 → 7**. The patch trims binPath before escaping embedded spaces on line 79. The selected path starts on line 61, follows workingDirPath through a field and getter and contains two local declarations. It ends at INFO on line 100. The report contains WARNING on line 106. The [source and endpoint audit](oodt-value.md) follows the executable path through the configuration, list, array and formatter.

## A discrepancy outside the difficult cohort

[REEF-200](https://github.com/apache/reef/commit/76d1010147908f27785e75861984246cf6bf0b77) deletes stray text on [line 96](https://github.com/apache/reef/blob/4f0ecf499989be903298e7993d9474041741f9ef/lang/java/reef-bridge-java/src/main/java/org/apache/reef/javabridge/LibLoader.java#L92-L114). The original key u1 ends at line 190. In the archived method inventory, javac declaration 71 starts at the same line 92 with the same name loadCLRBridgeDLL and closes at 107. A different method, loadFromReefJar, ends at 190. This explains the failure of an exact range match despite the presence of the intended declaration. The frozen score still uses both keys. There is no matched logger or stack method in this case.

## Replay

The [verifier](atlas/fourteenth_reviews.pl) checks issue, project, revision, production file counts and the digest of each modified-file diff. The last column before the digest is empty when the earlier parser intervention was not run. Use the same Git mirrors as the [intake](fifteenth-inputs.md) with the old and new modified blobs present.

```sh
perl atlas/fourteenth_reviews.pl "$W" fifteenth > "$W/review15.csv" &&
cmp results/fifteenth-review-audit.csv "$W/review15.csv"
xz -dc whole/results/fifteenth/methods.tsv.xz | awk -F '\t' '$1=="REEF-200" && $3~/\/LibLoader.java:/ {print $2,$3}'
```
