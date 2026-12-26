# Java constructs and the graph

Every named node kind of tree-sitter-java 0.23.5 (142 kinds): what it means for data flow, conditions or calls, which program in `cases/` checks it, and whether the graph passes.

A program passes when every `CAUSE` method is in the slice of the `LOG` line and no `NOT` method is. `cases/run_cases.py` proves the marks by execution (all 266 programs, Java 21 with preview features). `check_cases.py` checks the graph: causes 321, lost 8, of them reached as a forgotten update 3; unrelated 295, taken by mistake 10.

The first check of the programs 118-249 (commit `a9cd958` of the graph) found 29 errors. 26 are corrected, 3 are left as limitations. Of the 149 programs from 118 on, 143 pass now. The older programs that still fail are unchanged: 59 and 73 (an update that nobody wrote) and the extra methods of 29, 46-49, 51, 68, 76, 81, 109.

A pass means this one program passes.

What a library may call on a project object (programs 250-257 and 406-408): a lambda or a method that it can see. A private method without an annotation, a serialization hook (only an object stream or a library that serializes by itself calls it) and a method without an access modifier whose library superclasses are all of java.* or javax.* are left out; a private setter stays, Jackson calls it. A subclass of an object stream is a stream; `SealedObject`, `SignedObject` and `MarshalledObject` of the JDK serialize by themselves; a library outside the JDK that gets a serializable object can write it (it is not assumed to read it). `lib/` in a program is compiled but not given to the graph.

The programs 400-408 come from the proof work: each showed a cause that the graph lost.

## Node kinds

