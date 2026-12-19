# From an observed catch clause to explicit throws

A logger can sit in a handler while the failing operation runs in a different method. The base visitor records the operand of an explicit throw and its control dependencies. It has no transfer from that throw to the catch clause. This experiment adds a separate search and leaves the base digests intact. It follows the [118-report audit](project-stages.md). All three cohorts have already been studied. No result here can certify an independent improvement.

## Protocol

[Java observer](whole/Handler.java) · [Cloud replay and controls](atlas/handler.py)

1. Use every observed logger method under the all-input view. Associate recognized log calls with their lexically enclosing catch clauses. Bind source call sites to actual declared symbols. Stop at class, method and lambda boundaries. A log in a deferred lambda is insufficient evidence of an immediate transfer.
2. Start with explicit throw expressions with a declared type. For each type, scan handlers of enclosing try blocks and resource initializers from inner to outer in source order. The first compatible clause takes precedence. If the handler contains an observed log, record a transfer. If no clause handles that type, allow propagation through resolved source calls. This is equivalent to walking from protected call sites to their callees while excluding paths intercepted by another matching handler. Visit each reachable method at minimum call depth. Count an intramethod transfer as one step and each source call as one more.
3. Compare a lexical control using the same throw sites but ignoring handler type and interception. Check that every typed result occurs in this control at equal or shorter distance. In each mode score throw methods alone, then also include upstream values, guards and receiver evidence. Use the existing reverse data edges, excluding the two disabled receiver controls. Keep the minimum sum of transfer and data distances. No file or traversal depth cap applies.
4. Among unambiguous production methods outside observed roles, take up to two with shortest distance and then highest initialized score. Abstain on a tie crossing the second position. Put those selected ahead of the others and keep initialized order within each tier. Keep all methods and all reports. Count worst-tie positions. The main diagnostic is typed flow against initialized and lexical flow. Record changes in paths, selections, hits and losses separately.

The compiler's declared expression type can be broader than a runtime subtype. An unresolved earlier catch blocks a typed inference. Implicit exceptions, asynchronous task boundaries, external callees, dynamic dispatch, finally overrides and feasibility of a given control path remain uncertain. A logger method can have several unrelated log sites. The procedure establishes possible routes under this model. It cannot certify which exception occurred.

## Cloud replay

Use the same JDK and caches as [the test-call run](project-witness.md). The temporary observer contributes no nodes or edges to the baseline graph. Require matching graph digest, inventory, label count, pool, initialized and distance ranks for each full project. Before scoring, the harness checks eleven fixtures including multi-catch, shadowing, incompatible types, a recursive call, a delayed lambda and a log-free handler. The fixture and project sources are parsed with annotation processing disabled. No project code runs.

```sh
for wave in ninth tenth eleventh
do
  ATLAS_INTAKE="$wave" python3 -Bm atlas.handler "$W" || exit 1
done
```

Retain handler-controls.csv, handler.csv and handler-links.csv in the corresponding whole/results directory after verification. The link ledger includes the selected method positions and reachable labels, with their original receiver distance. Compare the controls across all three runs. This protocol records no measured gains.
