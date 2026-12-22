# Does protecting five ranks make path promotion reliable?

**On difficult cases, no.** The fixed comparison loses six net hits among 145 historical reports, loses two among the 101 historically separate difficult reports and changes no Top-10 decisions on the eight recent difficult reports. Even the best historical count below is 48/145. The 80% target is 116/145, 81/101 and 7/8 respectively. These datasets and the motivating example were opened earlier. All tests are exploratory.

## Fixed comparisons

Each entry is the number of reports with an edited method in the first ten. Gain/loss pairs use the base shown. The [summary](results/prefix56/summary.csv) includes the complete lists. A group is protected only when its worst tied position is within the prefix. A path can break an unprotected tie. No candidate is dropped.

| Base and rule | Historical hard 145 | Separate hard 101 | Recent hard 8 |
|---|---:|---:|---:|
| Distant | 44 | 32 | 3 |
| Data first | 27 (+2 −19) | 21 (+2 −13) | 2 (+0 −1) |
| Protect 5, then data | 38 (+1 −7) | 30 (+1 −3) | 3 (+0 −0) |
| Protect 8, then data | 43 (+1 −2) | 31 (+1 −2) | 3 (+0 −0) |
| Shift data, protect 5 | 33 (+0 −11) | 27 (+0 −5) | 3 (+0 −0) |
| Call path, protect 5 | 42 (+1 −3) | 32 (+1 −1) | 3 (+0 −0) |
| Far data, protect 5 | 38 (+1 −7) | 30 (+1 −3) | 3 (+0 −0) |
| Common vs distant | 48 (+4 −0) | 35 (+3 −0) | — |
| Common with five protected, then data vs distant | 40 (+4 −8) | 31 (+3 −4) | — |
| Shift both signals vs distant | 34 (+1 −11) | 28 (+1 −5) | — |
| Registered | 39 | 29 | 3 |
| Registered, protect 5 then data | 33 (+3 −9) | 27 (+3 −5) | 3 (+0 −0) |

The two definitions of project independence differ. Recent hard cases already require an audited separate project. The common comparison requires the historical symptom vectors. Intake 20 also has those vectors and its per-wave files retain them. Intake 21 lacks them, so the aggregate recent comparison omits these arms.

## Where the fixed comparison moved a hit

Of 42 historical difficult repositories, one improves and five decline. Exact two-sided p = 0.07031 by report and 0.1875 when flipping the net change of each repository together. The latter assumes independent, sign-symmetric project differences. No multiplicity adjustment was made.

| Historical hard issue | Direct ID(s) inside Top-10 on the successful side | Best distant → protect 5 | Separate |
|---|---|---:|---|
| ZEPPELIN-2515 | 1673 | 15 → 6 | Yes |
| CONTINUUM-1105 | 617 | 10 → 15 | Yes |
| FALCON-829 | 725 | 10 → 888 | Yes |
| ROL-2075 | 2688 | 7 → 411 | Yes |
| DRILL-3245 | 3966, 3970 | 7 → 5,584 | No |
| DRILL-405 | 5181 | 6 → 1,172 | No |
| DRILL-4964 | 1232 | 6 → 7,629 | No |
| PIG-315 | 1716 | 8 → 16 | No |

The winning edit has a positive data depth. None of the edited methods in those seven losses does. A protected prefix preserves hits at 1–5 but still allows a large connected set to displace positions 6–10. On recent difficult cases, SENTRY-169 changes from 1 to 14 without protection and stays at 1 when five are protected. The shifted control also preserves that hit.

Comparing directly to common, appending path promotion after five protected ranks adds ZEPPELIN-2515 and loses nine historical hard hits, including QPID-8344 (7→117) and SUREFIRE-1869 (10→36). The other seven losses are those above. That is 48→40 over 145, with report p = 0.02148 and repository p = 0.0625. The common-only order was motivated by the old observations. Its four gains over distant have no prospective interpretation here.

## Why the pooled recent result is misleading for the difficult subset

| Recent slice | Reports | Distant → protect 5 | Registered → protect 5 |
|---|---:|---:|---:|
| All | 217 | 67 → 79 (+15 −3) | 81 → 95 (+17 −3) |
| Maven-prefixed | 82 | 36 → 45 (+11 −2) | 37 → 49 (+13 −1) |
| Separate | 86 | 18 → 20 (+2 −0) | 26 → 27 (+2 −1) |
| Other related | 49 | 13 → 14 (+2 −1) | 18 → 19 (+2 −1) |

On the entire recent set, protecting five places before data promotion gives the same 79 distant hits as unprotected promotion, with fewer gains and losses (15/3 vs 21/9). The shifted control has 63. The two separate gains are GUACAMOLE-67 (1,955→10) and NPANDAY-409 (1,142→7). The three losses are HTTPASYNC-79 (9→55), MBUILDCACHE-67 (6→84) and MPLUGIN-272 (8→16). The far-data variant reaches 85 from distant and 99 from registered, with no additional difficult hit. Counting related Maven repositories as separate units understates possible family dependence. Historical full-set distant moves in the opposite direction, 58→53 (+3 −8) on 228 reports. None of these retrospective comparisons changes a frozen rule.

[Incident IDs and ranks](results/prefix56/changes.csv) · [Per-repository counts](results/prefix56/projects.csv) · [Paired checks](results/prefix56/paired.csv)

## Reproduction

From research/graph-atlas run [the original commands](../prefix56.md) including both passes for each wave and summary. LAB is the full historical archive root used by STATE40. Only waves 9–16 require its streams. The two recent panels use their public complete orders. For the independent serialization check run

```sh
export PYTHONPATH="$PWD:$PWD/whole"
for wave in ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth twentieth twentyfirst summary
do
    ATLAS_INTAKE="$wave" python3 -Bm whole.byte_prefix56 "$wave" "$LAB"
done
python3 -Bm whole.audit_prefix56
```

[The verifier](byte_prefix56.py) writes fresh bytes to temporary files before comparison, checking the order proofs before loading direct IDs within a wave. [The audit](audit_prefix56.py) verifies the best ranks against all 1,687 direct edits on 445 reports and checks that protected edits retain their ranks. The three unit tests, original verification and byte checks passed. The original implementation required no changes.