| Node kind | Meaning | Programs | Graph |
|---|---|---|---|
| `annotated_type` | annotation on a type; the type must stay readable | 231 | pass |
| `annotation` | data read by reflection | 227 228 | FAIL B28 (227 228) |
| `annotation_argument_list` | data read by reflection | 227 228 | FAIL B28 (227 228) |
| `annotation_type_body` | declares annotation values, defaults and constants | 229 230 | FAIL B28 (229) |
| `annotation_type_declaration` | declares annotation values, defaults and constants | 229 230 | FAIL B28 (229) |
| `annotation_type_element_declaration` | declares annotation values, defaults and constants | 229 | FAIL B28 (229) |
| `argument_list` | values passed to parameters | 7 | pass |
| `array_access` | element of an array | 13 152 153 156 | pass |
| `array_creation_expression` | new array; the size is data | 155 152 | pass |
| `array_initializer` | elements of an array | 154 156 | pass |
| `array_type` | type of an array | 13 167 | pass |
| `assert_statement` | conditional throw when assertions are on | 165 166 | pass |
| `assignment_expression` | definition of a variable, field or element; also compound | 147 151 223 224 | pass |
| `asterisk` | which class or member a name means | 83 235 | pass |
| `binary_expression` | value from two operands; `&&`/`\|\|` skip the right one | 203 204 219 | pass |
| `binary_integer_literal` | constant; type chooses the overload | 215 | pass |
| `block` | container; order of statements | 1 | pass |
| `block_comment` | no meaning; must not disturb anything | 95 211 | pass |
| `boolean_type` | primitive types: overload choice; no flow | 218 | pass |
| `break_statement` | leaves a loop or block, decides what still runs | 141 143 144 | pass |
| `cast_expression` | type of a value: dispatch and overload | 221 222 | pass |
| `catch_clause` | receives the exception | 35 238 | pass |
| `catch_formal_parameter` | receives the exception | 35 238 | pass |
| `catch_type` | type of the caught value; multi-catch | 160 | pass |
| `character_literal` | constant; type chooses the overload | 218 | pass |
| `class_body` | members, dispatch | 17 171 | pass |
| `class_declaration` | members, dispatch | 17 171 | pass |
| `class_literal` | names a class: reflection, generic result type | 92 197 | pass |
| `compact_constructor_declaration` | changes or checks record components | 136 137 | pass |
| `constant_declaration` | constant of an interface or annotation | 173 230 244 | pass |
| `constructor_body` | unit of the graph | 5 207 | pass |
| `constructor_declaration` | unit of the graph | 5 207 | pass |
| `continue_statement` | skips the rest of an iteration | 142 145 | pass |
| `decimal_floating_point_literal` | constant; type chooses the overload | 217 | pass |
| `decimal_integer_literal` | constant; type chooses the overload | 215 216 | pass |
| `dimensions` | array brackets, also C style; part of the type | 155 154 | pass |
| `dimensions_expr` | new array; the size is data | 155 152 | pass |
| `do_statement` | condition after the body | 146 | pass |
| `element_value_array_initializer` | data read by reflection | 228 | FAIL B28 (228) |
| `element_value_pair` | data read by reflection | 228 | FAIL B28 (228) |
| `enhanced_for_statement` | iterator and elements | 20 69 210 | pass |
| `enum_body` | constants are objects with constructor and methods | 103 174 175 191 | pass |
| `enum_body_declarations` | constants are objects with constructor and methods | 103 174 191 | pass |
| `enum_constant` | constants are objects with constructor and methods | 103 174 175 191 | pass |
| `enum_declaration` | constants are objects with constructor and methods | 103 174 175 191 | pass |
| `escape_sequence` | part of a string literal, no flow of its own | - | nothing to check |
| `explicit_constructor_invocation` | call of another constructor | 75 207 139 | pass |
| `exports_module_directive` | no flow inside code: `module-info.java` is excluded by `snapshot.production`. Only `provides ... with` creates classes (ServiceLoader); NOT tested | - | not tested |
| `expression_statement` | container; order of statements | 1 | pass |
| `extends_interfaces` | inheritance, needed for dispatch | 106 | pass |
| `false` | constant; type chooses the overload | 30 33 | pass |
| `field_access` | read or write of a field of an object | 1 194 213 | pass |
| `field_declaration` | field and its initializer | 4 176 177 | pass |
| `finally_clause` | runs always, may change or replace the result | 161 162 163 | pass |
| `floating_point_type` | primitive types: overload choice; no flow | 217 | pass |
| `for_statement` | init, condition, update | 225 226 | pass |
| `formal_parameter` | variables of a method, filled by callers | 7 188 | pass |
| `formal_parameters` | variables of a method, filled by callers | 7 188 | pass |
| `generic_type` | element and result types | 19 198 196 | pass |
| `guard` | `when`: extra condition of an arm | 127 242 | pass |
| `hex_floating_point_literal` | constant; type chooses the overload | 217 | pass |
| `hex_integer_literal` | constant; type chooses the overload | 215 216 | pass |
| `identifier` | name: local, field or type | 1 121 235 | pass |
| `if_statement` | control dependence | 32 33 | pass |
| `import_declaration` | which class or member a name means | 72 83 235 | pass |
| `inferred_parameters` | parameters of a lambda without types | 189 | pass |
| `instanceof_expression` | condition; may declare a variable | 67 118 119 120 121 | pass |
| `integral_type` | primitive types: overload choice; no flow | 216 217 218 | pass |
| `interface_body` | dispatch, default methods, constants | 56 173 192 | pass |
| `interface_declaration` | dispatch, default methods, constants | 56 173 192 | pass |
| `labeled_statement` | target of `break`/`continue` | 141 142 143 | pass |
| `lambda_expression` | code that runs later; parameters get values | 23 177 178 179 187 188 189 222 250 251 | pass |
| `line_comment` | no meaning; must not disturb anything | 95 211 | pass |
| `local_variable_declaration` | definition | 20 110 200 | pass |
| `marker_annotation` | no value; used by libraries (`@Override` also marks overrides for the graph) | 39 | pass |
| `method_declaration` | unit of the graph | 6 5 207 | pass |
| `method_invocation` | call | 6 206 214 | pass |
| `method_reference` | call of the referenced method later | 180 181 182 183 184 185 186 247 | pass |
| `modifiers` | static, abstract, synchronized: dispatch and initialization; private and package access: what a library can call | 106 245 252 256 257 | pass |
| `module_body` | no flow inside code: `module-info.java` is excluded by `snapshot.production`. Only `provides ... with` creates classes (ServiceLoader); NOT tested | - | not tested |
| `module_declaration` | no flow inside code: `module-info.java` is excluded by `snapshot.production`. Only `provides ... with` creates classes (ServiceLoader); NOT tested | - | not tested |
| `multiline_string_fragment` | text block content | 135 | pass |
| `null_literal` | constant; type chooses the overload | 218 134 | pass |
| `object_creation_expression` | creation and constructor call | 5 183 | pass |
| `octal_integer_literal` | constant; type chooses the overload | 215 | pass |
| `opens_module_directive` | no flow inside code: `module-info.java` is excluded by `snapshot.production`. Only `provides ... with` creates classes (ServiceLoader); NOT tested | - | not tested |
| `package_declaration` | which class a name means | 72 235 | pass |
| `parenthesized_expression` | no meaning of its own, must be transparent | 211 212 | FAIL B20 (212) |
| `pattern` | wrapper of a pattern in `case` | 125 126 | pass |
| `permits` | list of allowed subtypes; no flow of its own, dispatch comes from `implements` | 140 | pass |
| `program` | container; order of statements | 1 | pass |
| `provides_module_directive` | no flow inside code: `module-info.java` is excluded by `snapshot.production`. Only `provides ... with` creates classes (ServiceLoader); NOT tested | - | not tested |
| `receiver_parameter` | written `this`; must not shift the arguments | 208 | pass |
| `record_declaration` | implicit fields, constructor, accessors | 28 138 139 190 210 | pass |
| `record_pattern` | takes a record apart through its accessors and declares variables | 122 123 124 126 | pass |
| `record_pattern_body` | takes a record apart through its accessors and declares variables | 122 123 124 126 | pass |
| `record_pattern_component` | takes a record apart through its accessors and declares variables | 122 123 124 126 | pass |
| `requires_modifier` | no flow inside code: `module-info.java` is excluded by `snapshot.production`. Only `provides ... with` creates classes (ServiceLoader); NOT tested | - | not tested |
| `requires_module_directive` | no flow inside code: `module-info.java` is excluded by `snapshot.production`. Only `provides ... with` creates classes (ServiceLoader); NOT tested | - | not tested |
| `resource` | declares or names a resource; `close()` is called implicitly | 157 158 159 241 | pass |
| `resource_specification` | declares or names a resource; `close()` is called implicitly | 157 158 159 241 | pass |
| `return_statement` | value of the method; control | 6 162 | pass |
| `scoped_identifier` | which class or member a name means | 72 235 | pass |
| `scoped_type_identifier` | qualified type name | 234 | pass |
| `spread_parameter` | varargs: many arguments go to one array; overload choice | 167 168 | pass |
| `static_initializer` | runs on the first use of the class | 57 245 | pass |
| `string_fragment` | part of a string literal, no flow of its own | 135 | pass |
| `string_interpolation` | string template: code inside a literal (preview in 21) | 239 240 | FAIL B27 (239 240) |
| `string_literal` | constant; class or method name for reflection; overload | 116 218 135 | pass |
| `super` | parent member, not virtual | 75 185 213 214 | pass |
| `super_interfaces` | inheritance, needed for dispatch | 17 106 | pass |
| `superclass` | inheritance, needed for dispatch | 16 17 106 | pass |
| `switch_block` | body of a switch | 128 131 | pass |
| `switch_block_statement_group` | old form with fall through | 131 130 132 | pass |
| `switch_expression` | selector chooses the arm; value of the arm (also the switch statement) | 29 128 129 201 | extra method only (29), older case |
| `switch_label` | what selects the arm: constants, patterns, default | 132 133 134 175 | pass |
| `switch_rule` | arrow arm | 128 129 134 | pass |
| `synchronized_statement` | block with a lock; flow as usual | 164 | pass |
| `template_expression` | string template: code inside a literal (preview in 21) | 239 240 | FAIL B27 (239 240) |
| `ternary_expression` | condition chooses the value and what runs | 199 200 202 205 | pass |
| `this` | the object itself | 194 207 186 | pass |
| `throw_statement` | exception value and control | 34 35 236 | pass |
| `throws` | compile-time check only; the flow goes through `throw` and `catch` | 236 | pass |
| `true` | constant; type chooses the overload | 218 | pass |
| `try_statement` | exceptional flow | 35 161 | pass |
| `try_with_resources_statement` | declares or names a resource; `close()` is called implicitly | 157 158 159 241 | pass |
| `type_arguments` | element and result types | 19 198 196 | pass |
| `type_bound` | type variables and bounds: dispatch | 86 233 248 | pass |
| `type_identifier` | type name: dispatch | 17 | pass |
| `type_list` | inheritance, needed for dispatch | 17 106 | pass |
| `type_parameter` | type variables and bounds: dispatch | 86 233 248 | pass |
| `type_parameters` | type variables and bounds: dispatch | 86 233 248 | pass |
| `type_pattern` | test of a type that declares a variable | 125 127 | pass |
| `unary_expression` | value from one operand | 220 | pass |
| `underscore_pattern` | ignored component (preview in 21) | 237 238 | pass |
| `update_expression` | `++`/`--`: read and write | 148 149 | pass |
| `uses_module_directive` | no flow inside code: `module-info.java` is excluded by `snapshot.production`. Only `provides ... with` creates classes (ServiceLoader); NOT tested | - | not tested |
| `variable_declarator` | definition | 20 110 200 | pass |
| `void_type` | primitive types: overload choice; no flow | 216 217 218 | pass |
| `while_statement` | control dependence | 62 144 223 | pass |
| `wildcard` | bound of an element type | 232 | pass |
| `yield_statement` | value of a switch arm | 129 130 249 | pass |

