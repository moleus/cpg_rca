# Why two producers were missed and the hit points to a different field

[Selection and overlap](sixteenth-inputs.md) · [Coverage](results/sixteenth-stages.csv) · [Gate](whole/results/sixteenth/sixteenth-gate.csv) · [Scores sealed before comparison](https://github.com/moleus/cpg_rca/commit/25e4d5fe37c6c3893cae2edb0ca5a3c00f3d783b) · [Pessimistic ranks](whole/results/sixteenth/evaluation/ranks.csv)

The registered score finds **one of three** difficult reports in two new projects. The target requires three hits. In the two cases outside recognized stack files it finds neither. All three are unique mappings. This is a small transfer test. The six other reports without mapped edits still have graphs and appear in the intake audit. The old ranks in eligibility were already visible before the prediction receipts. The rule and weights were [fixed before intake](results/sixteenth-lock.sha256). These readings were written after scoring.

| Report | First retrieval | Full pool | Positive path to label | Initialized | Fusion | Registered |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| FREEMARKER-42 | miss | 7,634 | Mixed calls only | 7,634 | 3,446 | 3,446 |
| MARMOTTA-298 | hit | 9,567 | Value, receiver and call | 3 | 8 | 8 |
| MARMOTTA-657 | hit | 11,843 | Call only | 22 | 26 | 26 |

The [extra error tier](whole/results/sixteenth/channels.csv) recognized no supported signal in any report. These three ranked lists follow fusion. For FreeMarker the initialized rank includes 6,560 tied candidates. In all six fusion and registered comparisons the target's score was unique. A tie-break change cannot recover either of those misses.

## Where the losses occur

Each of the two observation passes covers all 59,796 Java paths across the 27 trees. Count each tree once for the numbers below. The full graph has 446,157 declarations, of which 446,124 have a bound method identity. Of 2,230,024 invocation sites, 1,120,636 resolve to source, 370,059 to other code and 739,329 are uncertain. Every site was visited. Of 828,181 syntactic variable declarations, 37 locals, 34 parameters and ten fields remain unbound. The mapped nodes include 285,477 locals, 364,065 parameters, 126,856 instance fields and 51,702 static fields. There are also 409 extra parameter nodes. There are 104,086 unbound variable accesses.

| Check | Intake edits | Difficult edits |
| --- | ---: | ---: |
| Labels on the pre-fix side | 117 | 3 |
| First retrieval | 76 | 2 |
| Full file and declaration match | 117 | 3 |
| Has expressions and unique mapping | 117 | 3 |
| Positive value path | 18 | 1 |
| With receiver edges | 21 | 1 |
| With receiver edges and no depth limit | 21 | 1 |
| Historical hard filter | 5 | 1 |

The path rows are alternative diagnostics. Admission uses the full inventory. Expanding observations increases the receiver count from 19 to 21, without losing any paths to edits. The gain is outside the difficult group. Keep the candidate inventory intact. The call checks count positive distances, so an observation root itself needs separate accounting.

## Reading the three patches

**FREEMARKER-42.** [The inherited evaluator](https://github.com/apache/freemarker/blob/ed403c83cb0acd0b221ecc6a1daa1ccd3597c291/src/main/java/freemarker/core/BuiltInForSequence.java#L29-L37) checks the sequence interface. [The first-element operation](https://github.com/apache/freemarker/blob/ed403c83cb0acd0b221ecc6a1daa1ccd3597c291/src/main/java/freemarker/core/BuiltInsForSequences.java#L141-L149) then calls get with index zero after checking the size. [CollectionModel](https://github.com/apache/freemarker/blob/ed403c83cb0acd0b221ecc6a1daa1ccd3597c291/src/main/java/freemarker/ext/beans/CollectionModel.java#L38-L95) implements both interfaces but rejects indexed access when the wrapped object is not a list. The runtime error names TreeSet. The [change](https://github.com/apache/freemarker/commit/496ddfbc08c6d3242ab5c31694db152d9c1e4c58) adds a capability check and an iterator path. The message narrows the failing implementation. The operation name is visible in the report's example and absent from the log. Another operation asking for a different index could elicit the same message. A backward search must retain possible interface callers.

**MARMOTTA-298.** The [three-edge path](whole/results/sixteenth/variable-census/paths.csv) starts on line 66. It writes out, visits its declaration at 57, reads it at 80 and reaches a writer constructor. The [same line](https://github.com/apache/marmotta/blob/c60d039b961c43335c308276cfe040b7f40ce588/platform/marmotta-sparql/src/main/java/org/apache/marmotta/platform/sparql/services/sparqlio/sparqlhtml/SPARQLResultsHTMLWriter.java#L57-L82) invokes process on templatingService. A parameter of that name enters the edited constructor, but the field has no assignment. The [fix](https://github.com/apache/marmotta/commit/6baff8795d820ea6ba6940551259306be613e87c) adds precisely that assignment. The route gives the right method through a different field. Record a possible missing initialization separately from a real store. The trace alone cannot certify the values of both arguments.

**MARMOTTA-657.** The database rejects an aggregate in the grouping clause. In the [pre-fix builder](https://github.com/apache/marmotta/blob/8610935c90ff198f720058695eb778394de1c56f/libraries/kiwi/kiwi-sparql/src/main/java/org/apache/marmotta/kiwi/sparql/builder/SQLBuilder.java#L776-L813), the order expressions enter that clause unconditionally when labels and ordering are present. The [serialization code](https://github.com/apache/marmotta/blob/8610935c90ff198f720058695eb778394de1c56f/libraries/kiwi/kiwi-sparql/src/main/java/org/apache/marmotta/kiwi/sparql/builder/SQLBuilder.java#L920-L955) connects a runtime phrase to a local variable and then a method result. The [fix](https://github.com/apache/marmotta/commit/9abcdd92f3e1615bf7c98540ecc2d9d776313f73) skips recognized aggregate expressions while constructing the clause. The parser error supplies a clue about a value sent to a different system. The call path does not trace that external computation.

## Recheck

The [independent table checks](atlas/sixteenth_review.t) compare all nine rank rows to the gate and sealed candidate orders, recount group outcomes and check every path on both projections of these three reports. With the optional cache they also verify Jira field hashes, direct parents, pre-fix source and patch conditions. Use absolute paths for the cache. It needs the Jira pages, the three edited production files at both revisions, and the two linked FreeMarker support classes at the parent.

```sh
shasum -a 256 -c results/sixteenth-lock.sha256
prove atlas/checkpoints.t atlas/sixteenth_review.t
SIXTEENTH_INPUTS="$D" prove atlas/sixteenth_review.t
```
