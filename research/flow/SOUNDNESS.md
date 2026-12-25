# What is proven about the graph, and what is not

Two claims are examined: a method that can change a log line is reached by the walk back from that line, and pruning does not remove a method that ran. Neither claim holds for all of Java. The first is proven for a part of the language that section 3.2 describes, the second under the four conditions P1 to P4. Every hole of section 5 has a program that shows it by execution.

Code: commit `43e5f87`. `file.function NNN` means the line of the function in that commit. JLS and JVMS are the Java 21 editions. Programs are in `cases/`, their marks are proven by `cases/run_cases.py`.

| Check | What it does | Result |
|---|---|---|
| `cases/run_cases.py` | compiles and runs every program and its changed copies | 369 of 369 programs prove their marks |
| `check_cases.py` | claim 1 on every program | 96 of 424 causes are lost: 88 in the programs 300 to 411 written against the graph, 8 in the others (59, 73, 212, 227, 228, 229, 239, 240) |
| `check_prune.py` | claim 2: records every executed line and calls every other method absent | 49 of 1963 executed methods are removed, in 44 programs |
| `check_core.py` | claim 1 on random programs of the core language | 1600 programs, 26346 changes of a log line, 0 missed; a slice has 17 % of the methods |
| `check_core_power.py` | breaks the graph in eight places to see whether `check_core.py` notices | 6 of 8 noticed |
| `check_settings.py` | limits that do not depend on one program text | five, all shown |
| `check_library_rules.py` | what a library whose source the graph does not see can call | section 4.1 |

## 1. The claims

**Words.** P is a set of Java sources, x its input (arguments, files, environment, clock). L is a log statement, Obs(P, x) the list of texts printed at L; an empty list means that L did not run. P' is P with another body of the method m, same header. G(P) is the graph, S(P) the set of methods that `slice` returns for L without a stack (`known`), without `barred`, `only`, `real`, and without the limits on cost and steps.

### Claim 1 as it was asked, and why it is false

"If for some input another body of m changes what is printed at L, or whether L runs, then m is in S(P)." Four corrections are needed.

1. *The new body can do what the old one does not.* It can write a field that the old body never touched. No graph of P has that write. `check_settings.py`, part `body`: the output changes from `a` to `b`, the method is not in the graph of P and is in the graph of P'. So the claim must speak of both graphs. (Programs 59 and 73, "an update that nobody wrote", are the same thing; `silent()` guesses it.)
2. *Termination.* A body that never returns, or that ends the machine (`System.exit`, stack or memory overflow), keeps L from running although no value flows from m to L. Both runs must finish. An exception is not excluded: it is ordinary control flow and must be in the graph.
3. *Threads, time, memory.* A slower body can change the order of threads. The claim is about programs whose Obs is a function of the input. Clock, random numbers, identity hash codes and stack traces belong to the input.
4. *Library state.* A library is taken as a function of the receiver, the arguments, the objects it was given and what these objects do when it calls them.