## Known limitations

Besides the three below: a lambda kept in a variable is followed to calls on a variable, a field or an interface of the project that hold it, and to library methods that get it. A switch has one condition for all its arms: every label and guard belongs to it. A call without a source can always end with an exception: what it is given decides, and a catch clause depends on everything that can fail inside its try.

Added from data dependences recorded in real runs (programs 480-498): the operands of a failing store decide the catch; a method that returns its parameter gives a second name of the argument; a field that a parent in the JDK declares belongs to the objects of the project class under it.

Not modelled:

- Reading a field through null is not an operator that can throw: a method call, a field store, a division, an array access and a cast are.
- A call on a project class whose name looks like a logger is a log statement, not a call (program 388).
- The walk stops at a cost of 40; `beyond_limit` in the record says how many places it left (program 389). Anonymous classes are numbered over the outer class, javac numbers them per class.
- A class that cannot be initialized decides the uses that go through a call or a creation, not a plain read of a static field from outside.

Building time, against the graph before these corrections (commit `cc6dce0`), one process on a GitHub runner: KAFKA-19898 56.6 s instead of 34.4 s (1.65 times), KAFKA-16600 50.1 s instead of 26.3 s (1.90 times), ZOOKEEPER-1069 2.8 s instead of 2.4 s; peak memory for Kafka 1.8-1.9 GB instead of 0.8 GB. It was about 800 s before the flows of functions were computed once. The limit of 1.3 times is not met.

