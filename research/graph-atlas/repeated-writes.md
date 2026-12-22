# Which method writes the same collection more than once?

[Full writer pairs](whole/results/collection-origins/witnesses.csv) · [Initial rule](whole/results/collection-origins/scores.csv) · [Reranking](results/repeated-writes.csv) · [Line counter](atlas/WriterLines.pm) · [Evaluator](atlas/repeated_writes.pl)

## A useful clue with a failing control

In [TUSCANY-2229](eighteenth-review.md), reader 4845 iterates the collection returned by getter 4758 on line 332. The old code of writer 13945 contains additions through that getter at lines 171, 196 and 222. The original experiment finds 18 candidate writers at matching declarations across this report. Its nine-writer threshold suppresses the promotion, keeping the complete 20,389-method ranking. This threshold is a scoring choice. Graph construction includes all files.

After inspecting the witnesses, we tested a score without that threshold. For each reader method, source line, read declaration, write declaration and writer method count distinct write lines. Take the maximum for each writer. This prevents a repeated read or the same call on two paths from multiplying evidence. Rank all candidates by count, then by the original initialized score. Retain the last position in a tie. The repeated variant gives zero bonus for counts below two. The negative control uses same-named getters resolved to different declarations. Hash the entire original-order stream of method ID, integer bonus and stored prior score, using zero for an absent score and tab and LF separators.

| Rule on TUSCANY-2229 | Writers with bonus | Best edited rank |
|---|---:|---:|
| Initialized | 0 | 314 |
| Distinct write lines, shared getter | 18 | 1 |
| At least two lines, shared getter | 3 | 1 |
| Distinct write lines, different getter | 24 | 1 |

Method 13945 is the unique leader with three write lines. Two other writers each have two. The **different-declaration control finds the same leader** using reader lines 321 and 346 through getter 4729. The result can be explained by the number of additions in this method without inferring the observed instance. A runtime observation of the receiver and its contents across the two phases would distinguish these explanations. The call graph alone cannot establish that the collection was shared during the reported failure.

None of the other thirteen reports gains a hit. SLIDER-1236 has two eligible writers with one write line apiece despite ten reader-to-writer pairs. The repeated rule abstains there. No shared-declaration pair appears in the remaining twelve. The other three intake 18 reports retain initialized ranks 10, 17 and 13. This post-hoc check adds no independent evidence to the registered result.

## Replay

```sh
set -eo pipefail
perl atlas/repeated_writes.pl | cmp - results/repeated-writes.csv
prove atlas/repeated_writes.t
```

The evaluator verifies pool size and candidate order against the published reader receipts, checks writer eligibility and the presence of every unique edit, and reproduces all fourteen previously published initialized ranks. The 56 receipts and all controls are exploratory.
