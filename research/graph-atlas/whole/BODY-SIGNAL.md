# Which state appears in a failure observation?

The [earlier lexical baseline](../atlas/rank.py) counts tokens in the logging query. Here a separate source of vocabulary comes from the actual line reported in a stack frame. For example, a null dereference may mention no map in the exception. The frame can point at an access through a named map. A distant method that also mentions this map on an assignment line is worth testing even if no call to it appears in the trace.

## Protocol

Use the complete Java manifests and the exact candidate order from the archived all-method run. Recompute the Git tree, file list, manifest digest and Git object hash of each source. Read descriptions by the pinned four-field hash. Use the existing line parser for log lines, exception headers other than suppressed ones, and frames. Never add Jira summary, narrative, changed files, new code, target names or path diagnostics to the query. A Jira quote may still have been edited after the incident.

Within each parent, take file stem, method name and positive line from every parsed frame. Ignore a line unless exactly one method declaration with that name and stem covers it. Give ambiguous, missing or out-of-range points no source-line vocabulary. Two different overloads or packages covering the same frame can cause this abstention. Keep the methods in the ranking. A stale coordinate could still resolve to a different expression.

Build five channels. The first four use logs, headers, frames and the source text at unambiguous points separately. The fifth uses the combined query but matches only on lines with a possible assignment or a mutation verb. Extract alphabetic camel-case parts of at least three characters and their within-line consecutive pairs after dropping common words. Each shared term contributes once per method per channel with weight log((N+1)/(df+0.5)), where N counts nonempty method texts and df counts methods that mention the term. Divide by the square root of one plus term count relative to its mean. Include comments, literals and nested declarations within each interval. This is a lexical approximation. Numeric values, runtime object identity and the execution order of writes cannot be inferred. No additional call or data-flow edge is asserted.

Keep the log prior rank, prior score, retrieval flag, production flag and off-root flag. Each channel contributes log(1+strength), its share of the strongest candidate, and 1/(1+rank/10) on production methods outside observed roots with positive evidence. Use the last rank of each tie for features and final scoring. No scores or candidates are discarded. Export the candidate-order and score hashes, unbound ranges, term counts, coverage of prior misses and all methods tied at the cutoff. The local feature cache contains no raw messages.

Compare [mass and boundary](ANY-EDIT.md) with the same fit and penalty settings. Use the 153 earlier reports to score the known 79 as a development exercise. Fit both on all 232 for the next independent evaluation. Choose the primary policy on past waves alone and record the choice before opening any new targets. The replay's independent comparison starts with that subsequent intake.

## Cloud replay

Use the complete source mirrors, Jira caches and environment used for [the graph census](FOURTEENTH.md). Run from the atlas directory. Keep BODY_CACHE outside the checkout. Save each source.csv and rebuild the per-case arrays as needed. The first command checks source alignment, ambiguity, permutation, coverage and held-out role masks on fixtures.

```sh
(cd whole && python3 -Bm unittest test_body_signal test_any_edit test_choice) &&
for wave in ninth tenth eleventh twelfth thirteenth fourteenth
do
  ATLAS_INTAKE=$wave python3 -Bm atlas.body_project "$W" || exit 1
done &&
python3 -B whole/body_rank.py "$BODY_CACHE" whole/results/body/fourteenth fourteenth &&
python3 -B whole/body_rank.py "$BODY_CACHE" whole/results/body/future future
```
