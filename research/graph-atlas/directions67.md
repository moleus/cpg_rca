# Which direction leads to an edited method?

[Full Java graphs](whole/Whole.java) record which observed log or frame method can reach an edited declaration by calling other methods, by moving to callers, or by moving in either direction. The [first audit](results/directions67.csv) compares these three searches on all 650 edited methods in the 145 historical difficult reports. Each column counts methods. The category gives precedence to any one-direction connection in the report.

| Link from observation to at least one edit | Difficult reports | Misses with only a call walk | Of those on separate projects |
|---|---:|---:|---:|
| Down through callees | 6 | 1 | 1 |
| Up through callers | 1 | 0 | 0 |
| Only by changing direction | 116 | 40 | 31 |
| Only beyond 24 edges in mixed search | 0 | 0 | 0 |
| No mixed walk at any depth | 22 | 0 | 0 |

The 41 misses have no hit in any of [ten previous orders](chooser63.md), no edit on an unlimited receiver path, and at least one edited method reachable by the mixed call search. MASSEMBLY-333 is the one forward case. Direction-specific searches stop at 24 edges. The longer mixed search does not distinguish a longer one-direction path from a walk with turns. All Java files remain eligible. The graph describes potential calls. Neither execution order nor transfer of a value follows from a call walk.

## Replay of the first shortest walk

[The second audit](whole/turns67.py) replays the archived breadth-first tree P7 for each of the 228 historical reports. Check compressed bytes, uncompressed stream, graph hash, root roles, visited count and each positive mixed distance against the unlimited search through depth 24. A recorded step U moves from a callee to its caller. D moves from a caller to a callee. Each trace starts at the observation and ends at the edit.

| Sequence | Interpretation | Ranking arm |
|---|---|---|
| U followed by D, one turn | A caller can reach both methods | siblings |
| D followed by U, one turn | Both methods can call the same helper | shared |
| Two or more turns | A chain of such links | multi |
| Only U or only D | A directed call path | included in production |
| Empty | Root or no recorded path within 24 edges | unmarked |

Each letter in a one-turn sequence can repeat. The first path can hide other equally short walks. A single helper called by many unrelated components may connect them all. Even a common caller might invoke the two methods on mutually exclusive branches.

Test a common caller first. Require every method in the stored chain, including the observation, to be production code. Exclude observed methods, distances below three, and candidates with any positive unlimited receiver distance from the bonus. The production arm combines all four nonempty shapes. Rotate the common-caller marks halfway through the eligible declaration order for a size-matched control. Apply the same group-size discount as in [the producer test](producers66.md). Keep all candidates, including unreachable methods, at scoring time.

Report gains and losses against the original distant order on the whole panel, the difficult subset and separate difficult projects. Use the 41 and 32 already selected misses for diagnostics only. A perfect supplement bound credits every original hit and every additional report with a marked edit. All panels here have been opened before.

## Reproduction

Run the first two commands from the Atlas root. Use the private lab from [experiment 60](whole/ANCHORS60.md) on the cloud worker for the replay and repeat with a fresh output directory to compare every byte. Run the final check after [the producer replay](producers66.md).

```sh
prove atlas/directions67.t
perl atlas/directions67.pl | cmp - results/directions67.csv
export PYTHONPATH="$PWD:$PWD/whole" OPENBLAS_NUM_THREADS=1
python3 -Bm unittest whole.test_turns67
for w in ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth
do
  ATLAS_INTAKE="$w" python3 -Bm whole.turns67 "$w" "$LAB"
done
perl atlas/transfers67.pl
```
