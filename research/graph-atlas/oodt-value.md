# Which log receives the path in OODT-7?

The frozen ranking put `parseConfigFile` seventh. **All 20 exported probes in the [contact table](whole/results/fifteenth-contacts/oodt.csv) end at an INFO call absent from the report.** These are five starts in two root views and two searches. The same method logs the reported WARNING six lines later. The Top 10 metric counts a method match even when the path explains a different message.

## What the archive establishes

* The [root collector](whole/Whole.java#L211-L218) seeds every recognized logging call inside a matched method. In [ExternMetExtractor](https://github.com/apache/oodt/blob/496915f43ce717c218ecccbe904bae8c07d52964/metadata/src/main/java/org/apache/oodt/cas/metadata/extractors/ExternMetExtractor.java#L100-L109), line 100 prints the command and working directory. Line 106 prints the command and the exception message. The Jira description contains the latter template with WARNING exactly once. It contains no copy of the INFO template. The INFO call may still have run.
* All four selected paths go from line 61 through the working directory to node 82544, the INFO call. The other 16 routes go through the argument of a different invocation on line 72 and return to the result on line 61. The [contact audit](whole/FIFTEENTH-CONTACTS.md) found no saved positive start on line 79. These are stored shortest paths, so the file alone cannot exclude another route.
* The [fix](https://github.com/apache/oodt/commit/e574ac08cba9d976ea1bffdf51d9b1e683e5750b) strips whitespace at both ends of the executable path before escaping internal spaces. It leaves the working directory unchanged. The earliest changed expression and the logged value are distinct checks.

## One source-level route before the fix

The following is a possible command-line invocation. Its preconditions include successful parsing, the same extractor instance, no intervening configuration replacement and an IOException inside the try block. There is no request trace to identify the actual entry point or throwing instruction.

1. [The constructor and main](https://github.com/apache/oodt/blob/496915f43ce717c218ecccbe904bae8c07d52964/metadata/src/main/java/org/apache/oodt/cas/metadata/extractors/ExternMetExtractor.java#L50-L56) use a shared static reader. [The command-line wrapper](https://github.com/apache/oodt/blob/496915f43ce717c218ecccbe904bae8c07d52964/metadata/src/main/java/org/apache/oodt/cas/metadata/extractors/CmdLineMetExtractor.java#L48-L69) forwards the reader to the superclass and supplies a file and configuration path.
2. [The superclass](https://github.com/apache/oodt/blob/496915f43ce717c218ecccbe904bae8c07d52964/metadata/src/main/java/org/apache/oodt/cas/metadata/AbstractMetExtractor.java#L107-L169) converts the path to a File on line 121. Before extraction, line 109 dispatches to line 155, which passes the parser result to the overload that assigns `this.config` on line 169. Lines 110 and 73 dispatch to the extractor on this instance.
3. [The reader](https://github.com/apache/oodt/blob/496915f43ce717c218ecccbe904bae8c07d52964/metadata/src/main/java/org/apache/oodt/cas/metadata/extractors/ExternConfigReader.java#L58-L127) creates a fresh configuration. The local `binPath` comes from XML on line 69, optionally passes through environment substitution and is escaped on line 79. Line 81 invokes the setter. Line 127 returns this configuration. [Its instance field](https://github.com/apache/oodt/blob/496915f43ce717c218ecccbe904bae8c07d52964/metadata/src/main/java/org/apache/oodt/cas/metadata/extractors/ExternalMetExtractorConfig.java#L74-L83) connects the setter on line 83 with the getter on line 75.
4. [The extractor](https://github.com/apache/oodt/blob/496915f43ce717c218ecccbe904bae8c07d52964/metadata/src/main/java/org/apache/oodt/cas/metadata/extractors/ExternMetExtractor.java#L80-L109) adds this value first to a fresh list. The loop reads element zero, performs two substitutions and writes array element zero. In the exception handler, line 108 passes that array to [the formatter](https://github.com/apache/oodt/blob/496915f43ce717c218ecccbe904bae8c07d52964/commons/src/main/java/org/apache/oodt/commons/exec/ExecUtils.java#L45-L56). Its loop appends each element to a local buffer and returns the rendered string to that call.

The value can travel through an instance field and local containers. The shared reader selects the parser. Its static declaration does not hold the executable path. The historical [array assignment visitor](runtime/VariableGraph.java#L196-L202) visits the destination without linking the assigned value to a later array read. An [operand edge](runtime/VariableGraph.java#L279-L286) can also bypass a formatter body. A path through the buffer needs a separate check.

## Can the graph reach that WARNING?

The [controlled replay](whole/OODT-FLOW.md) reconstructs the chain in the pre-fix graph with three additional kinds of edges. All five expression starts on line 79 originally miss the WARNING in both search modes. The [witness](whole/results/oodt-flow/witness.csv) takes 25 edges from the read, 23 from the write. It crosses the instance declaration at line 38 and the local list, array and buffer. Both the argument and the return of the formatter belong to the same call on line 108. Restricting the array to the INFO call on line 101 makes the WARNING unreachable. Allowing a return to the wrong call restores a spurious 25-edge path.

Removing any one of the three additions breaks the checked route. Two external `StringUtils.replace` calls also require an explicit assumption that the first argument influences the result. Skipping the formatter body gives a 20-edge shortcut. Matching its call and return leaves receiver identity, array indices, intervening writes and branch feasibility unproven. This is a static candidate explanation. The failing input is unknown.

### Cost of discarding the stack

The [eight reruns](whole/results/oodt-flow/eight.csv) match the frozen graph digests, parents, manifests and sizes. These counts use unlimited receiver-inclusive search and credit contact anywhere inside a method. The expression-level constraints above are separate.

| Starting points | Edited methods reached out of 20 | With the three additions |
|---|---:|---:|
| Recognized logging calls and frame roots | 11 | Unmeasured |
| Recognized logging calls alone | 2 | 2 |
| Only uniquely matched logging calls | 1 | 2 |

All nine contacts lost when dropping frame roots are in Hop. The three snapshots have zero recognized logger calls in the matched methods. Only 3 of 32 observations give a unique site, 12 are ambiguous and 17 have no match. The new contact under unique selection is OODT-7 at distance 17 from some expression in the method. CELEBORN-1424 is at 25 even before augmentation. A cutoff of 24 loses that contact. Preserve the frame roots and retain candidates with uncertain log matches. This diagnostic leaves the frozen ranking and its 1/8 score unchanged.

## Verification

`prove atlas/oodt_witness.t` reconciles the six published tables with the frozen targets, graphs and stage audit. It checks node continuity, field and log identities, formatter calls and the negative controls. Rebuilding the graphs requires the [cloud replay inputs](whole/OODT-FLOW.md#воспроизведение).

Run the [independent verifier](atlas/oodt_flow.pl) from this directory with the OODT mirror containing the six pre-fix blobs and the fixed reader, plus the original Jira pages. It checks Git identities, line anchors, observation templates, route starts, call conflicts and endpoints. It never writes the raw incident text or runs the application.

```sh
perl atlas/oodt_flow.pl "$W/fifteenth/oodt.git" "$W"/fifteenth/jira/OODT/*.json
```
