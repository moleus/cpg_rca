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

## A ceiling imposed by the ranking formula

[Bounds for 32 reports](results/ninth/elements/ceilings.csv) · [Bounds for 41 reports](results/tenth/elements/ceilings.csv) · [Verification](element_check.py)

Changing the graph alone cannot achieve 80% with the existing prior and the positive-distance term. The formula adds 0.32 / (3 + d) for d ≥ 1 and zero otherwise. Its largest possible increment is 0.08. Even an oracle that knows the patch, gives one edited method this maximum and gives its competitors zero cannot move a target into the first ten in 45 of 73 reports. This leaves an upper bound of 28/73 (38.4%) with 59 required for 80%. It applies to the present labels, pool, prior and worst-tie convention. New observations used to recompute the prior, new scoring rules or different tasks could change it.

| Top-10 calculation | Ninth | Tenth |
|---|---:|---:|
| Unchanged prior |11/32|12/41|
| Observed with all extensions including factories |12/32|11/41|
| Give only one target its actual path bonus |13/32|13/41|
| Give only one reachable target the maximum bonus |13/32|14/41|
| Give any one target the maximum bonus, even without a path |14/32|14/41|
| Keep prior hits and allow arbitrary promotion of any reachable target |28/32|33/41|

The last four rows are label-informed diagnostics. The last row allows unrestricted reranking and identifies the limit of reachability with these roots. It does not show how to pick the right method from thousands of reachable declarations. None of these hypothetical ranks is used for model selection.

For each eligible target, leave all other scores at their prior values. Its best possible worst-tie rank equals one plus the number of other scores at least as large as its prior plus the applicable bonus. Take the minimum over targets. This bounds every real outcome because all increments are nonnegative. The offline checker compares binary search against a direct scan for zero and maximal bonus for every mapped target. It also recovers the original initialized rank.

## Additional experiment on missing factory calls

[Java visitor](Chain.java) · [Runner](chain_replay.py) · [Isolated controls](chain_probes.py) · [Outputs](results/chain-probes.csv)

This extension was designed after inspecting FALCON-1402. It operates on an unresolved receiver when the preceding static source method has a declared return type. Look up an unambiguous public instance method of the right name and arity on that type. Require a collection return and a source declaration. Abstain on competing overloads of that arity, applicable varargs and incompatible known arguments. Missing argument types remain uncertain. Transfer only the return into the virtual overlay. The original visitor, graph and scores are unchanged.

Each synthetic program is analyzed with and without a single parameter type. Only complete, valid programs are executed, with the input set to zero and one. The complete versions of all six valid examples have a five-edge route. Removing the type loses all six original routes. Recovery restores a true influence in the simple case, and a false positive when a different implementation always returns seven. It abstains on four valid cases with an overload, varargs, package visibility or instance factory. A seventh program with an incompatible argument fails compilation as intended and gets no link. Missing types can destroy useful paths. Reconstructing the declared type alone does not establish which implementation ran.

| Observations | Ninth | Tenth |
|---|---:|---:|
| Candidates checked |213,988|443,014|
| Mapped edited methods |212|244|
| Additional factory return links |2|65|
| Additional producer to consumer links |0|19|
| Reports with a shorter route to an edited method due to factory recovery |0|1|
| Best edited-method rank changed by factory recovery |0|0|

* [Ninth builds and distances](results/ninth/elements/chains/) · [New links](results/ninth/elements/witnesses.csv) · [Per-target ranks](results/ninth/elements/target-distances.csv) · [Paired changes](results/ninth/elements/changes.csv)
* [Tenth builds and distances](results/tenth/elements/chains/) · [New links](results/tenth/elements/witnesses.csv) · [Per-target ranks](results/tenth/elements/target-distances.csv) · [Paired changes](results/tenth/elements/changes.csv)

In FALCON-1402 the added return links go to lines 44 and 49 in FeedBundleBuilder. The rule cannot distinguish the retention and replication branches. An extra element link now connects FeedReplicationCoordinatorBuilder line 93 to OozieBundleBuilder line 77. The buildCoords route shortens from six to three steps and its rank improves from 238 to 141. The second target doBuild stays at rank 77. Even with an exclusive one-hop bonus their ranks could reach only 43 and 22 respectively. The other 18 new element links repeat the mechanism across Falcon revisions. These are correlated observations.

Dispatch adds 7/32 and 2/41 reports with a path, with exact project sign probabilities 0.125 and 0.50. Adding elements to dispatch increases the total reached by 746 and 1,728 declarations across reports. It improves zero best-target ranks and worsens eight and nine respectively. No primary report enters or exits Top-10 relative to the unlimited receiver search in either series. The beforeInit field records an identified early exposure even in rows for arms without that edge. It does not imply a traversal reached the exposure. See [captured inputs](CAPTURE.md) and [root window controls](WINDOWS.md) for what the search actually observes.

### Reproduce the extension

Use the graph-atlas directory, JDK 21 and the same original RUN and W. The scratch copy of Carriers allows subclassing for this diagnostic. Neither test programs from the projects nor issue snippets are executed.

```sh
export PYTHONPATH="$PWD:$PYTHONPATH"
for wave in ninth tenth
do
  RUN="$RUN/chains" ATLAS_INTAKE="$wave" python3 -B whole/chain_replay.py "$W" || exit 1
done
ORIGINAL_CLASSES="$RUN/carriers/ninth/classes" CHAIN_CLASSES="$RUN/chains/carriers/ninth/classes" python3 -B whole/chain_probes.py > "$RUN/chain-probes.csv"
cmp "$RUN/chain-probes.csv" whole/results/chain-probes.csv
(cd whole && python3 -B element_check.py)
```

The last command alone checks the published files offline. To regenerate, copy build.csv, probes.csv, ranks.csv, distances.tsv.gz and links.tsv.gz from each carriers intake directory to the corresponding results intake under elements or elements/chains, then run element_check.py with --write. It compares all 730 ranks and the original receiver distances, verifies archived graph identities and link counts, and checks that adding links never removes or lengthens a route.
