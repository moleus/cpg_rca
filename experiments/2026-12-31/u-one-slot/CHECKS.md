# Verification before outcome review

Added during extraction, before any study diff. The primary cohort, ranker
and alignment in PROTOCOL.md stay fixed.

* A separate archive query recomputes opening fingerprints at the server.
  It also returns only closure timestamps through December 2025, no later
  titles or bodies. Add an ancillary subset requiring an archived closure
  within 24 hours either side of the linked commit's committer timestamp.
  A nearby closure is corroboration of linkage, not proof of causality.
  Repeated events can qualify if any falls in the window. Include a separate
  stricter diagnostic with snapshot exactly equal to the fix parent.
* Verify all exported file paths against Git trees, content identifiers via
  Git hash-object, and all reachable ancestor clocks independently of the
  running first-parent maximum. Compare touched files against the actual
  parent blobs again when deriving labels.
* Score project-wise paired differences with a simultaneous 95% bound
  using two 97.5% two-sided Clopper-Pearson intervals on gain and loss
  probabilities. Subtract opposite endpoints. This avoids treating no
  observed changes as precise evidence of zero. It assumes independent
  issues within a project, which shared versions can violate.
* Pooled intervals use 20,000 percentile draws with replacement of whole
  projects and paired report counts, seed 31122026. All differences in
  percentage points, no multiple-contrast claims. With very few projects
  or discordances a point bootstrap range is descriptive only.

## Supplemental fork comparison

Before opening any study patch, add the actual
[FlowGraph.can_call](https://github.com/moleus/cpg_rca/blob/a420a295b51645721ddcfb84da61d83941045bf5/research/flow/flowgraph.py#L799-L813)
from the earlier fork as a separately sealed comparison. It complements
the originally planned independent AST graph and full-name projection.
Use only outgoing links from the same five seeds, the identical selector,
exact matching of path, start and end line and method name, and no
fallback other than the original text position. Compare all candidate
index digests, seeds, and the complete 50-method text lists before joining
this arm. Any disagreement stops the evaluation. The graph plays no role
in defining outcomes or alignment. Keep the primary analysis unchanged.
