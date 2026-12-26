# Data dependences of real runs against the graph

The calls of the graph are already compared with real calls. This directory compares the data: who wrote what was read, and which method can change the result of a test.

## Rules, written before the first result (2026-12-25, 21:57 MSK)

Program. The fixed version (`Nf`) of a Defects4J bug and its first triggering test, the test passes there. The run is one JVM with one test method. Classes of the project and of its tests are
instrumented on disk, before the run (ASM of the JDK), libraries are not. A bug is left out, and counted, when the test does not pass without the instrumentation or with it.

Choice of bugs. First Csv, every bug, to correct the check itself. Then 17 projects, 12 bugs of each, evenly spread over the list of the bugs of `D4J.json` (all when a project has fewer).
Neighbouring bugs of a project have nearly the same code, so a table gives distinct pairs (by file, method, field), not only the sum over bugs.

From bytecode to source. A place is a method and a line. A method of the bytecode is the method of the source with this name in this class that has the line; the body of a lambda belongs to the
method around it; code of `<init>` and `<clinit>` belongs to the constructor, field initializer or initializer block that has the line. Methods without source (default constructors, bridges,
accessors of nested classes) are looked through. What cannot be placed is counted as "not placed" and is not judged.

### Part 1. Pairs "writer, reader"

| Kind | Writer | Reader | Judged by |
|---|---|---|---|
| field | method that wrote the last value of this field of this object | method that reads it | the reader has an atom whose `place` is this field of the class that declares it; the writer is in `writers` of the field |
| static | the same for a static field | the same | the same |
| captured | - | method of an inner class that reads a local variable of the method around it | `place` of the name is a local variable of the enclosing method |
| array | method that wrote this element of this array | method that reads this element | walk |
| collection | method that put this object into this library collection | method that got it out | walk |
| text | method that appended to this `StringBuilder` | method that calls `toString` on it | walk |

The walk starts at the line that reads and follows only data (no conditions, no reasons why a method runs, no exceptions), only executed methods and only calls that happened. The pair is found
when the walk reaches the writer. For the strength of this check the report gives the share of the executed methods that such a walk reaches.

Not judged, but counted: fields that nobody wrote (default value, or written by reflection); an object that two methods put into the same collection; elements that a library put there;
fields with no text in the source (`this$0`, `$assertionsDisabled`, `$VALUES`). Constants of the compiler (`static final int X = 1`) are not read at run time and give no pair.
A field initializer with a bare literal (`int x = 5;`) and an enum constant without arguments have no node in the graph by design; such writers are counted apart.
A logger that a log call uses is not an atom by design (it does not change the text); such readers are counted apart.
Pairs inside one method are reported apart: the main figure is about pairs of two different methods.

A lost pair gets one of: reader lost, writer lost, both lost, wrong class (the name was found, but as a field of another class).

### Part 2. Mutants

Major (the version that Defects4J installs) changes all classes that the test executed. For every executed method with covered mutants, in the order of a hash of its name, mutants are tried in
the order of a hash of their number until three make the test fail; at most 8 per method; one fixed time limit per bug. A mutant that makes the test fail proves that its method influences the result.

Judged by the strict walk of `bench.study` (`track`): it starts from the stack trace of the failure of this mutant (cause first, known callers from the stack; without a frame of the project:
from the whole test method), stays inside methods that ran and follows only calls that happened. "Ran" and "happened" are the union of the run without a mutant and the run with it, because the
difference of two runs can come from code that only one of them executed. Calls from and to the code of the tests are recorded too, so nothing is excused.
The mutant is found when the walk touches the method that holds the changed line.

The walk reaches most of the executed methods, so this check is weak: a method can be reached for another reason than the changed code. Second, stricter check (added at 22:20 MSK, after the first three
records and before any count of it): the walk must use the changed statement. Its elements are the definitions, writes, returns, throws, calls and conditions on the lines of the smallest statement
that holds the changed line; at least one of them must be used by the walk (the variable, field, result, exception, condition or call is visited, or the call is the way by which a method was entered).
Strength of this check: the share of the statements with tried mutants of the same bug that the same walk uses.

The main figure: methods that are not in the stack trace itself ("hard"). Reported apart: methods in the stack trace (found by definition); tests that did not end, ran out of memory or stack
(started from the stack at that moment). For the strength of the check: the share of executed methods that the walk reaches, and the same share for methods all of whose tried mutants changed nothing.

### Losses

Every lost pair and every lost mutant is put into a group by its cause: an error B1-B29 of `CONSTRUCTS.md`, a new error, a limit named in `README.md` of the graph, or an error of this check.
A new error needs a minimal program that is proven by execution. An error of the check is corrected and everything is counted again; such corrections are listed below.

## Corrections of the check

1. Recorder: code was put between a label and its frame, so constructors and static blocks with loops did not load; the same for objects under construction. The bugs with it did not pass and were recorded again.
2. Recorder: the class path of Mockito lacks its tests, the one of JxPath hides the parser of the JDK, the language of Major has no names like `$Gson$Types`. These bugs were recorded again.
3. Check: whether a method raises an exception or fills a parameter is remembered by the graph; it was computed inside a walk that is limited to some calls. Now it does not depend on the walk.
4. Check: a store into an element of an array (`values[i] = x`) had no element, so its statement was reported as not used.
5. Check: the content of an object that a constructor keeps is asked for without a node of the walk, so a statement like `out.write(x)` was reported as not used.
6. Check: the condition of a loop was looked for by equal atoms, but the graph adds the conditions of `break` to it; now every condition of the method that has all atoms of the statement is taken.
7. Check: mutants that keep the class of the test from loading are not judged, JUnit does not say where that failed.
8. Check: the result was lost when a process pool of Python hung; every bug is a process of its own now.
9. Check: `super.put(x)` and a condition on a line of its own had no element.
10. Check: a class of the tests of Closure is loaded from another place and is not recorded; when such a method is in the stack trace, its calls count as possible.

## Causes

`causes.py RESULT.json ...` groups every lost pair and mutant by cause. Its rules were written by hand after the results, so they hold for these results only.
`programs/D01` to `D16` are minimal programs, one for each cause that a program can show; `programs/check.sh PYTHON [FLOW_DIR]` proves their marks by execution and then asks the graph.
A probe that corrects the cause in a copy of the graph confirmed D01 (Jsoup-8, 16, 33), D13 (Compress-1), D14 (JxPath-12) and D15 (Jsoup-8) on the real mutants. The first reading of Jsoup-8 was wrong: it has D01 and D15 one after the other. Causes without a probe are read from the code.
