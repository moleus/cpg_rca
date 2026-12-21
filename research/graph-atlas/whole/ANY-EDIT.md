# Can changing the loss recover a missed report?

A hit requires any one uniquely mapped edit within ten places. Of 232 difficult reports across six waves, 129 have multiple targets. An edit records a changed method. The method that caused the failure may differ. The existing conditional model gives equal target mass to every edited method in a report. This comparison varies the loss while holding features, training cases and candidates constant.

## Protocol before evaluation

Reuse `choice.matrix` over every method, including tests and the zero-prior tail. Never insert an edit into the candidates. Validate prior rank, unique labels and complete mapping for every primary case. Score before adding a wave to training. Projects and issue IDs must be disjoint across waves. The twelfth, thirteenth and fourteenth waves have already informed research, so all three comparisons are retrospective.

| Previous cases | Evaluation | Primary cases |
| ---: | --- | ---: |
| 118 | twelfth | 26 |
| 144 | thirteenth | 9 |
| 153 | fourteenth | 79 |
| 232 | save weights for future use | no score |

Use the same initial vector, one on the log prior rank feature and zero elsewhere. Write the initialized rank and all three models. Flow uses the original uniform loss. Mass minimizes minus log total softmax probability of edited methods. Boundary approximates the number of unedited methods ahead of the best edit. It uses a smooth maximum over edited scores and logistic comparisons at temperature 0.15. For a count u the loss is u/(u+9.5) + 0.1 log(1+u). The log term keeps a gradient for distant misses. Both losses use a squared penalty around the initial vector with multipliers 1 and 0.15 respectively. Boundary is a nonconvex surrogate. Equal scores at the cutoff can be optimistic in training. In evaluation all methods tied at tenth are archived, all receive the last rank of the tie and rank zero is a miss. Report gains and losses at the report level.

Run from this directory on the cloud worker with `python -m unittest test_any_edit test_choice` and `python any_edit.py results/any-edit`. Predeclare the boundary model as the primary loss comparison against initialized rank. Never select the best arm on a fresh wave. A later prospective model using additional observations must be specified separately before inspecting fresh labels.

## Results on the historical waves

Changing the loss failed to improve the initialized ranking on the 79 development reports. Boundary gained SCM-216 (15 → 9) and lost DRILL-4964 (5 → 14) and PDFBOX-1323 (1 → 11). Its Top 1 fell from nine to six and MRR@30 from .1592 to .1321. Its one gain came on a single-edit report. On the 41 multi-edit reports it fell from 13 hits to 11, with zero gains. The two-sided sign-flip p for all 79 is 1.0, using each project's net hit change as one block.

| Train → evaluate | Initialized | Flow | Mass | Boundary | Boundary gains / losses vs initialized |
|---|---:|---:|---:|---:|---:|
| 118 → [26](results/any-edit/twelfth/cases.csv) | 8 | 11 | 9 | 9 | 1 / 0 |
| 144 → [9](results/any-edit/thirteenth/cases.csv) | 4 | 4 | 4 | 4 | 0 / 0 |
| 153 → [79](results/any-edit/fourteenth/cases.csv) | 22 | 19 | 19 | 21 | 1 / 2 |

Across the three retrospective tests initialized, flow and boundary each find 34 of 114. Mass finds 32. The equal totals hide different decisions. No model changes any hit on the nine thirteenth-wave reports, so this wave has no change rows. On the 79, flow gained three and lost six. Mass gained one and lost four. The [full change list](results/any-edit/fourteenth/changes.csv), [groups](results/any-edit/fourteenth/groups.csv) and [paired statistics](results/any-edit/fourteenth/paired.csv) keep every case. The required 64 of 79 remains unmet. The [232-case weights](results/any-edit/future/weights.csv) have no associated evaluation here.

### Independent checks

From whole, run `python3 -B verify_transfer_lab.py any-edit` after fitting. The [verifier](verify_transfer_lab.py) reads the saved coefficients and uses the same feature definitions. It builds its own target mask, ranks by cumulative score frequencies and checks every method tied at the cutoff against top.tsv. It reproduced 456 rank and threshold decisions over the three waves. Flow coefficients matched the previous choice tables exactly, as did all 114 primary flow ranks. No edit was missing. The [audit](results/any-edit/fourteenth/cutoffs.csv) includes candidate-order hashes, full score-vector hashes, the best edit's worst rank, the tenth score and the ends of its tie block. Existing evidence is checked in place. New supplementary tables are created only when absent. Fits used one BLAS thread, NumPy 2.3.5 and PYTHONHASHSEED=0.
