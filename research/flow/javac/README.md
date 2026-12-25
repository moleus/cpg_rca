# The graph checked against the compiler

Until now the calls of the graph were checked only against the calls that happened in a failing test. `javac` knows the target of every call and field
access of a project, also of those that never ran. `Dump.java` writes them out (Compiler Tree API), `check.py` compares them with the graph.

## Rules, written before the first result (2026-12-25)

Bugs. The 34 bugs of the comparison with Joern: two per Defects4J project, chosen by a hash of the name (`joern/compare.py`, `chosen(store, 2)`).
The graph is built as in `bench.opened()` from the packed sources. The compiler reads the same files of a fresh `defects4j checkout`, the classpath is
`cp.compile` and `cp.test`. Production and test files are both counted, and reported apart. Files with compiler errors are reported.

Counted calls: method calls, `new`, `this(...)`, `super(...)`, method references written in the text. An implicit `super()` is counted apart.
A compiler call is paired with a call of the graph by caller, line and name, in the order of evaluation.

Expected targets of a call with compiler target M: M itself when the call is not virtual; for a virtual call every body that a concrete project class
below the static type of the receiver runs for M (class hierarchy analysis). For a constructor that nobody wrote, the nearest written constructor above it.
Graph targets: the targets of the call and the groups of the library (`graph.lib`, `graph.enters`).

a. Lost: an expected body is not among the graph targets. Apart: the declared method itself is lost; only some overrides are lost.
b. Impossible: a target of the call (groups not counted) that is not M and does not override M, for a call whose M is a project method.
   Apart: overrides M, but not below the static type of the receiver (only precision).
c. Fields: for every read and write of a field declared in the project, the graph has a field or a place with this name in the same caller, and its
   owner is the class of the compiler.
d. Library taken as project: M is not in the project, and a target of the call does not override M.

Not counted: calls that the language adds by itself (iterator, toString, close), annotations, initializers that are literals. Lambdas are listed but
have no target to compare. Calls of a logger are not calls of the graph on purpose and are counted apart.
The graph is not changed here; a difference is judged by hand as a defect of the graph, of the comparison, or a choice of the graph.