### B20. `(x) = v` is a parse error of tree-sitter-java 0.23.5

Programs: 212_parenthesized_assignment.

Where: The tree has `ERROR(inferred_parameters)`; this is the grammar, not our code. No other case file has a parse error.

Why it is left: Not our code: the grammar rejects the statement. A repair needs a change of tree-sitter-java or a rewrite of the source before parsing.

### B27. Calls inside a string template are not calls (preview syntax)

Programs: 239_string_template, 240_string_template_multiline.

Where: `javafacts.py` `walk` lines 338-340 returns on `string_literal`.

Why it is left: String templates were a preview syntax and were removed in Java 23.

### B28. Annotation values are not data

Programs: 227_annotation_value, 228_annotation_pair_and_array, 229_annotation_default.

Where: `javafacts.members` has no branch for `annotation_type_element_declaration`; nothing links `getAnnotation(X.class).value()` to annotation arguments or defaults.

Why it is left: An annotation value is read only by reflection. A rule needs a link from `getAnnotation(X.class).name()` to the arguments of every annotation `X`; not done.

## Corrected errors

Line numbers in "Where" are of commit `a9cd958`.

### B1. Pattern bindings are not variables

Corrected in `b75ba7e`. Programs: 118_instanceof_binding_field, 119_instanceof_binding_call, 120_instanceof_flow_scope, 121_binding_hides_field, 123_record_pattern_nested, 124_record_pattern_var, 125_case_type_pattern, 126_case_record_pattern, 237_unnamed_pattern.

Where: `flowfacts.py` `Method.visit` (300-392) has no branch for `instanceof` with a name, `type_pattern`, `record_pattern_component`; `uses` (236-237) keeps only the left side. Only `javafacts.walk` (240-241) declares the `instanceof` name.

Was: `b.value` is read as field `value` of a field `b` of this class, so the write is lost; a call on `b` goes to every method with the name; a binding that hides a field reads the field. Should declare the binding with its type and define it from the matched value.

### B2. Value of a switch expression is computed after the scope of its arms is gone

