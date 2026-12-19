# Collection and construction paths, controls and failed predictions

This extension follows the [element protocol](../project-elements.md) after outcomes and [patch reviews](../tenth-review.md) were available. Keep the 41 and 32 primary reports unchanged. The distance comparison here uses unlimited depth. The earlier thresholded action matcher and the history controls are separate experiments. No score weights or label-based features have been changed.

## Compiler controls

[Probe outputs](results/tenth/elements/probes.csv) are identical [on both builds](results/ninth/elements/probes.csv). Only authored programs and isolated fixture methods are executed. Compiler processing of the Apache snapshots reads all Java source files at the pre-fix parent without builds or annotation processing.

On JDK 21, looking up Collection during visitor construction implicitly parsed the compilation task before the explicit inventory pass. This produced an endPosTable error. The visitor now delays lookup until attribution has finished. The first successful probes counted a syntax digest as an early read in every case. The H and U record types were already in use for AST digests and unresolved calls. The new observer emits EARLY, DIST and LINK records, with a separate class directory per intake. Per-edge coordinates allow checks beyond the count of reachable methods.

The insertion and bulk-copy fixtures both change when the input goes from zero to one. The new graph finds paths of length four and five respectively. A different list, size alone and a later write stay disconnected. Two negative cases still have a route. Clearing the list overwrites the element. In the early-exposure fixture a listener copies the default value before the real assignment. Only this fixture has the beforeInit marker, yet the original path through the later write persists. The control with the assignment first changes its output and has no marker. Distinguish exposure to a default value from influence of the subsequently assigned value.

## Independent tests with isolated JDK fixtures

* [LENS-439](../project-cache.md) · [36 runs](results/ninth/cache-probe.csv). With a reader observed blocking on the same map, a concurrent fill of the same key causes a null dereference in all three parent runs and none after the fix. Cold, warm, other-key and cache-disabled controls succeed on both. Missing metadata still produces a null dereference in both versions. The stack lines alone cannot disambiguate these mechanisms.
* [JSPWIKI-102](../project-names.md) · [32 call observations](results/ninth/mail-probe.csv). With a working naming service and a rejected local session, the old pair logs failure twice. Changing just the initial flag succeeds twice. With both edits the first call uses the naming service and then disables the flag. The second call falls back to local delivery and logs an error. This uses substitute sessions without a network or transport.
* [NUTCH-2386](../project-actions.md) · [134 paired inputs](results/ninth/path-probe.csv). Only ASCII 123 and 125 and the synthetic path containing raw braces change. The new escapes pass the JDK URI constructor. Five other path controls stay valid. The fixture checks normalization and syntax, without an HTTP client or a live request.

## Frozen action test on all 180

[Per-report ranks](results/tenth/tenth-actions.csv) · [Threshold table](results/tenth/tenth-actions-summary.csv) · [Method matches](results/tenth/tenth-actions.tsv) · [Return candidates](results/tenth/tenth-returns.tsv)

The [previously fixed threshold of two](../project-actions.md) enables the text bonus on one of 41 hard reports and ten of all 180. None of the two and fifteen proposed declarations respectively is a target. Combined with returned receivers, the rule keeps 11/41 and 42/180 relative to distance alone. The sole receiver proposal in the full intake is outside the targets. Even removing the text cap gives zero target matches among 342 candidates. The earlier development gain of two hits on 32 did not carry over. No Jira description is included.

## Ninth pre-report history

[Individual ranks](results/ninth/ninth-history.csv) · [Paired uncertainty](results/ninth/history-summary.csv) · [Prior protocol](../project-history.md)

The Git history job confirms the original ranks, candidate counts and mapped targets for all 215 reports. The combined rule preserves 11/32 with one gain and one loss, 11/30 on unique inputs and 9/26 outside frame files. In the full intake it increases from 36 to 39 with six gains and three losses, project sign p = 0.25. The activity-only control gives 12/32. This is post hoc on ninth. The [tenth history replay](TENTH.md#pre-report-repository-history) is already published.

## Replay

From graph-atlas use the same W and a fresh RUN as in the element protocol.

```sh
export W RUN
prove atlas/*.t
python3 -Bm atlas.test_project_history
ATLAS_INTAKE=ninth python3 -Bm atlas.project_history "$W" > "$RUN/ninth-history.csv"
for name in mail cache path
do
  python3 -Bm "atlas.${name}_probe" "$W" > "$RUN/$name-probe.csv" || exit 1
done
perl atlas/project_returns.pl "$W" tenth "$RUN/tenth-returns.tsv" "$RUN/tenth-actions.tsv" > "$RUN/tenth-actions.csv"
perl atlas/action_gate.pl "$RUN/tenth-actions.csv" > "$RUN/tenth-actions-summary.csv"
ATLAS_INTAKE=tenth python3 -Bm atlas.element_paths "$W" --probes
ATLAS_INTAKE=tenth python3 -Bm atlas.element_paths "$W"
ATLAS_INTAKE=ninth python3 -Bm atlas.element_paths "$W"
(cd whole && python3 -B history_check.py --ninth)
```

## Ninth element experiment

[Graph identities](results/ninth/elements/build.csv) · [Ranks](results/ninth/elements/ranks.csv) · [Distances](results/ninth/elements/distances.tsv.gz) · [Links](results/ninth/elements/links.tsv.gz)

On the 32 primary reports the unrestricted receiver search reaches a labeled method in 18. Virtual dispatch raises that number to 25. Elements and construction order add no further report. Every arm scores 12/32 in the first ten. The independent [historical replay](PAST-RANKING.md) also checks the literal-package issue separately.

## Tenth element experiment

[Graph identities](results/tenth/elements/build.csv) · [Ranks](results/tenth/elements/ranks.csv) · [Distances](results/tenth/elements/distances.tsv.gz) · [Links](results/tenth/elements/links.tsv.gz)

All 41 primary snapshots matched the stored graph and receiver distances. The 45,727 Java file occurrences include repeats across revisions. Reachability rises from 27 to 29 reports with dispatch and stays at 29 with 69,135 element links. All five arms achieve 11/41. These are counts of reports with a path to any mapped edit and reports with a hit in the first ten, respectively.

* GOBBLIN-905 has the only construction-order link across both intakes. It connects method 13936 at line 173 to method 13965 at line 61. The target already ranked second. Reading the field before the later assignment is distinct from propagating the assigned value.
* FALCON-1402 goes from rank 113 to 76 with dispatch and to 77 with collection elements. The original visitor misses the chain from the static factory call to the result of buildCoords. The extra reachable declarations can dilute the rank even as they improve graph coverage. See the [original review](../tenth-review.md).
