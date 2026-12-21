# Which fixes are absent before graph expansion?

[Eligibility](whole/results/fourteenth/eligibility.csv) · [Per-report patch notes](fourteenth-reviews.csv) · [Reconciliation](results/fourteenth-review-audit.csv) · [Parser audit](drill-templates.md)

The frozen difficult group contains **79 reports and 325 method labels** in eight projects. The old retrieval stage includes 155 labels. It finds at least one for 64 reports. Even perfect reordering of the old candidates would need to succeed on all 64 to reach the required count.

| Prior inventory | Reports |
| --- | ---: |
| No edited method retrieved | 15 |
| Some edited methods retrieved | 19 |
| All edited methods retrieved | 45 |

Among reports with any retrieved edit, 22 have a Top-10 hit and 42 rank below the cutoff. The new graph must both restore missing candidates and discriminate among methods that were already present. The prior pool is a diagnostic only. The registered comparison ranks the full inventory.

## What to test next

Plan construction and rewriting account for 14 patch descriptions. In six of those the old pool misses every edited method. Only one of the 14 is a prior hit. The counts describe this review and the tags are retrospective. Neither patch text nor mechanism tags enter scoring.

* [PIG-1289](https://github.com/apache/pig/commit/338737009ff7d2e2b08bb52dbb091b37859ea7df) checks join branch flags before moving a filter. The interesting dependency includes a transformation rejected by the patched code. A value reaching a logging expression need never encode that rejected alternative.
* [DRILL-1948](https://github.com/apache/drill/commit/30769783ec22503d4ab0265da0b449df46a856fd) repeats a read while the buffer has remaining space. Seeing a path from the page reader to the consumer cannot establish the actual byte count of the first read.
* [DRILL-6746](https://github.com/apache/drill/commit/e82f5ef689f1051b6cffc17921462e8e5524629b) pairs timed queue polling with an executor state check. To distinguish an unresponsive producer from an unobserved cancellation we would want the queue identity and the time of the last successful transfer.

## Check the review

The notes describe selected edits in 75 fixes. They are hypotheses, with no assertion of runtime causality. DRILL-7079, PDFBOX-1981, PIG-507 and SCM-123 remain in every denominator without a mechanism assessment. The [verifier](atlas/fourteenth_reviews.pl) checks the eligible list and regenerates the 75 hashes over zero-context diffs for 182 modified existing production files. Use the same Git diff settings and pinned parent/fix trees with the blobs available locally. Run `perl atlas/fourteenth_reviews.pl "$W"` and compare stdout against the reconciliation table. The two unlabelled template-only reports are outside the 79 by the original gate. They remain in the full 466.