Corrected in `46ac8ce`. Programs: 249_switch_yield_filled_local, 125_case_type_pattern.

Where: `flowfacts.py` `loop` line 434 `self.scope = outer`; `visit` calls `uses(v)` for the whole switch later (line 322).

Was: Locals and bindings of an arm become fields of the class (`('f','?box','value')`). Should collect the value while the arm scope is alive.

### B3. A record pattern does not call the accessor

Corrected in `0f510cb`. Programs: 122_record_pattern_accessor.

Where: No call is created for `record_pattern` (`javafacts.walk`, `flowfacts.visit`).

Was: An overriding accessor has no caller. Should add a call to the accessor of every component.

### B4. Compact constructor has no parameters

Corrected in `d0dd124`. Programs: 137_record_compact_validation, 136_record_compact_constructor.

Where: `javafacts.py` line 447 `parameters(m)` returns `[]` for `compact_constructor_declaration` (413-424); `flowgraph.takes` then rejects it for `new R(x)`.

Was: The constructor is never a target. Should take the parameters of the record header (`flowfacts` line 80 already does).

### B5. Implicit record accessor and implicit field assignment are not modelled

Corrected in `b9ab3be`. Programs: 136_record_compact_constructor, 139_record_second_constructor.

Where: `javafacts.declare_type` (492-494) adds the components as fields only: no accessor method, no field write at the end of a compact or canonical constructor.

Was: `r.size()` reads only the constructor arguments, so a component changed in a compact constructor or given by `this(...)` is lost. Should read the field, and the constructor should write it.

### B6. Case labels and guards are not conditions of the arm

Corrected in `c1aa94d`. Programs: 132_case_label_constant, 242_case_guard_statement.

Where: `flowfacts.py` `loop` 419-426: the condition is `uses(head)` only, also for switch.

Was: A constant in `case X:` of a switch statement and a `when` guard are lost. Should add labels and guards to the condition (of their own arm and the later ones).

### B7. A `break` does not control the code above it in the loop

Corrected in `9ad4529`. Programs: 144_break_after_log.

Where: `flowfacts.py` `loop` 419-435 and `sequence` 402-411: the leave condition is added only to later statements and to the code after the loop.

Was: `while (true) { log(); if (c) break; }`: the log does not depend on `c`. Should add the break conditions to the condition of the loop body.

### B8. `&&`, `||` and `?:` give no condition to the operand they can skip

Corrected in `29ec9ab`. Programs: 202_ternary_side_effect, 203_and_side_effect, 204_or_side_effect.

Where: `flowfacts.py` `visit` falls to the generic walk (387-392).

Was: A side effect in the right operand or in a branch does not depend on the left operand. Should add it as a condition.

### B9. `assert` is neither a condition nor a throw

Corrected in `a996199`. Programs: 165_assert_condition, 166_assert_message.

Where: `flowfacts.py` lines 366-367 record only `throw_statement`.

Was: The assert expression does not reach `catch` or the code after. Should record a conditional throw. Matters only with `-ea` (Surefire enables it).

### B10. Multi-catch takes the first type

Corrected in `1098fe7`. Programs: 160_multi_catch.

Where: `flowfacts.py` lines 462-463 `ty[0].named_children[0]`.

Was: `e` gets the type of the first alternative, so overrides of the other types are lost. Should use all alternatives.

### B11. A lambda that is not an argument has no parameter values

Corrected in `58cc07c`. Programs: 178_lambda_in_local, 179_lambda_in_field_argument.

Where: `flowfacts.py` `visit` 372-383 declares the parameters without definitions (`call` 489-495 defines them only for arguments); nothing links `f.accept(x)` to the lambda.

Was: Values given at the later call are lost.

### B12. A method reference passes no values to the parameters of its target

Corrected in `87150f3`. Programs: 180_method_ref_static, 181_method_ref_bound, 183_method_ref_constructor.

Where: `flowfacts.py` `call` 482-486: the reference is a call without arguments; the later `accept`/`apply`/`forEach` is not connected to the target.

Was: Arguments of the interface call or elements of the receiver should reach the parameters.

### B13. `Interface.super::m` has no target

Corrected in `9049742`. Programs: 247_method_ref_super_interface.

Where: The grammar gives `scoped_type_identifier(Greeting, super)`; `flowfacts.recv` returns `'!'` (line 189).

Was: Should resolve to the method of that interface.

