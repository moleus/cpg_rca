# AO | locked before inspection of rankings

Only previously labelled B or J cases with public, licensed, identifiable static
inputs are eligible. No execution of third-party Java, reproduction of failures,
new sampling, archive or endpoint retries after denial. Count inaccessible cases
explicitly. A proposal and a confirmed transition remain separate strata.

* Unit of adjudication is (case, old file, exact old declaration). The strict
  reference requires unique verified old context, an old production method or
  constructor with a removed or replaced non-trivia Java token directly owned
  by it, and unique continued identity across the change. Ignore whitespace,
  comments and unchanged tokens on touched lines. Use the innermost declaration.
  No credit for callers, neighbours, anchors or enclosing declarations.
* Keep insertion-only (even internal), rename/move, split/merge, unresolved
  identity or source and other ambiguous cases separate. Do not silently score
  those methods as negatives. Track their inclusion separately. A verified
  unaffected method is a negative. Use independent source review, never a
  ranking or either mapper as reference. No FP/FN estimate for missing inputs.
* For each mapper count predicted, direct TP, verified FP, missed direct FN,
  ambiguous inclusions and rejected cases. A rejection is an abstention and
  misses verified direct labels in the end-to-end tally. Preserve original
  universe and exact case. No synthetic row enters historical counts.
* Rescore only if case, candidate identity/order and the original predictions
  for both arms are authenticated by the pinned evidence, with original labels
  reproduced. Never rerank, impute or infer from rounded aggregates. Compare
  the same cases with nonempty resolved targets, at original cutoffs, using
  the same rankings and reporting paired wins/losses/ties and net differences.
  Exclude unresolved targets from the primary comparison. Keep unmatched cases
  unknown. Zero comparable pairs means no identified change, never zero gain.
* Hash inputs and deterministic outputs. Run a legacy control and repeat the
  patched entry point. The target is a changed-method proxy, not causal truth.
