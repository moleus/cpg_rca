# Saved evidence for the 10 December RCA study

Start with the [research report](../../../docs/research/2026-12-10-ranking.md)
and the [meeting brief](../../../docs/research/2026-12-11-meeting.md).
The [workflow](../../../.github/workflows/rca-ranking.yml) gives the full commands
for both cohorts. It fixes package versions and validates the public source files.

## Primary records

- `re3-scores.json` and `re2-scores.json`: all eight fixed ranking methods.
- `re2-fixed-re3-calibration-scores.json`: the separate threshold-transfer check.
- `review-fix-parity.json`: predictions stayed equal after reliability fixes.
- `local-primary-evidence.tar.xz`: local predictions, labels, source validation,
  and the exact 12 input packets from the primary agent pilot.
- `local-primary-evidence-manifest.json`: file sizes and SHA-256 values for that archive.
- `local-full-command.json`: the local external process measurement.
- `local-test-summary.json` and `local-test-results.xml`: the final local regression gate.
- `initial-actions-evidence.tar.xz`: the first successful Actions replay.
- `actions-replay-1-evidence.tar.xz`: the first full two-cohort replay, including
  the failed sensitivity step. Its status and source hash mismatch are preserved.
- `final-actions-evidence.tar.xz` and `final-actions-summary.json`: the successful
  full replay and comparison with frozen results. The archive includes the verifier.

Extract an archive into a new directory. Its manifest identifies each input and
result. Source logs and metrics are public RCAEval data. The source manifests
pin one dataset revision; the workflow does not download the latest revision.

## Separate secondary records

- `drain/`: the fixed Drain3 control and its raw evidence archive.
- `../rca-ranking-2026-12-10/metrics-exploration/`: the metric control.
- `../rca-ranking-2026-12-10/metrics-sensitivity/`: one fixed sensitivity check.
- `agents/` and `agent-results.json`: the primary six-case agent pilot.
- `agent-packets-v2/`, `agents-v2/`, and `agent-v2-results.json`: the targeted
  post-hoc check of one input omission. Do not combine it with the primary pilot.
- `structured-error-data-audit.json`: missing error details in one source file.

## Local commit history

The public branch was uploaded as content-identical snapshots. Some protocol
and provenance records refer to the original local commit IDs. The
`local-research-history.bundle` file retains those commits and the separate fix
branches. Its adjacent JSON file records its hash, heads, and prerequisites.

The tested source snapshot maps these IDs:

| Item | SHA |
|---|---|
| Local source commit | `4433365f8e86eb34f26144a72eb445f020088445` |
| Public source commit | `e7841a6066c4b6249ecc2e7e74a1873b54f1e341` |
| Exact common content tree | `2941f82c4b78c2d15e5001f2511efbdc174c8a4f` |

Successful full replay: [Actions run 48546515279](https://github.com/moleus/cpg_rca/actions/runs/48546515279).
Each matrix job reports 303 passed tests and 62 passed subtests. The two missing
LogSynthFSM tests are explicit skips. JUnit's aggregate count includes subtests;
its 367 total entries must not be reported as 367 ordinary tests.

In a full clone of the fork, import the preserved branches into a separate
remote namespace. This does not move your local branches:

```bash
git bundle verify eval/results/research-2026-12-10/local-research-history.bundle
git fetch eval/results/research-2026-12-10/local-research-history.bundle \
  'refs/heads/*:refs/remotes/rca-local/*'
git show 2690a15:eval/ranking/drain_protocol.md
```

The bundle requires the public commits `859f306` and `a8b8ab1`. A shallow clone
must fetch the missing history first. Local commit timestamps preserve the work
record; they do not constitute external preregistration. The reports mark
secondary and post-hoc analyses explicitly.
