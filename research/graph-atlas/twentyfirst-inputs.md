# Prospective test of state evidence across Java methods

The [recent panels](panel-routes.md) have six difficult misses with no receiver path to any edit. One may still find a property setter or a writer to a shared collection. A log message can also name a type even if there is no literal match to a method. [Intake 20](whole/FIT39.md) showed both the cost of a hard distance preference and a gain from following a qualified name. These examples inform this plan. No scores on the new intake or retrospective writer experiment informed the policy.

## Population and decision

Use all [60 pinned repositories](twentyfirst.json), irrespective of observed yield. The [registry](results/reserve21.csv) contains 23 provisionally separate repositories. Prior to this freeze we used names, Git reference and history metadata, and Apache project keys. The release commit must precede downloading report fields. Follow [intake 20](twentieth-inputs.md) for issue selection, chronological links, graph projections, input checks and direct innermost method ownership. The prior ledger contains 5,071 linked reports. Check case and repository identity, commit and report hashes, archive and peer overlap, changed project keys, pre-fix blobs and duplicate observations. Resolve historical Jira keys separately and keep their sensitivity distinct from canonical links. A failed input check stays visible.

Use the [family audit](atlas/families21.pl) to exclude related projects, aliases, shared roots and known revisions from independent claims. Exclude additional detected overlaps. Report a separate sensitivity excluding every Commons component. The primary panel consists of clean strict remote cases on audited separate projects with no edited frame, where the minimum positive mixed call distance to any direct edit is at least three, or no edit is reached. Keep disconnected and distant results separate as well as pooled. Report all projects, audited separate projects, strict remote, cases outside frame files, repeats, mechanisms and incidental edits separately. A failure to compute a graph or rank for an otherwise eligible case counts against the method. Report unmapped cases. Never condition membership on rank, successful retrieval or evidence in the new channel.

The only primary comparison is **state against registered**. A hit means any direct mapped edit has worst tied rank at most ten. At least ceil(4N/5) reports must be hits. For an empty panel the metric is undefined. Publish individual ranks, gains and losses and explain which changes affect behavior. High sample recall alone cannot establish generalization, particularly on very few projects.

## Locked ranking

Use the [blind scorer](atlas/blind21.pl), which adapts the previous loader and calls [state_links](atlas/state_links.py). All seven orders keep the full candidate list. Only observation channels and pre-fix Java sources enter scoring. No labels, project keys, issue summaries, narrative, prior competing tickets, masks or post-fix artifacts enter the choice. Root roles can include method-level frames. No file, method, witness or fan-out budget is applied.

1. Reproduce registered and the previous distant order. The **soft** order starts at minus log of five plus the registered worst rank. Add log of two to production methods outside observed roots that have no mixed path or are at least three calls away. This leaves nearby methods in contention.
2. **Qualified** adds two to soft for production methods in a file uniquely identified by a qualified class name on an accepted log line. Match at least two package components and an uppercase class to a complete path suffix across all regular Java paths. Ambiguity gives no credit.
3. **Writers** adds a bonus to soft. Match get, is and has to set, with, put, add, remove and clear using the exact capitalized suffix. Also match reads and writes by a literal map or property key, or a constant name. Keep explicit this and super members and selected container receiver names local to their source file. Each distinct key contributes once per method per direction. The extraction operates on source spans including comments, strings and nested declarations. It cannot resolve runtime identities, shadowing, stale values or temporal precedence. These are hypotheses kept separate from graph edges.
4. Each observed root supplies unit mass. Every other reader supplies (6 / (5 + registered rank))². Divide by the reader's number of keys. For each eligible writer average these contributions over other methods reading the key, then divide by the number of eligible writers for that key. Eligible writers are production declarations outside the roots. Sum over keys and round to units of one ten-billionth. A writer with fraction f of the maximum positive credit receives log(1 + 5f). Without credit the bonus is zero.
5. **State** adds both bonuses to soft. **Shifted** keeps the qualified bonus and rotates the writer bonus by half the pool rounded down, suppressing the rotated bonus outside eligible writers. Quantize the five new scores to one billionth before ranking. Check all complete orders, counts and ties. Publish and replay prediction receipts before reading target methods or eligibility, then verify the public commit. Preserve all results regardless of direction.

## Reproduction

Run from the atlas directory. The private root W holds the archive and peer projections and the historical ledger. Derive a fresh reader for the new intake. For the preflight the previous reader and the twentieth mirrors must already be present. The numerical tests and graph builds run in the cloud.

```sh
set -eo pipefail
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
shasum -a 256 -c results/twentyfirst-lock.sha256
perl -Iatlas "$W/reader20/check_inputs.pl" --reuse "$W/twentieth-history.csv" --extend "$W/twentyfirst-history.csv" "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" twentieth | cmp - results/twentieth-overlap.csv
echo "aafb8936c618b802064ba090474f00898edf7c01a3675ae250efb71f3a20c38f  $W/twentyfirst-history.csv" | shasum -a 256 -c -
ARCHIVE_INPUTS="$W" prove atlas/reserve21.t atlas/twentyfirst_inputs.t
perl atlas/stage_twentyfirst.pl "$W/reader21"
perl atlas/blind21.pl > "$W/reader21/blind21.py"
PYTHONPATH="$PWD:$PWD/whole" python3 -Bm unittest atlas.test_state_links
```

[Historical replay](atlas/state_replay.py) is a diagnostic on intakes 9–16 and 20, independent of the primary decision. In each wave's restored cloud environment set ATLAS_INTAKE to the wave name and use `python3 -Bm atlas.state_replay "$W" "$LAB"`. LAB is the saved graph root used for distance replay. After collecting all nine tables use `summary` in place of LAB. Append `--verify` to recheck a completed output. Keep all eligible historical cases and both base orders.