### B14. `Interface.super.m()` is treated as a virtual call

Corrected in `9049742`. Programs: 214_interface_super_call.

Where: `flowfacts.py` `call` takes the identifier as the object (477, 521); the `super` child is ignored.

Was: All overrides become targets (takes a foreign method). Should be a non-virtual call to the interface method.

### B15. `close()` of try-with-resources is not a call

Corrected in `b17859b`. Programs: 241_try_close_runs.

Where: `flowfacts.py` `attempt` 440-450; `flowgraph` has no implicit call to `close`.

Was: Code in `close()` has no caller. 157-159 pass only because the field written in `close()` is found without a call.

### B16. Static and interface initializers have no caller

Corrected in `0492acb`. Programs: 244_interface_field_trigger, 245_static_block_trigger.

Where: `flowgraph.py` 164-176 makes implicit edges only for constructors, nothing calls `<clinit>` on the first use of a class. `javafacts.py` 457 `st = flags_of(m) & F_STATIC` makes an interface constant an instance `<init>`.

Was: Why the initializer ran is lost. Should add an edge from the first static use and mark interface constants static. 57, 173 pass only through the field write.

### B17. An inherited library method called on `this` changes nothing

Corrected in `3585f22`. Programs: 246_inherited_library_call_in_constructor, 172_anonymous_initializer_block.

Where: `flowgraph.py` `index` line 1251 requires `c.root`; `add(x)` without a receiver has none.

Was: `new ArrayList<>(){{ add(x()); }}` and `class Names extends ArrayList` lose `x`. Should treat it as a change of the object.

### B18. `var` with an anonymous class becomes the base type

Corrected in `81864da`. Programs: 209_var_anonymous_member.

Where: `flowfacts.py` lines 324-325 replace `var` with the type of the creation.

Was: Fields of the anonymous class are not found. Should keep the class of the creation.

### B19. A comment inside parentheses hides the object

Corrected in `ac95359`. Programs: 211_comment_in_parentheses.

Where: `flowfacts.py` `root` line 258 `n.named_children[0]` is the comment; the same form is at line 288 and `javafacts.receiver` 159.

Was: Should skip comments, as `recv` line 157 does.

### B21. Type of `c ? a : b` is the type of `a`

Corrected in `7732121`. Programs: 199_ternary_receiver.

Where: `flowfacts.py` `recv` 169-171.

Was: `(c ? new Fast() : new Slow()).work()` loses `Slow.work`. Should be unknown or the common supertype.

### B22. `var` from a ternary or switch expression has no type

Corrected in `8b6beb0`. Programs: 243_var_switch_many_types.

Where: `flowgraph.py` `find_type` takes a definition only when `len(d.atoms) == 1` (line 1131); then `find` line 276 allows at most 6 methods with the name.

Was: With 7 or more implementations the call has no target (200 and 201 pass only because there are two).

### B23. Generic method: the first argument gives the type variable

Corrected in `51fef6f`. Programs: 195_generic_method_two_types.

Where: `flowgraph.py` `inferred` (from line 1158) returns the first argument type.

Was: `pick(new Circle(), new Square())` is `Circle`. Should be the common supertype.

### B24. Explicit type argument of a call is ignored

Corrected in `24e7435`. Programs: 196_generic_method_type_witness.

Where: `type_arguments` of `method_invocation` is read by nobody (`flowfacts.call`, `flowgraph.result`).

Was: `Main.<Item>first(x).label()` goes to every `label`.

### B25. Type of a shift is the wider operand

Corrected in `d6f0b4b`. Programs: 219_shift_type.

Where: `flowfacts.py` `recv` 176-182.

Was: `int << long` is `int` in Java; the wrong overload is taken.

### B26. A field imported by `import static` is not found

Corrected in `611a5a0`. Programs: 235_static_import_on_demand.

Where: `flowgraph.py` `find_place` (from line 958) does not look at static imports (`find_type` does).

Was: Reads of the field lose its writes.

### B29. An alias taken with a variable index is lost

Corrected in `ef5ff9d`. Programs: 153_array_row_alias.

Where: `flowgraph.py` `holders` line 1284 follows a definition only when `len(d.atoms) == 1`.

Was: `int[] row = grid[i]; row[0] = x;` has two atoms (`grid`, `i`), so the write does not reach `grid`. Should follow the object and ignore the index.