> **Claim 1.** Let P and P' finish on x, let Obs be a function of x, let the assumptions of section 2 hold. If Obs(P, x) differs from Obs(P', x), then m is in S(P) or in S(P').
>
> **Corollary.** If the new body only changes values (it writes, calls, throws and tests in the same places), then the graphs are equal and m is in S(P). All `CAUSE` marks are changes of this kind.

### Claim 2

"`prune.possible` does not remove a method that ran if the log is complete and the call graph has every call that happened." This is not enough either: the third proof ("nobody created an object of the class") needs more than calls. Programs 377, 378, 380: the graph has the call, the method ran and is removed.

> **Claim 2.** Let R be the methods that ran since the machine started. Suppose: (P1) no method of `absent` is in R; (P2) `roots` and `seen` contain every method that ran without a caller in R; (P3) for every m in R, `callees(m)`, the initializers of the classes that m loads, and `entries` of the classes that m creates contain every method entered from m, also through a library; (P4) every object whose method ran was created by a method of R that has the class in `made_in`, or by a library as `reflected_in`, `serial` and `revives` say. Then R is a subset of `possible(...)`.

## 2. Assumptions

The last column says how to see that a project breaks the assumption. `SRC` is the source folder.

| | Assumption | Where the code uses it | What breaks | How to see it in a project |
|---|---|---|---|---|
| A1 | All sources are present, also generated code and other modules | `snapshot.production`; `flowgraph.entries` 1058, `flowgraph.foreign` 635 treat the rest as a library | calls from and through the missing code; a class of another module in the same package can call a package-private method directly (`check_library_rules.py`, last test of (b)) | `find SRC -path '*generated*' -name '*.java'`; annotation processors in the build file; a frame of the stack trace whose class has no source: `find_frame` gives -1 |
| A2 | A full class name is unique | `Snapshot.type_id` keeps the first file | the second class is not seen | the same `package` and file name twice: `find SRC -name '*.java' \| sed 's/.*src.main.java.//' \| sort \| uniq -d` |
| A3 | A file can be parsed | `flowfacts.safe` gives empty facts for the whole file; tree-sitter skips an `ERROR` node (B20, program 212) | every method of the file is silent | count the files with empty facts and the trees with `has_error`; today nothing reports them |
| A4 | A method called by reflection is public in a class named by a literal, or its name is a string of the project and some file looks methods up; and the project itself calls `invoke` | `flowfacts.members`, `invocable` in `flowgraph.__init__` 115 | 381 (found by annotation), 411 (invoked inside the library), 376 (field written by name), annotation values (B28), a name put together from parts | `grep -rnE 'getDeclaredMethods\|getMethods\|getDeclaredFields\|FieldUpdater\|VarHandle\|isAnnotationPresent\|EventHandler' SRC` |
| A5 | No library calls a private method without an annotation by a name from the project or from data, except `set[A-Z]…` with one parameter | `flowgraph.can_override` 1072 | the method has no caller and is pruned. Jackson calls also `setname` and private constructors (`check_library_rules.py`) | dependencies that do it: `spring-test` (ReflectionTestUtils), PowerMock, commons-lang3 MethodUtils, JAXB (`beforeUnmarshal`, `afterUnmarshal`), Hibernate property access, JavaFX FXML; and compare the names of private methods with the strings: `grep -rhoE '\"[a-z]\w*\"' SRC` |
| A6 | A library that gets a class literal or a class name creates the object without running a constructor or initializer that matters; it creates no other project objects | `reflected_in`, `revives`, `serial` in `prune.possible` 51 | constructors and setters of data classes are pruned (409, Jackson); methods of an object made by the type of a field (380) | dependency injection or object mapping in the dependency list (Spring, Guice, CDI, Jackson, Gson, JPA); `META-INF/services`; class names in configuration: `grep -rnE '([a-z]\w*\.){2,}[A-Z]\w+' src/main/resources` |
| A7 | A library outside the JDK that reads objects says so in a name (\"serializ\"), or the project calls the stream itself; one that writes gets the serializable object directly, as an argument of a call on a receiver of known type | `flowgraph.serializes` 930, `flowgraph.may_write` 914, `flowgraph.writable` 921 | the hooks have no caller; classes that exist only as read objects are pruned. Shown for writing: the receiver is the result of a library call, the object is in a list, the object was put into a field of the library object | dependencies that copy objects between machines or to disk: RMI, HTTP session replication, Ehcache, Hazelcast, Infinispan, JMS `ObjectMessage`, Spark, Flink, Akka; and `grep -rnE 'void (readObject\|writeObject)\|readResolve\|writeReplace\|readExternal' SRC`: without a hit only the classes created by reading are at risk |
| A8 | An unresolved superclass written without an import and named like a class of `java.lang` (or, with `import java.x.*`, like one of the table `JDK`) is that class | `JAVA_LANG`, `flowgraph.standard` 1096 | a library class `Record` in the package of the project class: its package-private method is overridden, the graph has no caller | `jar tf X.jar` of the dependencies has a package of the project, and in it a class named like one of `java.lang` |
| A9 | Libraries keep no state that the project reaches without an object | no place exists for it | 321 (`System.setProperty`), thread names, default locale, MDC, files, databases | `grep -rnE 'setProperty\|setDefault\|MDC\.\|Files\.write\|ThreadLocal' SRC` |
| A10 | `System.exit`, `halt` and endless waiting are not on the way | nothing marks such a call as a jump | `check_settings.py`, part `exit` | `grep -rnE 'System\.exit\|\.halt\(' SRC` |
| A11 | No native code, agents, hidden classes, `Unsafe` | no rule | JNI ignores `private` and calls any method; an agent changes bodies; `Unsafe.allocateInstance` makes objects without a constructor. Not tested here | `grep -rnE '\bnative\b\|sun\.misc\.Unsafe\|defineHiddenClass\|defineAnonymousClass' SRC`; `-javaagent` in the start script; Mockito, Byte Buddy, AspectJ among the dependencies |
| A12 | The logger is a library | `javafacts.walk`: a call of a level name on something named `log…` is no call | 350 (`login.audit()`), 388 (the project's own logger) | the project has a class with a method `info` or `log`: `grep -rnE 'void (info\|warn\|error\|debug\|log)\(' SRC`; a field whose name starts with `log` and is not a logger |
| A13 | The entry points are all that ran, since the start of the machine | `roots` of `prune.possible` 51 | `check_settings.py`, part `roots`: an object made before the request has no creator, its method is removed although it ran | roots must include `main`, static blocks, start-up code, timers and other threads, not only the handler of the request. `bench.entered` leaves out the other tests of the class of the failing test: right only when the run executed this one test |
| A14 | The log is complete, and a method in `absent` writes its line on every run | `dead` in `prune.possible` 51 | everything below that method is removed | lower log level, sampling, rate limits, asynchronous appenders that drop lines, rotated files; a `return` or a call that can throw before the log statement |
| A15 | The stack trace belongs to the run that made the value | `known` in `flowgraph.find_sites` 1916 | `check_settings.py`, part `stack`: an earlier run of the same method from another caller wrote the field, that caller is not followed | a method of the stack has more than one caller in the graph and writes a field |
| A16 | The limits were not reached | `limit=40`, `budget=400000` of `flowgraph.slice` 1575 | 389: the 45th method of a chain is lost | `graph.exhausted` shows only the budget; the cost limit is reached silently |

JNI, agents, RMI, session replication and the frameworks named in A5 to A7 were not run, except Jackson 2.17.2. What is said about the others is from their documentation as I know it.

## 3. Proof of claim 1

### 3.1 From the claim to twelve closure rules

A *step* is one evaluation in a run: a value is computed, a condition decided, a method entered, an exception thrown. Step a *directly depends* on step b if a uses the value of b, or if b decided that a happens.

**Closure.** The walk is closed under a kind of dependence if, whenever it visits the node of a, it also visits the node of b.

**Lemma 0.** If the walk is closed under every kind of direct dependence, in P and in P', claim 1 holds.

*Proof.* Let m be in neither S(P) nor S(P'). The programs differ only in the body of m, and the facts of a method come from its own text. (Seven tables are built from all bodies at once: `asked`, `like`, `library_methods`, `reflected`, `looked_up`, `held_by`, `invocations`. If the new body changes one of them, other methods can get other edges; the lemma needs them equal, or the union of both graphs.) So the walks from L visit the same nodes in both programs; call the set N. Number the steps of N in the order of each run. Induction on this number: let the first n steps of N be equal in both runs, and let a be step n+1 of the run of P. All steps on which a directly depends are in N by closure, they are earlier, so they are among the first n and have equal results in P'. A step is determined by its operands and by the decisions that lead to it, so a happens in P' too and has the same value; nothing of N comes before it, by the same argument with the programs exchanged. Both runs finish, so the lists of steps of N are equal. Printing at L is a step of N. Hence Obs is equal. ∎

This is the theorem of Podgurski and Clarke (1990) and of Reps and Yang (1988) in the terms of this graph. Everything else is the question whether the twelve kinds of dependence are closed.

### 3.2 The core language

Explicit types; primitive values, strings and project objects; fields; local variables; assignment, `++`, `op=` on primitives; `if`, loops, `switch`, labels, `break`, `continue`, `return`, `&&`, `||`, `?:`; constructors, field initializers, calls that have one possible target; a different simple name for every class; no private member that hides another one. Not in the core: exceptions, overridden methods, library objects that change, arrays shared by two names, lambdas, variable arity, static initializers with side effects, implicit `toString`.

**Theorem.** For programs of the core, claim 1 holds without assumptions A4 to A12.

The rules C1 to C6 below are the proof. The theorem was also tested: `check_core.py` makes random programs with `int` values and objects, in which every constant is a method of its own, called at one place, so every operand of every expression, condition and argument is a separate test. In 1600 programs a new constant or a new body changed a log line 26346 times; the method was in the slice every time. The test itself was tested: `check_core_power.py` breaks eight rules of the graph one by one, six are noticed. The two that are not noticed (a jump out of a loop controls the loop body; the first operand of `&&` and `?:` controls the others) rest on the proof and on the programs 144 and 202 to 204.

**C1. A local variable is read.** JLS 6.3: the scope of a local variable is the rest of its block; two variables with one name cannot be visible at once in one method. `scope` maps a name to the innermost declaration and is restored at the end of every block, loop, catch clause and lambda (`flowfacts.visit` 430, `flowfacts.loop` 614, `flowfacts.attempt` 669), so a name means the variable that Java means. Every assignment, `op=`, `++` and initializer adds a `Def` with the atoms of the right side (`flowfacts.assign` 405), and `flowgraph.go_L` 1814 follows all definitions of the variable, in any order. The run read one of them. ∎

*The exception is `flowfacts.renewed` 397, which forgets old values.* It gives the variable a new name when the assignment is a statement that stands directly in the block B of the declaration. Let r be a later read of the name in the text, inside the scope. r is in B or deeper. Statements of B run in order (JLS 14.2), and r is reached in this run of B only after the assignment has completed normally: a jump backward inside B exists only in a loop, a loop is a statement of B, so its body is deeper than B and the assignment is not in it; a new run of B declares the variable again (JLS 14.4). An assignment that throws leaves B, and no `catch` that sees the variable exists, because its scope ends with B. A group of a `switch` can be entered without the groups above it; an assignment there is in another block than the declaration and is not renewed. Lambdas and inner classes read only variables that are assigned once (JLS 4.12.4), and inside lambdas nothing is renewed. So r never reads the old value. ∎

**C2. A parameter is read.** The value is the argument of the call that entered the method (JLS 15.12.4.2). With `up`, `flowgraph.go_L` 1814 takes the argument with the same number at every call site, `flowgraph.given` 1834. Without `up` the method was entered through its result, an exception or a filled argument; then the node that pushed it has pushed the atoms of all arguments of that same call: `flowgraph.go_C` 1749, `flowgraph.go_Y` 1695, `flowgraph.changes` 1853. So `up = False` loses no argument. ∎ For fixed arity. Variable arity: refuted (S23).

**C3. The result of a call is used.** `flowgraph.go_C` 1749 pushes `R` of every target and `flowgraph.go_R` 1790 takes every `return` with its conditions. The one that ran is among them, also when `finally` replaces the result, because all are taken. `return this` gives the receiver, whose atoms were pushed by `go_C`. ∎ In the core. If a call inside the method throws, there is no result: S1.

**C4. A field is read.** The value was written by some assignment, initializer or constructor to the same declaration. `flowgraph.index` 1455 notes every write under the pair (declaring class, name) and `flowgraph.go_F` 1849 takes all of them, whatever the object, the order and the thread. By JLS 17.4.5 a read sees some write to that variable, never a value that nobody wrote, so data races do not break this rule. `flowgraph.own_field` 1135 finds the declaration as JLS 8.3 does: the class, then its superclasses, then the interfaces. A literal initializer is not a method and has no node. ∎ If the type of the object is known and no private field of a superclass has the name: S25, S35.

**C5. A condition inside a method.** `flowfacts.visit` 430 returns for a statement s the pair (can a jump leave s, conditions that decide it). By induction on the structure of s, the conditions attached to a statement contain every decision of this method that it depends on:
- block: a statement runs when the earlier ones completed normally; `flowfacts.sequence` 603 adds the conditions of every earlier jump to all later statements;
- `if`, loop, `switch`: the parts get the condition; a `switch` also its labels and guards;
- loop: the next pass depends on every jump out of the loop, also one that stands below; `flowfacts.end_loop` 661 adds the conditions of these jumps to the condition of the loop. A `continue` of this loop does not leave it and only controls what follows in the pass;
- after a statement that can be left, `leaves` passes its conditions to what follows, also behind a label or a loop;
- `&&`, `||`, `?:` (JLS 15.23 to 15.25): `flowfacts.choice` 585 gives the condition to the operands that can be skipped, when their evaluation can change something. When it cannot, only the value matters, and `uses` takes all operands. ∎

For jumps that are written. A call that throws is a jump too: S1.

**C6. The method runs at all.** `flowgraph.go_E` 1884 takes every call site, `flowgraph.entered_from` 1902 the conditions of the call and the question why the caller runs. A field initializer and the constructor of the superclass are reached from the constructor (JLS 12.5): `implicit` in `flowgraph.__init__` 115 and `flowgraph.construct` 352 go through all constructors, `this(...)` excluded, because it runs them itself. ∎ With one target per call. With several, the object decides which body runs: S5.

**C7. Which body a call runs.** Let the static type t of the receiver be right and a project type, and let the declaration be the one the compiler chose. The body that runs belongs to a class D above or equal to the class C of the object (JLS 15.12.4.4), C below t. If D is below t, `flowgraph.versions` 427 visits it as a member of `tree(t)`. If D is above t, it is the declaration itself, because `flowgraph.line` 399 looks through classes before interfaces, as Java does. If D is neither, some class between C and t inherits from D a method that t does not know; the loop over `_supers` of the classes of `tree(t)` adds it. ∎ For receivers of a known project type, when no simple name stands for two parameter classes and no overload has the substituted signature: S34. The choice of the overload is refuted: S27.

**C8 to C12** are the content of library objects, aliases, exceptions, code run by the language or a library, and static initialization. None of them is closed: section 5.

## 4. Proof of claim 2

`prune.possible` 51 computes a least set. `kept`, `made`, `classes`, `files`, `called` only grow; a method of an object whose class nobody created waits and is taken up again when the class is created. So the result is the same for every order of work, and it does not mention order or threads at all.

*Proof.* Order the methods of R by the moment of their first entry, over all threads. Induction: let all methods entered before m be kept. m is not in `dead` by P1. If m has no caller in R, it is in `roots` or `seen` by P2. Otherwise it was entered from some kept method (a caller runs before its callee, also when the call goes through a library or another thread), and P3 puts m into `front`. If m is static, a constructor, an initializer, or belongs to an interface or an enum, it is kept. Otherwise it ran on an object; the class of the object is at or below the class of m, and the object was created by a method entered before m, so by P4 `create` has put the class and all its supertypes, `line`, into `made`. So m does not wait. ∎

The three proofs of non-execution, separately:
1. *The log line is absent*: right under A14.
2. *No caller ran*: right under P2 and P3.
3. *No object was created*: right under P2 and P4. An object under construction counts as created, because `made_in` is taken from the method that contains `new`. Several objects, `null`, and `clone` add no case. Objects without a constructor: a stream (`revives`), reflection (`reflected_in`), a constructor reference (S50, refuted), the type of a field (380, refuted).

Static initializers: a class is initialized by the first static access, creation, static call or a subclass (JLS 12.4.1). `Loading.reads`, `made_in`, `home` and `_supers` cover these when the name is found; not covered are fields behind `import static` and `values`/`valueOf` of an enum (S42), and initializers in the body of an enum constant (S43).

P3 fails wherever the graph has no edge, so most holes of section 5 are holes of claim 2 as well: 44 of the programs lose a method that ran.

### 4.1 What a library can call

`entries` of a class are the methods that a library may call on its objects. Three rules make this set smaller (`flowgraph.can_override` 1072).

**(a) A private method is left out.** *Proven for calls*: compiled code of another class cannot refer to a private method (JVMS 5.4.4, the two classes are not nestmates), and a private method never overrides another one (JVMS 5.4.5), so a call of a library method never selects it. Run: `check_library_rules.py`, first test. *Not proven for reflection*: A5. A private method behind `this::m` is called through an object that the project made, and the reference is its caller in the graph.

**(b) A package-private method is left out when every unresolved superclass is of `java.*` or `javax.*`.** *Proven under A1 and A8*: a method of an interface is public, so a package-private method can only override a method of a class; it must be package-private too (JLS 8.4.8.3) and declared in the same package (JLS 8.4.8.1). The class loader refuses project classes in `java.*`, and classes of the JDK have no ancestors outside it. The first form of the rule, "the named superclass is in another package", was wrong: `p.Child extends q.Middle extends p.Base`, the library calls `p.Child.hook`.

**(c) Hooks of serialization are left out and run only behind a stream.** Only `ObjectInputStream` and `ObjectOutputStream` run them. *For calls of the project on these classes and their heirs*: proven, `flowgraph.is_stream` 907. *For the JDK*: in 22 of the 15631 source files of the JDK 21 a text search finds `new Object…Stream(` or `extends Object…Stream`; the workflow lists them. Of these, `SealedObject`, `SignedObject` and `MarshalledObject` take an object directly and are in the table; the others are used by key stores, bean files, LDAP, row sets (`CachedRowSet.createCopy`), drag and drop, MLet, JMX over RMI and RMI. They have no rule: a project that uses them needs A7. *For other libraries*: A7.

## 5. Holes

Every hole has a program, proven by execution. "Probe": the program passes when only the named place is changed in a copy of the code (`soundness_probes.py`, commit `19a5dc8`); a probe proves the cause, it is not a proposed correction. Where the word is missing, the cause was read from the facts of the method.

| | Hole | Programs (claims that fail) | Where, and what it does | What it should do | Probe |
|---|---|---|---|---|---|
| S1 | A call that can throw is not a jump | 300 (1), 301 (1), 302 (1), 303 (1), 311 (1) | `flowfacts.sequence` 603, `flowfacts.visit` 430 give no condition for a call; `flowgraph.go_R` 1790, `flowgraph.changes` 1853, `flowgraph.entered_from` 1902 do not ask; only `flowgraph.start` 1642 does, for the method of the log line and for calls on a smaller line number | JLS 14.1, 15.6: everything after the call depends on its normal completion. The exception of a call should be a condition of all later statements of the block, in every method, and in a loop also of the earlier ones | yes |
| S2 | Exceptions that no `throw` of the project makes | 304 (1), 305 (1), 306 (1), 307 (1) | `flowgraph.raises` 1566 knows only `throw` in the project; `flowfacts.attempt` 669 takes only calls and throws of the `try` block | JLS 11.1.1, 15.17.2, 15.12.4.4: a library call, a division, `null.m()`, an index, a cast can throw. Their operands belong to the source of the `catch` and to S1 | for 304, 305 |
| S3 | `raises` answers no although the method throws | 308 (1), 309 (1), 310 (1) | `flowgraph.raises` 1566 keeps the answer `False` that it found while the other method of a cycle was open; `flowfacts.visit` 430 leaves out a `throw` inside a lambda; field initializers and `super()` (`implicit`) are not asked | search the reachable methods without a memo of open answers, count the lambda and the implicit parts | yes |
| S4 | `catch` does not know the conditions of the throw | 397 (1), 399 (1) | `flowfacts.attempt` 669: `k = self.cond(source)` has the atoms, the conditions `guards` go only to the variable of the clause; `flowgraph.atoms` 1660, case `x`, pushes a library call without its conditions | the body of the clause should have `guards` and the conditions of the calls that can throw | yes |
| S5 | The object that chooses the method is forgotten | 312 (1), 313 (1), 314 (1) | `flowgraph.entered_from` 1902 pushes only the conditions of the call, `flowgraph.changes` 1853 only the arguments | JLS 15.12.4.4: which body runs depends on the class of the receiver, so the atoms of the receiver belong to both | yes |
| S6 | Condition of a call that the language makes | 394 (1) | `flowgraph.through_library` 857 stores the caller as `(mid, -1)`, without the place | `iterator()`, `toString()` should keep the conditions of the loop or the expression | yes |
| S7 | How often a library runs a lambda | 327 (1) | `flowgraph.atoms` 1660, case `l`: only targets in the project; for a library call the walk ends | the receiver and the other arguments of the library call decide whether and how often the lambda runs | yes |
| S8 | `text += object` | 315 (1,2) | `flowfacts.visit` 430, assignment: atoms are `uses(right)`, no atom `s` | JLS 15.26.2 with 5.1.11: `toString` of the right side runs | yes |
| S9 | Text of a value whose class is not seen | 316 (1,2), 333 (1), 334 (1) | `flowgraph.texts` 655 returns nothing for an unknown type and looks only at the first level of type arguments that are project classes | unknown, `Object`, `?` and type variables: every `toString`; nested arguments: all levels | yes |
| S10 | Implicit `toString`, `equals`, `hashCode` of a record | 335 (1,2) | `flowgraph.on_objects` 643 finds no declared method and stops | they call the same method of every component | no |
| S11 | An inherited library method calls an override | 382 (1), 383 (1) | `flowgraph.texts` 655 and `flowgraph.elements` 671 return nothing when the class does not declare `toString` or `iterator` | `Throwable.toString` calls `getMessage`, the iterator of `AbstractList` calls `get` and `size`: `entries` of the class | yes |
| S12 | Lists `KEYED` and `TEXT` | 369 (1,2) | `flowgraph.touched` 1004: for an argument of type `Object` only the listed names run `equals`, `hashCode`, `toString` | any library call can run them | yes |
| S13 | Text in the update part of `for` | 326 (2) | `flowgraph.through_library` 857 reads `spots`, conditions and arguments; the update of a `for` is in none of them. Only claim 2 | read the atoms of the definitions too | yes |
| S14 | What the library runs while it changes an object | 336 (1), 338 (1) | `flowgraph.index` 1455 notes the arguments of `add`, `removeIf` | `equals` of the elements and `test` of the predicate decide the new content: the call itself, `('c', i)`, belongs to the change | yes |
| S15 | Changes are recognized by names | 329 (1), 375 (1) | `flowgraph.index` 1455: `bare or startswith(MUTATORS)`, `FILL` | `String h = in.readLine()` changes the reader, `Collections.swap` its argument. Without a list of pure methods every library call changes its receiver and its arguments | yes |
| S16 | Content inherited from a library class | 346 (1), 347 (1), 392 (1), 393 (1) | `flowgraph.on_this` 1490 takes only named calls on the object itself | `super(args)`, `this` as an argument or a value, and calls on a variable of the class belong to the same content | for 346 |
| S17 | One object under two names: containers and factories | 317 (1), 320 (1), 339 (1), 340 (1) | `flowgraph.holders` 1500 follows only the names `KEEP` and `PART`, and only from the result to the receiver | `append` returns its receiver, `synchronizedList(x)` a view of x; an object put into a collection can be changed after it is taken out | for 320 |
| S18 | One object under two names: parameters | 318 (1), 319 (1) | `flowgraph.getter` 1529 keeps only fields; `flowgraph.kept` 1556 wants the atoms of the written value to be exactly the parameter | a returned parameter is the argument; `requireNonNull(p)` and `p != null ? p : x` keep p | yes |
| S19 | One object in two fields | 341 (1) | `flowgraph.holders` 1500 returns a field and does not follow what was written into it | follow the writers of the field, as it follows the aliases of a variable | no |
| S20 | `switch` or `?:` as an object | 342 (1), 343 (1) | `flowfacts.objects` 385 knows `?:` but not `switch`; `flowfacts.root` 370 knows neither, so `(c ? a : b).add(x)` has no receiver | all branches | yes |
| S21 | Limits in the search for holders | 344 (1), 345 (1), 370 (1) | `flowgraph.getter` 1529: `len(d.atoms) <= 2`; `flowgraph.holders` 1500: `depth > 4`, `ts[:8]` | a visited set instead of numbers | yes |
| S23 | Second and later variable argument | 322 (1) | `flowgraph.given` 1834 takes only the argument with the number of the parameter | JLS 15.12.4.2: the last parameter gets all arguments from its position on | yes |
| S24 | Parameters of a callback object | 328 (1) | `flowgraph.given` 1834 takes only the arguments of the library call | `items.forEach(new Printer())` passes elements of the receiver | yes |
| S25 | The type is not found | 330 (1), 366 (1,2), 367 (1,2), 390 (1) | `flowgraph.find_place` 1150 drops the field; `flowgraph.heirs` 1121 gives nothing when more than 6 (or 60) methods have the name | fields: every field with the name; methods: all of them. The usual sources of an unknown type: `values()`, `findFirst().get()`, `Collections.max` | yes |
| S26 | The type is found and wrong | 360 (1,2), 361 (1,2), 362 (1,2), 363 (1,2), 364 (1,2), 365 (1,2), 368 (1,2), 395 (1,2) | `RESULT`: `List.remove(int)` is not boolean; `RECAST`: `flatMap`, `reduce`; `flowgraph.find_type` 1253 takes the last type argument for keys, enumerations and entries; `flowgraph.library_args` 1235 takes the first generic parent; `flowgraph.result` 1402 takes the first candidate | worse than an unknown type, because the search for all methods with the name does not start. In doubt: unknown | yes |
| S27 | Choice of the overload | 331 (1,2), 332 (1,2) | `flowgraph.fitting` 474 prefers a sure fit (`Object`) to a possible one (`Queue`); table `JDK` lacks `Comparable`, `AbstractMap` and others and answers no | JLS 15.12.2.5: the more specific one wins, so a possible fit must stay beside a sure one; a type that is not in the table: possible | yes |
| S28 | Project class named like a class of `java.lang` | 337 (1) | `flowgraph.touched` 1004, `flowgraph.accepts` 519 look the name up in `FINAL` before the project | JLS 6.4.1: the project class hides it | yes |
| S29 | `Thread t = new Worker()` | 349 (1) | `flowgraph.touched` 1004 skips types of `COMMON` | the object can be of a project class: `Thread`, `Object`, `List` | yes |
| S30 | Callback without `@Override` | 348 (1,2) | `flowgraph.is_new` 1105: the class marks another method, so this one is taken for new | `@Override` is optional. Compare with the interface, or keep the method | yes |
| S31 | Inherited member class | 351 (1,2), 358 (1,2) | `Snapshot._resolve_type`: package and imports before inherited classes; `Sub.Item` only when `Sub` declares it | JLS 6.4.1, 8.5, 6.5.5.2 | for 351 |
| S32 | Local class | 352 (1,2), 353 (1,2) | `javafacts.declare_type` names it like a member class: the second one with the name is lost, and it hides a class of the package everywhere in the file | JLS 6.3: its scope is the rest of its block | for 353 |
| S33 | Two static imports of one name | 354 (1,2) | `flowgraph.__init__` 115: `statics` keeps one class per name | JLS 7.5.3: all of them | yes |
| S34 | Does the lower method override | 355 (1,2), 398 (1,2) | `flowgraph.same_signature` 369 compares simple names of parameter types, and says no when another overload has exactly this signature | JLS 8.4.2, 8.4.8.1: compare the classes; one method can override two | yes |
| S35 | Private members of a superclass | 356 (1,2), 357 (1) | `flowgraph.declared` 387, `flowgraph.own_field` 1135 take them | JLS 8.2: they are not inherited, the name means the member of the outer class | for 356 |
| S36 | `super.part.m()` | 359 (1,2) | `flowfacts.recv` 201 gives `?part`, the field of this class | JLS 15.11.2: the field of the superclass | yes |
| S37 | Package with a capital letter | 385 (1,2) | `Snapshot._resolve_type` cuts a full name at the first capital letter | JLS 6.5.4: try every cut | no |
| S39 | What is a log statement | 350 (1,2), 388 (1,2) | `javafacts.LOGGER` accepts every name that starts with `log`; `walk` makes no call of it | the end of the pattern; and a call when the type is a project class | for 350 |
| S41 | `Class.forName` as the trigger | 371 (1), 116 (2) | `flowgraph.note_loads` 218 knows no reflection (claim 1); `flowfacts.CLASS_NAME` wants a package in the name (claim 2, program 116) | JLS 12.4.1: the call initializes the class | for 116 |
| S42 | Other triggers of a class | 372 (1,2), 373 (1,2), 378 (2) | `flowfacts.visit` 430 notes only `X.field`; `prune.__init__` 34 (`Loading`) the same | a field behind `import static` or of an outer class; `values()` and `valueOf()` of an enum, which also create the constants | for 373, 378 |
| S43 | Initializers of an enum | 374 (1), 379 (2) | `flowgraph.__init__` 115, `implicit`: no constructor in the text, no caller; `prune.possible` 51 creates the class of a constant body and does not run its initializers | JLS 8.9.1, 8.9.2 | for 379 |
| S45 | Field written by its name | 376 (1) | no rule | `AtomicReferenceFieldUpdater`, `VarHandle`, `Field.set` with a name in the project: a write | no |
| S46 | The library creates the object | 384 (2), 409 (1,2) | `prune.possible` 51 marks the class as created and does not run its constructor and initializers; `created` belongs only to calls named `newInstance` | a class literal or a name given to a library: the constructors and initializers run. The same with Jackson, `check_library_rules.py` | for 384 |
| S50 | `Worker::new` | 377 (2), 115 (2) | `flowgraph.made_in` 1703 asks for the name `<init>`, a reference has the name `<ref>` | a constructor reference creates objects; the class can be without a constructor in the text | for 377 |
| S51 | Objects and methods found by reflection over declarations | 380 (2), 381 (2) | no rule: assumptions A4 and A6 | at least: a class that is the type of a field of a reflected class counts as created | no |
| S52 | Numbers and names that the caller of the walk relies on | 389 (1) | `limit=40` of `flowgraph.slice` 1575; `Snapshot.find_frame`: anonymous classes are numbered over the whole outer class, javac numbers them per class, so `Main$2` can be another class (`check_settings.py`, part `frame`) | report that the limit was reached; trust the line number of the frame more than the number of the class | yes |
| S53 | State outside the objects of the program | 321 (1) | no rule: assumptions A9 and A10 (`System.exit`, `check_settings.py`) | at least `setProperty` and `getProperty` | no |
| S54 | The library calls a method by name | 411 (1,2) | `invocable` belongs only to calls of `Method.invoke` in the project, and strings count only when some file of the project looks methods up. A class without a library parent has no `entries` at all | `EventHandler.create(…, target, "refresh")`, Jackson with a public setter of a plain class: public methods of a class given to a library, and every method whose name is a string of the project, should have the library call as a caller | no |

Found here and corrected since, by the agent who repairs the graph:

| | Programs | Hole | Commit |
|---|---|---|---|
| S7 | 325, 387, 402 | when a lambda given to a thread, an executor or a collection runs | `15a689e` |
| S22 | 401 | a loop element is an alias of the collection (lost by 02f0b88) | `85f4e6e` |
| S38 | 403 | the word `static` in the text of an annotation | `778d88b` |
| S40 | 404 | accessor of a component whose name contains another one (came with b9ab3be) | `f334591` |
| S44 | 400, 405 | the trigger of a static initializer that writes a foreign field or reads a changing one (lost by 02f0b88) | `31d9344` |
| S47 | 406 | the name of a method stands in another file than the lookup | `43826fb` |
| S48 | 407, 408, 410 | object streams inside the JDK and heirs of the stream classes (407 lost by 463fcd6) | `e214b84` |

## 6. Every shortcut in the code

| Shortcut | Verdict |
|---|---|
| `MAX_VIRTUAL = 25`, `len(seen) < 400` in `snapshot.py` | not used by the graph: `build(False)` does not resolve calls |
| `len(seen) < 40` in `Snapshot._resolve_type` | a cut: an inherited nested class behind more than 40 supertypes is not found; no program |
| `heirs(…, 60 or 6)` | a cut, refuted: 366, 367, 390 |
| `[:8]` in `raises` and `holders`, `depth > 4`, `len(d.atoms) <= 2` | cuts, refuted: 370, 345, 344; `raises` with nine overrides has no program |
| `depth > 8` in `find_type` | gives "unknown", then `heirs` decides |
| `len(...) == 1` in `find_type` | gives "unknown", then `heirs` decides (B22) |
| `return []` in `find` for `getClass`, `wait`, `notify`, `clone` | right for the final methods; `clone` on a receiver of unknown type is a cut, no program |
| `return out` in `touched` for `add`, `get`, `set` of a `List` | right: a list compares elements only in a search |
| `limit = 40` | a cut without a sign, refuted: 389 |
| `budget` | a cut with a sign, `exhausted` |
| `up` | proven, C2 |
| `renewed` | proven, C1 |
| `barred`, `only`, `real`, `known` | restrictions chosen by the caller; right only if the excluded methods did not run and, for `known`, under A15 |
| `QUIET` | right by reading, no program: these methods of JDK containers do not call an element. `size()` of a part of a `TreeMap` compares keys, but the call that made the part has `compareTo` already |
| `COMMON` | refuted: 349 |
| `KEYED`, `TEXT` | refuted: 369, 316, 333, 334 |
| `WIDER`, `BOXES` | equal to JLS 5.1.2 and 5.1.7 |
| `FINAL` | right for the JDK, refuted for a project class with such a name: 337 |
| `JDK` | incomplete, refuted: 331, 332 |
| `RESULT`, `ELEMENT`, `KEEP`, `RENAMED`, `RECAST` | refuted: 360 to 365, 395 |
| `MUTATORS`, `FILL`, `PART` | refuted: 329, 375, 317, 320, 340 |
| the pattern `LOGGER` | refuted: 350 |

## 7. All cases

Status: **proven** (for every program of the described kind), **proven under** an assumption, **refuted** (the number of the hole), **tested** (its programs pass, there is no proof). "Corrected" means an error of the list B1 to B29 of `CONSTRUCTS.md` that no longer exists in this commit; its program passes.

| Case | Code | Programs | Status |
|---|---|---|---|
| Local variable: declaration, assignment, `op=`, `++`, loop variable, scope | `flowfacts.declare` 181, `flowfacts.assign` 405, `flowgraph.go_L` 1814 | 20 96 110 111 147-151 200 223-226 | proven, C1 |
| Old value forgotten | `flowfacts.renewed` 397 | 110 111 | proven, C1 |
| Variable of a pattern (B1) | `flowfacts.bind` 285 | 118-121 123-126 237 | tested, B1 corrected |
| Value of a `switch` (B2) | `flowfacts.end_switch` 653 | 125 249 | tested, B2 corrected |
| Parameter, fixed arity | `flowgraph.given` 1834, `flowgraph.sites` 1911 | 7 188 | proven, C2 |
| Parameter, variable arity | `flowgraph.given` 1834 | 167 322 | refuted S23 |
| Parameter of a lambda or a method reference called by the project (B11, B12) | `flowgraph.link_functions` 783 | 178-183 386 | tested, B11 and B12 corrected |
| Parameter of a callback object | `flowgraph.go_P` 1843 | 328 | refuted S24 |
| Result of a call | `flowgraph.go_C` 1749, `flowgraph.go_R` 1790 | 6 50 161 162 | proven for the core, C3; refuted when a call inside can throw, S1 |
| Field, any object, any order, any thread | `flowgraph.index` 1455, `flowgraph.go_F` 1849 | 1-5 26 44 62 80 82 | proven, C4, for receivers of a known type |
| Field of a receiver of unknown type | `flowgraph.find_place` 1150 | 330 | refuted S25 |
| Field by `import static` (B26) | `flowgraph.imported_field` 1170 | 235 | tested, B26 corrected |
| Hidden and private fields, `super.f` | `flowgraph.own_field` 1135, `flowfacts.recv` 201 | 357 359 | refuted S35, S36 |
| Implicit fields, accessors, constructor of a record (B4, B5) | `javafacts.implicit_members` | 136-139 404 | tested, B4 and B5 corrected |
| Implicit `toString`, `equals`, `hashCode` of a record | `flowgraph.on_objects` 643 | 335 | refuted S10 |
| Array element | `flowfacts.assign` 405 (`stores`), `flowgraph.index` 1455 | 13 149 150 152-156 | tested (B29 corrected); two names of one array are not always linked, S17 to S21 |
| Content of a library object, change by a call | `flowgraph.index` 1455 | 8-11 15 60 78 | refuted S14, S15 |
| Content inherited from a library class (B17) | `flowgraph.on_this` 1490, `flowgraph.inherited_content` 1769 | 172 246 346 347 392 393 | B17 corrected; refuted S16 |
| Two names of one object | `flowgraph.holders` 1500, `flowfacts.objects` 385, `flowgraph.getter` 1529, `flowgraph.fills` 1544 | 10-12 153 401; 317-320 339-345 370 | refuted S17 to S21 |
| `if`, loops, `switch`, `break`, `continue`, `return`, labels (B6, B7) | `flowfacts.visit` 430, `flowfacts.sequence` 603, `flowfacts.loop` 614, `flowfacts.end_loop` 661 | 32 33 62 66 128-134 141-146 242 | proven, C5 |
| `&&`, `\|\|`, `?:` (B8) | `flowfacts.choice` 585 | 202-205 | proven, C5 |
| `throw` and `assert` in the same method (B9) | `flowfacts.visit` 430, `flowfacts.attempt` 669 | 34-36 165 166 236 396 | refuted for the body of `catch`, S4; otherwise tested, B9 corrected |
| Exception of a call in the method of the log line, above it | `flowgraph.start` 1642, `flowgraph.failure` 1690 | 137 | tested; refuted for exceptions without a `throw` of the project, S2, S3 |
| Exception of a call anywhere else | `flowgraph.entered_from` 1902, `flowgraph.changes` 1853, `flowgraph.go_R` 1790 | 300-303 311 | refuted S1 |
| Exceptions of operators and library calls | `flowgraph.raises` 1566 | 304-307 397 | refuted S2, S4 |
| `finally` | `flowfacts.attempt` 669 | 37 161-163 | tested |
| Why a method runs, one target | `flowgraph.go_E` 1884, `flowgraph.entered_from` 1902 | 32 33 | proven, C6 |
| Why this override runs | `flowgraph.entered_from` 1902, `flowgraph.changes` 1853 | 312-314 | refuted S5 |
| Constructor, `super(...)`, `this(...)`, field initializers | `implicit`, `flowgraph.construct` 352 | 5 75 84 169-171 207 | proven, C6; refuted for an enum, S43 |
| Which body a call runs, receiver of a known project type | `flowgraph.versions` 427, `flowgraph.line` 399, `flowgraph.tree` 415 | 16 17 56 97 106 214 247 | proven, C7; refuted for equal simple names and substituted overloads, S34 |
| `X.super.m()`, `X.super::m` (B13, B14) | `flowgraph.find` 260 | 214 247 | tested, B13 and B14 corrected |
| Overload | `flowgraph.fitting` 474, `flowgraph.accepts` 519 | 74 94 215-219 331 332 | refuted S27; B21, B23, B25 corrected |
| Type of an expression (B10, B18, B19, B21 to B25) | `flowfacts.recv` 201, `flowgraph.find_type` 1253, `flowgraph.result` 1402 | 160 195-201 209 211 219 243; 360-368 395 | B errors corrected; refuted S25, S26, S28 |
| Name of a class or method | `Snapshot._resolve_type`, `flowgraph.declared` 387 | 72 83 93 109; 351-358 385 | refuted S31 to S35, S37 |
| Assignment to a name in parentheses (B20) | tree-sitter-java 0.23.5 | 212 | refuted, the grammar gives an error node; A3 |
| Implicit `toString` | `flowfacts.shown` 360, `flowgraph.texts` 655 | 39 105 115 315 316 326 333 334 382 | refuted S8, S9, S11, S13 |
| Implicit iterator | `flowgraph.elements` 671 | 69 383 394 | refuted S6, S11 |
| Implicit `close` (B15), accessors of a record pattern (B3) | `flowfacts.close` 718, `flowfacts.visit` 430 | 122 157-159 241 | tested, B3 and B15 corrected |
| `equals`, `hashCode`, `compareTo` run by a library | `flowgraph.touched` 1004 | 40 65 91 336 337 369 | refuted S12, S14, S28 |
| Callback object given to a library | `flowgraph.touched` 1004, `flowgraph.entries` 1058, `flowgraph.is_new` 1105 | 45 53 91 98 348 349 | refuted S29, S30; right for a private method, 4.1 |
| Lambda run by a library | `flowgraph.atoms` 1660 (`l`, `d`), `flowgraph.go_U` 1714 | 325 327 387 402 | refuted S7 |
| Static initializer: when it runs (B16) | `flowgraph.note_loads` 218, `flowgraph.loaded_by` 1894, `flowgraph.constant_of_own_class` 1870 | 57 173 244 245 400 405; 371-374 | refuted S41 to S43 |
| Reflection on a method | `invocable`, `flowgraph.through_library` 857 | 113 114 406; 381 411 | refuted S54; under A4 for `Method.invoke` |
| Reflection on a field, annotation values (B28) | no code | 227-229 376 | refuted S45, A4 |
| Object streams | `flowgraph.serializes` 930, `flowgraph.may_write` 914, `flowgraph.is_stream` 907 | 117 253-255 407 408 410 | proven for the stream classes and their heirs; A7 for everything else, 4.1 |
| String templates (B27) | `javafacts.walk` | 239 240 | refuted; the syntax was removed in Java 23 |
| Loggers | `javafacts.LOGGER` | 350 388 | refuted S39, A12 |
| Limits of the walk | `flowgraph.slice` 1575 | 389 | refuted S52, A16 |
| Claim 2: order of work, several threads | `prune.possible` 51 | `check_prune.py`, all | proven, section 4 |
| Claim 2: the log line is absent | `dead` | `check_prune.py`, all | proven under A14 |
| Claim 2: no caller ran | `front`, `prune.callees` 15 | `check_prune.py`, all | proven under P2, P3; P3 refuted by most holes |
| Claim 2: nobody created an object | `made`, `waiting` | 377 378 380 | proven under P4; P4 refuted S42, S50, S51 |
| Claim 2: static initializers | `prune.__init__` 34 (`Loading`) | 116 372 373 379 | refuted S41 to S43 |
| Claim 2: constructors run by a library | `prune.possible` 51 | 384 409 | refuted S46 |
