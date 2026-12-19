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
