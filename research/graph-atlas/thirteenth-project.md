# Which methods compete to explain the same symptom?

[Input checkpoint](thirteenth-inputs.md) · [Paired projection](whole/ninth_replay.py) · [Score](whole/choice.py) · [Controls](whole/test_choice.py)

## Frozen endpoint

Use **flow** on the clean strict off-stack population of the thirteenth intake. Freeze the eligibility and root ledgers before publishing ranks. Report a hit when at least one uniquely mapped edit has worst rank at most ten. A missing build or unmapped report counts as a miss. Report any incomplete run as incomplete and stop the estimator on an inventory mismatch. Require at least ceil(0.8 × N) hits for a nonempty population of N primary reports. Report the full intake, clean intake, unique primary, outside-frame-file primary and each project separately. These secondary results cannot substitute for the endpoint.

Keep the historical initialized score, hard receiver filter, distance, stored and supplied diagnostics. Compare flow against initialized and against context, a refitted control without the additional data paths. Both fitted models use the historical score, which already includes earlier graph information. Only the incremental contribution of the full-project paths is at issue. The expanded graph uses every regular Java source and all matched roots. The original truncated root view provides a measurement of newly recovered evidence. No method is removed for being off a call chain, lacking a binding, or falling outside production. Keep unmatched historical candidates. Preserve the parent, pre-fix evidence and processing definitions from the intake protocol. The new intake excludes src/it from production and adds the logger and syntax coverage corrections. Report these representation changes separately from score differences on the same inputs.

## Why these signals

[CONTINUUM-1988](twelfth-review.md) illustrates the ambiguity. A handoff is easy to find, yet the bad initialization occurs earlier. In [PHOENIX-1005](route-breaks.md) an old copy can escape through a local. Other reports lack seeds entirely. A hard reachability rule loses those reports. A single fixed bonus for all writers also [failed to transfer consistently](producer-gate.md).

Fit one conditional distribution over **all** candidates of each training report. The 144 historical primary reports across four disjoint intakes and 30 repositories contain 1,624,032 candidate occurrences and 688 edited-method labels. Include every negative. A report contributes one log-sum-exp of its candidate scores minus the mean score of its uniquely mapped edited methods. This gives each report total target mass one even when the patch touches many methods. Minimize the sum plus squared distance of the coefficients from a fixed reference. That reference puts weight one on minus log(1 + worst initialized rank / 10) and zero elsewhere. Equal scores always receive the last position in their tie. There is no tuned threshold or tie break by method ID.

* Context uses the prior and rank, presence in the prior pool, production status, method and file shape, action words, old and expanded root membership, root-file membership and identifier terms shared with observed methods or files. Term matches are discounted by the square root of the number of methods or files containing the term.
* Flow adds bounded and unbounded paths, frame and exact-line routes, reach with expanded roots, density and proximity of paths in a file, and the stored, supplied and constant evidence from the paired replay. A second copy of selected signals is divided by the square root of the number of competing methods carrying that signal. A writer flag comes from the chosen shortest witness in the value graph. A missing flag cannot establish that no write occurred.
* Omit project names, issue IDs, patch contents, changed-method counts and eligibility flags from the feature matrix. Use edits only for historical supervision, eligibility and outcome measurement. Enforce disjoint report IDs and repositories across waves. The historical initialization has its own earlier 387-report training set and 200 reproduction checks.

Publish the two coefficient vectors, per-report ranks, group counts with paired wins and losses, and each method in the pessimistic Top 10 with its inputs. The dot product reconstructs each fitted score. Do not select the better model after looking at the thirteenth outcomes. Mechanisms and actual runtime values still need separate confirmation. Patch localization is a proxy for causal localization.

## Cloud replay

From whole, use a single numerical thread and the validated paired projections. The twelfth rerun trains on the first 118 reports. Its outcomes have been examined in earlier research, so this is a retrospective check. The thirteenth run trains on all 144 and shares no new labels with training. The protocol is frozen before either new fit. Keep published results separate from scratch reruns.

```sh
python3 -Bm unittest test_choice &&
python3 -B choice.py twelfth "$RUN/choice/twelfth" &&
python3 -B choice.py thirteenth "$RUN/choice/thirteenth"
```
