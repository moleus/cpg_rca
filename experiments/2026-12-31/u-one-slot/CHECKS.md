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
