# Which symptoms narrow the set of operations?

In 145 difficult historical reports, 15 contain one of seven failure patterns in a log or an exception header. Ten are outside the [optimistic writer and path estimate](writer-limits.md), including nine classified as conversions. Even perfect use of all 15 could only bring the distant order to **58 of 145** with all other ranks unchanged. On the 101 historically separate reports that ceiling is 40. Adding every triggered report to the seven lists and both optimistic path signals would cover 117 of 145 and 78 of 101. The latter is below the target of 81.

This experiment is retrospective. The choice of patterns used prior error analysis. No rank or symptom here selects the primary model, reports or cutoffs for intake 21. Historical separation from the archives does not make these reports fresh holdouts.

[Observation flags](results/constraints42.csv) · [Triggers](whole/constraints42.json) · [Operations](whole/constraints42.py) · [Replay](whole/replay42.py) · [Checks](atlas/constraints42.t)

## Measurement

Replay the eight historical sets and intake 20 with their original split, label and tie conventions. Compare both registered and distant orders. Confirm candidate identity, all original ranks, source manifests, description hashes and flag values. For all 21 triggered reports read the full snapshot of Java blobs from the pinned parent. For the other 246 explicitly require unchanged positions for every candidate. Keep unmatched rows and invalid spans at zero credit. No file or candidate limit applies.

The query uses parsed log lines and exception headers, excluding suppressed headers. It ignores stack frames, narrative, report titles and patches. The operations cover comparisons, URI conversion, command-line splitting, property access, numeric conversion, byte and buffer handling, and type conversion. For each matching category score a nested sequence of lexical tests on production method spans. Exact reported property access and overlapping class names can increase that score. Take the maximum across categories. Method text includes nested spans, strings and comments, so a match can be incidental. Lexical evidence supplies no proof of a runtime value or even a reachable path.

The main order divides the previous worst rank plus five by two for each level from zero through four, sorting smaller values first. Ties keep the worst possible position. Rotate levels by half the valid population separately for each observation role in original candidate order as a negative control. A sensitivity order puts the highest level first regardless of initial rank. Persist the complete rank hashes before grading each set, cross-check two rank implementations, retain all losses and show all arms. Evaluate the historical difficult subset first. The untouched primary endpoint of intake 21 has priority over these diagnostics.

## Replay

From the same historical and intake 20 environments as [the writer analysis](whole/STATE40.md), run the tests on the cloud worker. The Perl check accepts a common archive directory containing all nine issue caches. Without this input it audits the published flags and bounds.

```sh
ARCHIVE_INPUTS="$W" prove atlas/constraints42.t
export PYTHONPATH="$PWD:$PWD/whole" GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
python3 -Bm unittest whole.test_constraints42
ATLAS_INTAKE="$wave" python3 -Bm whole.replay42 "$W" "$LAB"
ATLAS_INTAKE="$wave" python3 -Bm whole.replay42 "$W" "$LAB" --verify
```

The first invocation for a wave writes new tables to an empty destination. With published tables, use the verification mode only.
