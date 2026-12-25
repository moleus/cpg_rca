# Rules written before the recount (2026-12-25, 13:05 MSK)

What changed. The code graph of all earlier runs had defects (wildcard imports, nested classes of an outer parent, calls on constants, calls left of an assignment).
They were found on the test programs of `cases/`, on Defects4J and on the seven development services. No bug of the 72 test projects was looked at.

Recount. Same tables, same settings as run 51682105169 (`--beyond`, 400 rounds, 3 seeds), training on the seven development services, test on the same 4,535 hard bugs of
72 projects (`HELDOUT.txt`; their labels were read for earlier questions, so this is a repeated and not a blind test). Rankers: `flat` no graph, `full` the old graph features on the
repaired graph, `flow` = `full` and the distances along data and control dependences (`v_*`), `flatflow` = `flat` and `v_*`, `turn` and `turnflow` two lists in turn.
Hits: cause in Top-10, worst place among ties. Tests: exact McNemar and sign flips by project. Candidate pool as before (bits 3); a second run adds the 300 nearest methods of the walk
to the pool of every ranker (bits 19).

Expected.
1. The gain of `full` over `flat` is larger than before the repair (+88 of 4,535). Refuted if it is not larger.
2. Primary: `flow` is better than `full`, McNemar and by project p < 0.05.
3. `turnflow` is better than `turn`, McNemar p < 0.05.
4. The gain is not limited to causes one call away: among bugs whose cause is two or more calls away `flow` is better than `flat` with p < 0.05 (`full` was not).
