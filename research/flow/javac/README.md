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

## Result (run 51837073191, commit b34e58f, 2026-12-25)

All 34 bugs, no file with a compiler error in the runs that were kept. The programs are old Java: no lambda and no method reference occurs, these are not tested.

| | production code | test code |
|---|---|---|
| calls | 305,290 (paired 304,028) | 606,112 (605,675) |
| a. calls with a lost body, of calls with project text | 412 of 213,015 (0.19 %) | 1,241 of 379,229 (0.33 %) |
| b. calls with an impossible target | 1,007 | 3,057 |
| d. library calls taken as project calls, of library calls | 1,798 of 100,153 (1.8 %) | 2,771 of 238,143 |
| field reads / with a wrong or no owner | 161,578 / 9,066 | 110,857 / 2,782 |
| field writes / wrong | 40,735 / 0 | 10,219 / 0 |

Implicit `super()`: 528 checked, none lost.

Defects of the graph, one minimal program each in `defects/` (`python check.py defects OUT`). Counts are production + test, sorted into causes by a rule of thumb on the text.

| program | defect | seen |
|---|---|---|
| static_import_field | `place()` does not look at static imports: the field has no owner | 1,130 + 2,609 reads |
| jdk_hierarchy | the JDK table of supertypes is incomplete, an override of a library method is not found | 257 + 799 lost calls |
| library_field, (result of a library method) | the receiver type is unknown, no implementation is taken | 90 + 192 lost calls |
| short_constant | `Calendar.MAY`, `Boolean.TYPE`: a short constant is read as a type, the method is rejected | 11 + 119 lost |
| two_dimensional_array | `new double[][]` is typed `double[]` | 45 lost, test |
| type_variable_bound | a type variable with a bound: wrong overload | part of 24 + 26 lost "generics" |
| chained_generic_result | call on the result of a generic call: implementations lost | part of the same |
| generic_override | `add(T)` is taken to be overridden by every `add(X)` | part of 259 + 262 impossible |
| dollar_name_import | a name with `$` is lost in imports | 20 + 4 lost |
| list_remove_type | `List.remove(int)` is typed `boolean` | 3 + 11 lost |
| array_of_a_call_assigned | `a()[0] = x`: the call of `a` is not in the graph at all | 5, test |
| private_virtual, private_of_parent | a private method is overridden or inherited | 55 impossible |
| caps_class_name | a class named in capitals is read as a constant | 2 impossible |
| super_with_interface | without `extends`, `super.x()` goes to the first interface | not counted apart |
| guessed_jdk_type | `guess_supertypes` makes project classes subtypes of JDK classes (`RandomAccessFile`) | 1,245 + 1,778 library calls |

Not reproduced by a small program: a local class in an anonymous class that extends a member class of the outer type (4 lost calls, Math).

Choices of the graph, not defects: fields in `case` labels are not read (7,698 + 141), nor the monitor of `synchronized` (111) and the logger of a log
statement (87); all overloads are kept when an argument type is unknown (the right one is among them in 614 of 624 production calls with an extra overload).
Effects of the comparison: an annotated enum constant has another line in `javac` (24 unpaired calls); enum constants without arguments have no call in the
graph and no text to reach.

The table for every bug is in `RESULT.txt`.

## After the corrections (run 51863276240, commit 33d7729, 2026-12-26)

Same 34 bugs and rules. Both columns are production + test. "Start" is the constructs branch before the corrections (075fb13), "now" is the merged graph.

| | start | now |
|---|---|---|
| calls with a lost body | 1,677 | 174 |
| lost bodies | 14,620 | 331 |
| calls with an impossible target | 4,067 | 1,157 |
| library calls taken as project calls | 4,568 | 2,254 |
| field writes with a wrong owner | 0 | 0 |

Lost calls that remain (174): 104 need a supertype that is only in a library jar (`JsonMappingException`, `ArgumentsAreDifferent`, `TreeTraversingParser`),
58 are overloads that need the inference of generic methods (`Validate.notEmpty`, `TypeUtils.isAssignable`, matcher arguments), 12 are single cases
(a member class inherited through an anonymous class in Math, `Format.format` with an unknown receiver, a comparator of an anonymous class, `toString` of an `Object`).

Kafka 3.9.0 clients and streams (run 51863276244, 100 files with compiler errors): lost bodies in 57 of 43,368 calls with project text (start: 821),
in lambdas 11 of 4,500 (start: 200), method references 2 of 775 (start: 11).
