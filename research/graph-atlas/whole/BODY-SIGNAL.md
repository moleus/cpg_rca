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
export PYTHONPATH="$PWD:$PWD/whole:${PYTHONPATH:-}" PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
: "${BODY_CACHE:?choose a fresh external directory}" "${W:?set the mirror root}"
(cd whole && python3 -Bm unittest test_body_signal test_any_edit test_choice test_transfer) &&
for wave in ninth tenth eleventh twelfth thirteenth fourteenth
do
  export ATLAS_INTAKE=$wave RUN="$BODY_CACHE/../run-$wave"
  mkdir -p "$RUN" "whole/results/body/$wave" || exit 1
  python3 -Bm atlas.body_project "$W" || exit 1
  src="whole/results/body/$wave/source.csv"
  if test -f "$src"
  then cmp "$BODY_CACHE/$wave/source.csv" "$src" || exit 1
  else cp "$BODY_CACHE/$wave/source.csv" "$src" || exit 1
  fi
done &&
python3 -B whole/body_rank.py "$BODY_CACHE" whole/results/body/fourteenth fourteenth &&
python3 -B whole/body_rank.py "$BODY_CACHE" whole/results/body/future future
```

Use a disposable copy for a refit. To check a separately rebuilt cache against the published results, omit the two fits and run the following from the atlas directory.

```sh
python3 -B whole/body_audit.py "$BODY_CACHE" &&
python3 -B whole/verify_transfer_lab.py body "$BODY_CACHE"
```

## Results on known reports

All six manifest checks and Git object reads succeeded locally with lazy fetching disabled. The 232 reports cover 297,026 Java file occurrences including repeated files across parents. Each [audit row](results/body/cache-audit.csv) binds one feature array to a per-wave source.csv, archive order, parent and manifest. There were 3,112,923 candidates and no invalid intervals in 3,112,864 declarations. For 1,218 of those declarations the tokenizer retained no terms.

The other [59 entries](results/body/unbound.csv) were existing prior-only keys in 14 reports (33 in ODE and 26 in Drill). At the same path 50 had a same-name declaration with an overlapping but different interval, one a disjoint interval, five only other names and three no declarations in the candidate archive. We retained each prior with zero body evidence and did not guess an identity. Together these groups explain all 1,277 empty term sets.

There were 976 distinct source points counted within 114 reports. Only 111/232 reports had a positive point-channel score, including 41/79 in development. Frames supplied positive evidence in 129/232 and 45/79. These are measurements of usable evidence in issue text under this parser. They cannot establish how much of a live application's output was omitted.

The first fit used 153 earlier reports. Results on the [known 79](results/body/fourteenth/paired.csv) use the worst position of every tie, with all candidates retained.

| Model | Top 1 | Top 3 | Top 10 | Gained / lost vs prior | MRR@30 | Project sign-flip p for Top 10 |
|---|---:|---:|---:|---:|---:|---:|
| Initialized prior | 9 | 11 | 22 | — | .1592 | — |
| Body mass | 6 | 13 | 23 | 2 / 1 | .1401 | 1 |
| Body boundary | 7 | 12 | 24 | 4 / 2 | .1506 | .75 |

Boundary gained three and lost one in Drill, gained one in PDFBox and lost one in Pig. Outside Drill the net change was zero. Both objectives reduced Top 1 and MRR@30. The two extra Top 10 hits do not establish an improvement on new reports. See [all changes](results/body/fourteenth/changes.csv), [channel coverage](results/body/fourteenth/coverage.csv) and [cutoff ties](results/body/fourteenth/cutoffs.csv). The verifier reconstructed all 237 ranks from the saved coefficients and matched the stored candidates through the cutoff. The subsequent [232-report fit](results/body/future/weights.csv) exports weights only.
