# Can an empty loop explain the negative end index?

[Original six matches](whole/results/failure-signals/fifteenth-matches.tsv) · [Earlier experiment](failure-signals.md) · [Syntax check](whole/EmptyAccumulator.java) · [Git verification](atlas/empty_accumulator.pl)

The negative-index rule fired in OODT-427 alone among the 240 difficult reports. The initial text spans two lines. Recovering the continuation moves an edited method from 335 to 6 under initialization and from 338 to 3 under fusion. All six matching methods lack a value path under the saved distance measure. The error indicates an end index of −1. Look for an empty initial string that can pass unchanged to a subtraction when the loop executes zero times.

### Source check before running the probe

Review every matching method at [parent 644b1cc](https://github.com/apache/oodt/tree/644b1ccd84f29ddca8258f6718862dc767206f9d). All six were available to the first replay on this complete pool of 9,666 methods.

| ID | Relevant expression | Evidence before taking a substring |
| ---: | --- | --- |
| 770 | QueryLogicalGroup.toString | The prefix on line 99 already contains characters before iteration. |
| 4237 | QueryResult.concatMetadataIntoString | The local starts empty. The only append is in a loop. A null format selects this branch at 81–82. |
| 5801 | FileManagerUtils.isRootDir | A preceding read must end in a slash. A second getter supplies the value. Stability of these reads is an assumption. |
| 7038 | DaemonInfo constructor | The period and epsilon branches each exclude the empty string before removing a unit. Parsing an empty numeric part is a different failure. |
| 7325 | ClassNoaaEmailParser.parse | Both removals require a nonempty suffix to have matched. |
| 7383 | ProtocolPath.checkForDelimiters | The condition also requires a length above one. |

### Diagnostic only

Parse each full source with the JDK compiler API, with annotation processing disabled. Locate exactly one method by its pre-fix extent. Require three consecutive statements in the body. The first declares an empty local String. The next is an enhanced for loop with one append to that local and an iterable expression independent of its name. The last statement returns the same variable's prefix ending at its length minus one. Reject other syntax. This recognizes a narrow form and supplies no evidence that the actual collection was empty or that the loop header evaluated successfully.

Give a positive syntax match priority over the earlier lexical tier, preserving every other candidate and its order. A unique positive edited method implies rank one in this diagnostic. The patch and example are known. Any change here is exploratory and cannot increase the historical independent result. The runtime control uses inert strings in a separate Java method, without executing Apache source or reconstructing production input.

### Results

The [six scores](whole/results/empty-accumulator.tsv) select only 4237. The [runtime and syntax controls](whole/results/empty-accumulator-controls.txt) accepted two intended forms and rejected nine controls. The empty collection raised an exception at end index −1. With one or two elements the end indices were 1 and 3. The [rank check](atlas/empty_accumulator.t) joins the scores to the original matches across all seven intakes.

| Development series | Original rank | With the continued log | With the syntax tier | Top 10 before and after the syntax tier |
|---|---:|---:|---:|---:|
| Initialization | 335 | 6 | 1 | 72/240 in both |
| Fusion | 338 | 3 | 1 | 30/87 in both |

This improves the explanation of one previously inspected failure. There are no additional Top 10 hits and no losses. The two series overlap. Keep the [independent result](whole/FIFTEENTH.md) unchanged.

### Replay on the cloud host

Set MIRROR to the OODT repository and OUT to a disposable directory. Keep source bytes in the pipe. The compiler receives the method ID, line range and source without edit labels. The verifier reads labels after scoring.

```sh
set -eo pipefail
javac -proc:none -d "$OUT" whole/EmptyAccumulator.java
java -cp "$OUT" EmptyAccumulator controls | diff -u whole/results/empty-accumulator-controls.txt -
{
  printf 'issue\tid\tscore\n'
  perl atlas/empty_accumulator.pl emit "$MIRROR" | java -cp "$OUT" EmptyAccumulator
} | diff -u whole/results/empty-accumulator.tsv -
perl atlas/empty_accumulator.pl verify "$MIRROR"
prove atlas/empty_accumulator.t
```
