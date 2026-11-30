# Combining runtime evidence across services

Recorded before running the combined experiment. Previous single-source results have already been inspected. This is a retrospective benchmark, with no prospective incident holdout.

Primary outcome is a unique correct first service within five minutes after the supplied boundary. Secondary outcomes are guaranteed top-three and candidate coverage. RE2 and RE3 supply 360 cases. An unavailable source returns no votes. Missing a correct candidate counts as a miss. All three applications contribute, including Sock Shop where no traces were collected.

Keep the simple baseline fixed: combine the three strongest within-source distribution changes from metrics, the largest log-template mix change, and the p90 self-duration change in spans. Compare rank-only RRF and a sum of scores divided by their within-incident maximum. Count rank ties pessimistically. Traces get one vote even if many internal detectors are correlated. Report the single-source arms.

Learn a second combination from labelled *other* systems, then repeat holding out an entire suite, and finally both the system and suite simultaneously. Features per candidate are relative magnitude and reciprocal position inside each of the same three sources. There are no system, service, case or fault identifiers in the learner. Positive and negative rows within each incident receive equal total weight when both classes are present. Logistic regression uses L2 and C=1, fixed before running. These settings are exploratory. Use the same candidate union for the two full fusions and classifier. Distinguish missing competitors from resolved ties.

Native per-case sign and exact rank changes accompany totals. For combined versus best single source chosen by training Top-1, compute a paired interval by resampling (dataset,service,fault) groups within dataset. Inspect disagreements and unchanged rankings. Cross-system folds may share the same fault label. The joint exclusion also removes suite overlap. The result describes injected service labels. Real alerts, mechanism diagnosis and human utility are distinct tests.
