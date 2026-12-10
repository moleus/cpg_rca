# Edge and transition ablation

Use the identical RCAEval RE3-OB and RE2-OB cohorts and original injection boundary from PR #9. The existing log score is the control. The two new channels are (1) before/after changes in observed parent-child cross-service spans, and (2) before/after changes in observed log-site pairs permitted by saved CPG-derived FSM transitions. Combine them with fixed equal-weight reciprocal rank fusion. The true service label is used only in evaluation.

Controls: relabel RPC targets, relabel graph node identities, count unrestricted log pairs, count individual matched log sites, and compare a caller-directed RPC vote. Report top-1, top-3, pessimistic MRR, per-case gains/losses, missing evidence and coverage. No tuning against incident labels.

The primary log sequence signal requires an explicit trace identifier, uses span IDs when available, rejects tied timestamps and breaks at unmatched logs. A trace ID alone does not guarantee sequential execution; a static pair is a possible continuation, not proof of a full path. The separate temporal proxy permits uncorrelated service logs and is exploratory only. Missing telemetry does not establish a missing call. Static graph-to-image correspondence remains unverified. Ranking is at service level; code-level localization needs other labels. Runtime edge direction is a candidate heuristic, not proof of causation.

Run the Edge and transition ablation workflow. The workflow also checks synthetic edge and sequence fixtures before replay. No results are claimed until the runs complete.
