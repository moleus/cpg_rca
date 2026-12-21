# Eighteenth project test, registered before reading reports

[Seventeen pinned repositories](eighteenth.json) · [Identity check](prospective-projects.md) · [Locked files](results/eighteenth-lock.sha256) · [Scoring code](atlas/eighteenth_policy.py)

## Question and limits

Does an isolated expression on an observed frame line improve the diagnostic union on new hard reports? The EAGLE-491 constructor motivated this test. In the [earlier score receipts](whole/results/line-transfer/receipts.csv) the isolated rule marked only that one method across 238 reports. At registration the previous ranking results and the trigger frequencies are known. The unqualified distance-two rule triggered on 110 of those reports. No evidence yet supports transfer of the isolated rule. Freeze the two comparisons before opening new tickets. Use no test feedback in fitting or rule choice.

## Acquisition and independence

Follow [intake 17](seventeenth-inputs.md) for all 17 pins, including projects with no eligible cases. Read all pages of fixed Jira bugs in descending key order. Preserve the field hashes, timestamps and counts at each step. Link by a unique preselected non-merge and non-revert issue reference and require a change in an existing production Java file. Check fix time against the parsed issue creation time and verify the direct parent.

Use the full pre-fix Git tree of each linked report. Include all regular Java paths in every module, tests, examples and generated sources. Record links, nonregular Java entries and submodules separately. No file budget or candidate cutoff. Count omissions and parser failures even if no methods result. Report failed projects or incomplete source coverage explicitly. Never claim a complete test on partial collection.

Check archive keys, repositories, revisions, the peer catalogue, the casebook and all 4,927 earlier linked incidents. Require exact identity with the earlier history ledger, including the 81 from intake 17. Score the same strict, clean remote cases as intake 17. No recognized frame may contain an edited method. Clean excludes earlier raw log, normalized log and old production blob matches. Keep within-repository repeats visible and show a sensitivity excluding every such repeat. Report the subset outside frame files too.

The primary independence group is **ACE, BIGTOP, CLOUDSTACK, FOP, HTRACE and TUSCANY**. Report the ten Commons projects and MRESOLVER as a related-family transfer check in a separate table. Also give all repository-disjoint counts, never substituting either secondary group for the primary group. An empty group is unassessable. The split is by project identity. It makes no claim of independence between issues within the same repository.

## Scores and publication order

1. Publish acquisition, chronological links, overlap, all parent manifests, eligibility and observation counts. Report prior rank availability in the audit. Keep the scorer isolated from case keys, project group, prose, summaries, fixes, edits and labels. Allow only the pre-fix features and the four [registered channels](atlas/sixteenth_predict.py).
2. Reproduce the seven [previous scores](atlas/seventeenth_predict.py) with the original weights and gates. For adaptation use separate routing code. All rows remain, including unmatched candidates. Compute both previous and all-root graphs. Check path counts, graph digests, method order, expression coverage, symbols, unbound variables and unvisited calls. Record each step from retrieval to hard filtering even when it loses hits.
3. **Primary ranking** is `isolated` over the intake 17 `union`. Promote only declared production methods with all_raw_exact equal to two, all_raw_methods negative and all_deep_receiver negative. Preserve the old order and all ties within the two groups. With no promotion use the original vector. Compare the broader `two` tier with only the exact-distance condition, retaining the production and declaration checks. Score every candidate. Use the same rule on every project.
4. Save the nine ordered score digests and tie blocks, verify the published revision and replay them before joining edit labels. One hit means any uniquely mapped edited method at worst tied rank 1–10. Keep missing predictions and empty eligible label sets as misses. Show paired gains and losses against the union. Record the number of cases needed as the smallest integer at least four fifths of the denominator. A small successful cohort alone cannot establish generalization.
5. Keep the negative results. Separately inspect the changes and distinguish incidental edits, changes to reporting, and changes to behavior. Never use that later review to choose an arm or replace the registered denominator.

## Verification before collection

```sh
shasum -a 256 -c results/eighteenth-lock.sha256
cmp eighteenth.json results/prospective-projects.json
perl atlas/prospective_pins.pl eighteenth.json "$W/peer-hard-audit.csv" "$W/casebook-peer.txt"
prove atlas/cohort.t
```

Generate the previous ledger with the intake 17 overlap command plus `--extend "$W/eighteenth-history.csv"` into a fresh path. Expect 4,927 data rows and SHA-256 `98a743d2d8e6ad9c01bbc45a2d2f39c52fa4c09bdca3aded8b2abda267488184`. Reuse it for the next overlap check. Run the policy tests on the cloud worker before scoring.

```sh
PYTHONPATH="$PWD:$PWD/whole" python -m unittest atlas.test_eighteenth_policy
```
