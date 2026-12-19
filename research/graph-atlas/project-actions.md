# When an exception describes the operation missing from a value

**Development only.** We inspected NUTCH-2386 and LENS-439 before writing these rules. On the 32 ninth primary reports, distance gave 12 hits. Adding [returned receivers](project-returns.md) gave 13. Promoting every name match as well gave 12. With at most two name matches it gave **14/32**, still short of 26. The threshold was selected on these data and the two extra hits are precisely the motivating examples. This does not revise the [independent result](ninth-results.md).

## The path that the client rejected

In NUTCH-2386 a URL passed to an HTTP client contains raw braces. The observed client constructor is called at [line 77](https://github.com/apache/nutch/blob/4cfec6e327702704527ef9162c9e4823041ee5d1/src/plugin/protocol-httpclient/src/java/org/apache/nutch/protocol/httpclient/HttpResponse.java#L75-L78). The report points one line earlier at the assignment. Both the parent and the earlier comparison revision have this mismatch. The corresponding [normalizer](https://github.com/apache/nutch/blob/4cfec6e327702704527ef9162c9e4823041ee5d1/src/plugin/urlnormalizer-basic/src/java/org/apache/nutch/net/urlnormalizer/basic/BasicURLNormalizer.java#L247-L275) escapes spaces and square brackets but passes through curly braces. The [patch](https://github.com/apache/nutch/commit/bd8c8476b36a465159703c88b75eb08008650136) adds the two missing byte values. The observed trace cannot establish which normalizers ran on this URL.

The method is a declaration with expressions in the original pool. Bidirectional call traversal reaches it. Backward traversal including receiver edges fails even without the depth bound. The exception body contains an inflected form of escape and the word path. Matching the base form identifies escapePath at rank 2 against prior rank 543 and distance rank 744. The competing isValidPath is also plausible from the message but is absent from the patch.

## Scoring and failed controls

The [matcher](atlas/ReportedAction.pm) takes a fully qualified exception or error header. Remove its type, URL strings, qualified identifiers and trailing frames. Split camel case and acronyms and drop common words. Require two or more distinct surviving method terms, all within a single message. Compare literal coverage and simple English plural and verb suffixes. A message embedded in a report can be incomplete or edited. This signal is neither proof of a data path nor proof that the producer executed.

Consider every unambiguous production declaration outside observed method roles in the complete candidate union. The [scorer](atlas/project_returns.pl) adds one point if either the receiver test or the text test fires. No double credit and no file or method is dropped. The [decision rule](atlas/action_gate.pl) disables the text bonus for the whole report when its match count exceeds the chosen maximum. It does not truncate a list of matches. The receiver bonus remains independent.

| Maximum text matches | Reports with bonus | Promoted declarations by text | Distance + text | Distance + both | Gains/losses vs distance |
|---|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 12 | 13 | 1/0 |
| 1 | 2 | 2 | 12 | 13 | 1/0 |
| 2 or 3 | 3 | 4 | 13 | 14 | 2/0 |
| 5 | 4 | 9 | 12 | 13 | 2/1 |
| 10 or unlimited | 8 | 67 | 11 | 12 | 2/2 |

The unrestricted version promotes just one labeled declaration out of 67 in this group. In JSPWIKI-1171 it pushes the best target from 6 to 11 and in LENS-342 from 10 to 17. On all 215 inputs the unrestricted version finds four labeled declarations among 236 proposals. The two-match version with both signals scores 41/215, 14/30 on unique primary cases and 11/26 outside frame files. The [full threshold table](results/ninth-actions-summary.csv), [all ranks](results/ninth-actions.csv) and [all text proposals](results/ninth-actions.tsv) retain the failed variants.

## Tenth follow-up and replay

Keep the tenth primary comparison unchanged. Before reading tenth rankings, fix two as the maximum for this secondary comparison of both signals against distance. Show all the controls and any gains and losses. At this checkpoint the graphs and candidate tables for the tenth experiment are still being built.

```sh
prove atlas/*.t
perl atlas/project_returns.pl "$W" ninth "$RUN/ninth-returns.tsv" "$RUN/ninth-actions.tsv" > "$RUN/ninth-actions.csv" &&
cmp results/ninth-returns.tsv "$RUN/ninth-returns.tsv" &&
cut -d, -f1-12,17-22 "$RUN/ninth-actions.csv" | cmp - results/ninth-returns.csv &&
cmp results/ninth-actions.tsv "$RUN/ninth-actions.tsv" &&
cmp results/ninth-actions.csv "$RUN/ninth-actions.csv" &&
perl atlas/action_gate.pl "$RUN/ninth-actions.csv" | cmp - results/ninth-actions-summary.csv
```

For the tenth follow-up use tenth in both file names and the intake argument. The Git mirrors must contain the source blobs for the observed frames. The [JDK probe](atlas/path_probe.py) copies the original normalizer methods with pinned file hashes into a [standalone wrapper](runtime/PathProbe.java.in). Compare all 128 ASCII inputs and six synthetic paths across both revisions. Check repeatability and normalization idempotence. The JDK URI constructor is a local syntax check for the transformed path. It does not reproduce the original HTTP client or make requests. JVM results are pending.

```sh
python3 -Bm atlas.path_probe "$W" > "$RUN/path-probe.csv"
```
