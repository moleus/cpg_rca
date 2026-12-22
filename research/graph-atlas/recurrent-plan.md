# Which methods rank highly for many different reports?

[Reused events](event-reuse.md) and [rotating log observations](scope-results.md) suggest a test of method specificity. This retrospective experiment uses only the 228 historical cases and two frozen baseline orders. It does not open a new project or revise the earlier independent results. Other reports may be later in time. Conditioning on the full cohort makes this a diagnostic with access to unlabeled peer reports.

Identify a method family by its repository, full relative path and method name, ignoring line shifts and overloads. For every other report containing that family, take its best baseline rank r across overloads. Include all candidate rows. The exposure E is the integer mean of floor(1,000,000 / (10 + r)), with zero when there is no peer. Each peer contributes once. Remove all copies of the current report before averaging.

**Primary comparison.** Order by increasing baseline rank multiplied by (1,000,000 + 10E). Compare with registered on all 228 and report paired changes in the 145 difficult cases, 101 outside archive projects, 83 nearer cases and 22 with no mixed path. Keep repository singletons. Scores receive candidate identities only for grouping, plus pre-fix features and existing ranks. Never use rank changes, edits, mechanisms or labels as features.

Controls reward recurrence or permute exposure factors among eligible methods with the candidate-order seed. A separate data rule gives a factor of two to eligible methods with a receiver route when the same method family occurs in other reports but has no receiver route there. Try that rule alone and with the exposure penalty. Also compare the [distant preference](distance-results.md) with its order within tiers adjusted for recurrence. Check both prior orders, including every tied or unmatched row.

[Scorer](atlas/recurrent_rank.py) · [Replay](atlas/recurrent_replay.py). Publish 3,648 complete vector receipts first. Verify both whole base orders and both distance orders against their original rank digests. Rebuild and verify all receipts against the published commit before opening the historical evaluation tables.

```sh
export PYTHONPATH="$PWD:$PWD/whole"
python3 -Bm unittest atlas.test_recurrent_rank
python3 -Bm atlas.recurrent_replay "$LAB" /dev/shm
python3 -Bm atlas.recurrent_replay "$LAB" /dev/shm "$RECEIPT_COMMIT"
```
