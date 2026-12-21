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
