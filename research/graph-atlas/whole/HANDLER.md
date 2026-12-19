# From an observed catch to the method that throws

[Frozen diagnostic](../project-handler.md) · [Graph and compiler controls](../atlas/handler.py) · [Type and propagation rules](Handler.java)

This is a retrospective check of a missing transfer in the graph. The original ranks are fixed. The lexical control allows propagation from protected calls while ignoring catch type and interception. The typed variant matches the declared type, respecting inner handlers and earlier clauses. Each has a direct throw mode and a mode following upstream data, guards and receiver evidence. Positive depth to a changed declaration establishes possible reachability, without proving that the exception occurred. Promotions are limited to two, with abstention on a boundary tie. A hit is an edited declaration at worst tied rank at most ten.

The controls cover direct and two-call propagation, multi-catch, the wrong type, two kinds of shadowing, a sibling, delayed execution, a call after the protected region, a cycle and a handler without an observed log. Both searches find the four intended positive controls. Only the lexical approach accepts the incompatible and two intercepted cases. Both reject the other four. The reported upstream distances are seven for a direct call and eight for two calls or the recursive fixture. None of the project sources or tests is executed.

### Ninth

[Controls](results/ninth/handler-controls.csv) · [Reports](results/ninth/handler.csv) · [Selected and reached methods](results/ninth/handler-links.csv)

There are 78 observed catch clauses across 23 of 32 reports. The compiler identifies 23,829 explicit throws with declared types and leaves 3,189 unresolved. Type checks reduce linked throws from 199 to 120. Direct throws reach no eligible edits in either mode. Following upstream edges reaches 40 edits across nine reports in both modes. One report is new relative to the 24-edge receiver search, none relative to unlimited receiver reachability.

Typed flow selects 32 methods across 17 reports with no edited selection. It preserves 11/32 hits, including 9/26 outside the broader frame files. The lexical flow variant loses ZEPPELIN-2988 from ninth to eleventh, leaving 10/32 and 8/26 respectively. Typed flow avoids that loss. Neither approach gains a hit. The same hit counts hold for the two direct variants.

### Tenth

[Controls](results/tenth/handler-controls.csv) · [Reports](results/tenth/handler.csv) · [Selected and reached methods](results/tenth/handler-links.csv)

The 11 control rows match the ninth run byte for byte. Of 41 reports, 20 contain at least one of the 57 observed clauses. We counted 41,004 typed throw occurrences and 5,390 with unresolved type. Checking the handler type and interception reduces links from 150 to 81. Direct throw methods contain no eligible edit in either mode. Upstream lexical flow reaches nine edited declarations across five reports. Typed flow retains five across four reports. One of these four lacks an ordinary bounded receiver route. All four have an unlimited receiver route.

None of 16 typed flow selections across nine reports is edited. All four variants preserve the 12/41 initial hits without gains or losses, including 11/37 outside broader frames. All six ranks per report were checked against the public method tables and the sparse selection ledger.

### Eleventh

[Controls](results/eleventh/handler-controls.csv) · [Reports](results/eleventh/handler.csv) · [Selected and reached methods](results/eleventh/handler-links.csv)

We identified 111 observed catch clauses across 26 of 45 reports. There are 72,610 explicit throws with declared types and 14,485 unresolved. Checking types reduces the number of linked throws from 301 to 216 and upstream edited declarations from 31 to eight. Typed flow reaches edits in six reports, including two without a 24-edge receiver route. Lexical flow reaches nine. Of the 24 typed flow selections across 13 reports, none is an edit. All four variants retain the same 11/45 hits, including 8/37 outside broader frames, 10/43 without repeats and 3/22 outside Qpid. There are no gains or losses in any of these comparisons.

### Cross-check across all three waves

Every control table has SHA-256 `ac91f689bd4574caa32111d61b9801ca6c3fa4b2e3dc983ef77f0dd9e2d4dbed`. The experiment checks the graph digest, inventory, reference ranks and that each typed route occurs at equal or shorter distance without type checks. A second numerical pass over the public per-method projections and link ledgers checked every selected method, the reachable edits, their baseline receiver distances and all 708 ranks, including the two baseline rankings for each report.

| Mode | Reports reaching an edit / 118 | Reached edits | Selected methods | Selected edits | Hits | Gains | Losses |
|---|---:|---:|---:|---:|---:|---:|---:|
| Initialized | | | | | 34 | 0 | 0 |
| Lexical throws | 1 | 1 | 71 | 1 | 33 | 0 | 1 |
| Typed throws | 0 | 0 | 63 | 0 | 34 | 0 | 0 |
| Lexical upstream | 23 | 80 | 81 | 1 | 33 | 0 | 1 |
| Typed upstream | 19 | 53 | 72 | 0 | 34 | 0 | 0 |

Only 69 reports contain an observed handler. The lexical search links 650 explicit throws in 48 reports. Checking types retains 417 in 41 reports. Typed upstream flow reaches 26 edited declarations missed by the bounded receiver search, but only four reports without any such route. Just one report, QPID-2349, lacks a route even at unlimited receiver depth. Three edits are newly reachable there. The initialized rank was already first and the typed bonus demotes it to third. QPID-300, the sole edited selection for the lexical control, was also first already. Type filtering removes that selection.

The type check avoids one lost hit against the lexical control. It does not improve the initialized hit count. Missing external symbols, implicit exceptions, actual runtime subtypes, dynamic dispatch, deferred execution and path feasibility remain unresolved. Repeated paths in related revisions are not independent observations. This audit cannot justify excluding candidates outside a typed path.
