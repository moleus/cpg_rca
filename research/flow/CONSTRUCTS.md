# Java constructs and the graph

Every named node kind of tree-sitter-java 0.23.5 (142 kinds): what it means for data flow, conditions or calls, which program in `cases/` checks it, and whether the graph passes. State of commit `a9cd958` of the graph code; line numbers below are of that commit.

A program passes when every `CAUSE` method is in the slice of the `LOG` line and no `NOT` method is. `cases/run_cases.py` proves the marks by execution (all 249 programs, Java 21 with preview features). `check_cases.py` checks the graph: causes 304, lost 47, of them reached as a forgotten update 16; unrelated 275, taken by mistake 16. The programs 118-249 are new; 82 of 132 pass, 50 fail.

A pass means this one program passes. Several passes are by another route than the construct (a field write found without the call); such places are named in the list of errors. Probe patches were temporary copies used to prove a cause; they are not committed and are not proposed fixes.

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
| `array_access` | element of an array | 13 152 153 156 | FAIL B29 (153) |
| `array_creation_expression` | new array; the size is data | 155 152 | pass |
| `array_initializer` | elements of an array | 154 156 | pass |
| `array_type` | type of an array | 13 167 | pass |
| `assert_statement` | conditional throw when assertions are on | 165 166 | FAIL B9 (165 166) |
| `assignment_expression` | definition of a variable, field or element; also compound | 147 151 223 224 | pass |
| `asterisk` | which class or member a name means | 83 235 | FAIL B26 (235) |
| `binary_expression` | value from two operands; `&&`/`\|\|` skip the right one | 203 204 219 | FAIL B8, B25 (203 204 219) |
| `binary_integer_literal` | constant; type chooses the overload | 215 | pass |
| `block` | container; order of statements | 1 | pass |
| `block_comment` | no meaning; must not disturb anything | 95 211 | FAIL B19 (211) |
| `boolean_type` | primitive types: overload choice; no flow | 218 | pass |
| `break_statement` | leaves a loop or block, decides what still runs | 141 143 144 | FAIL B7 (144) |
| `cast_expression` | type of a value: dispatch and overload | 221 222 | pass |
| `catch_clause` | receives the exception | 35 238 | pass |
| `catch_formal_parameter` | receives the exception | 35 238 | pass |
| `catch_type` | type of the caught value; multi-catch | 160 | FAIL B10 (160) |
| `character_literal` | constant; type chooses the overload | 218 | pass |
| `class_body` | members, dispatch | 17 171 | pass |
| `class_declaration` | members, dispatch | 17 171 | pass |
| `class_literal` | names a class: reflection, generic result type | 92 197 | pass |
| `compact_constructor_declaration` | changes or checks record components | 136 137 | FAIL B4, B5 (136 137) |
| `constant_declaration` | constant of an interface or annotation | 173 230 244 | FAIL B16 (244) |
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
| `explicit_constructor_invocation` | call of another constructor | 75 207 139 | FAIL B5 (139) |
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
| `generic_type` | element and result types | 19 198 196 | FAIL B24 (196) |
| `guard` | `when`: extra condition of an arm | 127 242 | FAIL B6 (242) |
| `hex_floating_point_literal` | constant; type chooses the overload | 217 | pass |
| `hex_integer_literal` | constant; type chooses the overload | 215 216 | pass |
| `identifier` | name: local, field or type | 1 121 235 | FAIL B1, B26 (121 235) |
| `if_statement` | control dependence | 32 33 | pass |
| `import_declaration` | which class or member a name means | 72 83 235 | FAIL B26 (235) |
| `inferred_parameters` | parameters of a lambda without types | 189 | pass |
| `instanceof_expression` | condition; may declare a variable | 67 118 119 120 121 | FAIL B1 (118 119 120 121) |
| `integral_type` | primitive types: overload choice; no flow | 216 217 218 | pass |
| `interface_body` | dispatch, default methods, constants | 56 173 192 | pass |
| `interface_declaration` | dispatch, default methods, constants | 56 173 192 | pass |
| `labeled_statement` | target of `break`/`continue` | 141 142 143 | pass |
| `lambda_expression` | code that runs later; parameters get values | 23 177 178 179 187 188 189 222 | FAIL B11 (178 179) |
| `line_comment` | no meaning; must not disturb anything | 95 211 | FAIL B19 (211) |
| `local_variable_declaration` | definition | 20 110 200 | pass |
| `marker_annotation` | no value; used by libraries (`@Override` also marks overrides for the graph) | 39 | pass |
| `method_declaration` | unit of the graph | 6 5 207 | pass |
| `method_invocation` | call | 6 206 214 | FAIL B14 (214) |
| `method_reference` | call of the referenced method later | 180 181 182 183 184 185 186 247 | FAIL B12, B13 (180 181 183 247) |
| `modifiers` | static, abstract, synchronized: dispatch and initialization | 106 245 | FAIL B16 (245) |
| `module_body` | no flow inside code: `module-info.java` is excluded by `snapshot.production`. Only `provides ... with` creates classes (ServiceLoader); NOT tested | - | not tested |
| `module_declaration` | no flow inside code: `module-info.java` is excluded by `snapshot.production`. Only `provides ... with` creates classes (ServiceLoader); NOT tested | - | not tested |
| `multiline_string_fragment` | text block content | 135 | pass |
| `null_literal` | constant; type chooses the overload | 218 134 | pass |
| `object_creation_expression` | creation and constructor call | 5 183 | FAIL B12 (183) |
| `octal_integer_literal` | constant; type chooses the overload | 215 | pass |
| `opens_module_directive` | no flow inside code: `module-info.java` is excluded by `snapshot.production`. Only `provides ... with` creates classes (ServiceLoader); NOT tested | - | not tested |
| `package_declaration` | which class a name means | 72 235 | FAIL B26 (235) |
| `parenthesized_expression` | no meaning of its own, must be transparent | 211 212 | FAIL B19, B20 (211 212) |
| `pattern` | wrapper of a pattern in `case` | 125 126 | FAIL B1, B2 (125 126) |
| `permits` | list of allowed subtypes; no flow of its own, dispatch comes from `implements` | 140 | pass |
| `program` | container; order of statements | 1 | pass |
| `provides_module_directive` | no flow inside code: `module-info.java` is excluded by `snapshot.production`. Only `provides ... with` creates classes (ServiceLoader); NOT tested | - | not tested |
| `receiver_parameter` | written `this`; must not shift the arguments | 208 | pass |
| `record_declaration` | implicit fields, constructor, accessors | 28 138 139 190 210 | FAIL B5 (139) |
| `record_pattern` | takes a record apart through its accessors and declares variables | 122 123 124 126 | FAIL B1, B3 (122 123 124 126) |
| `record_pattern_body` | takes a record apart through its accessors and declares variables | 122 123 124 126 | FAIL B1, B3 (122 123 124 126) |
| `record_pattern_component` | takes a record apart through its accessors and declares variables | 122 123 124 126 | FAIL B1, B3 (122 123 124 126) |
| `requires_modifier` | no flow inside code: `module-info.java` is excluded by `snapshot.production`. Only `provides ... with` creates classes (ServiceLoader); NOT tested | - | not tested |
| `requires_module_directive` | no flow inside code: `module-info.java` is excluded by `snapshot.production`. Only `provides ... with` creates classes (ServiceLoader); NOT tested | - | not tested |
| `resource` | declares or names a resource; `close()` is called implicitly | 157 158 159 241 | FAIL B15 (241) |
| `resource_specification` | declares or names a resource; `close()` is called implicitly | 157 158 159 241 | FAIL B15 (241) |
| `return_statement` | value of the method; control | 6 162 | pass |
| `scoped_identifier` | which class or member a name means | 72 235 | FAIL B26 (235) |
| `scoped_type_identifier` | qualified type name | 234 | pass |
| `spread_parameter` | varargs: many arguments go to one array; overload choice | 167 168 | pass |
| `static_initializer` | runs on the first use of the class | 57 245 | FAIL B16 (245) |
| `string_fragment` | part of a string literal, no flow of its own | 135 | pass |
| `string_interpolation` | string template: code inside a literal (preview in 21) | 239 240 | FAIL B27 (239 240) |
| `string_literal` | constant; class or method name for reflection; overload | 116 218 135 | pass |
| `super` | parent member, not virtual | 75 185 213 214 | FAIL B14 (214) |
| `super_interfaces` | inheritance, needed for dispatch | 17 106 | pass |
| `superclass` | inheritance, needed for dispatch | 16 17 106 | pass |
| `switch_block` | body of a switch | 128 131 | pass |
| `switch_block_statement_group` | old form with fall through | 131 130 132 | FAIL B6 (132) |
| `switch_expression` | selector chooses the arm; value of the arm (also the switch statement) | 29 128 129 201 | extra method only (29), older case |
| `switch_label` | what selects the arm: constants, patterns, default | 132 133 134 175 | FAIL B6 (132) |
| `switch_rule` | arrow arm | 128 129 134 | pass |
| `synchronized_statement` | block with a lock; flow as usual | 164 | pass |
| `template_expression` | string template: code inside a literal (preview in 21) | 239 240 | FAIL B27 (239 240) |
| `ternary_expression` | condition chooses the value and what runs | 199 200 202 205 | FAIL B8, B21 (199 202) |
| `this` | the object itself | 194 207 186 | pass |
| `throw_statement` | exception value and control | 34 35 236 | pass |
| `throws` | compile-time check only; the flow goes through `throw` and `catch` | 236 | pass |
| `true` | constant; type chooses the overload | 218 | pass |
| `try_statement` | exceptional flow | 35 161 | pass |
| `try_with_resources_statement` | declares or names a resource; `close()` is called implicitly | 157 158 159 241 | FAIL B15 (241) |
| `type_arguments` | element and result types | 19 198 196 | FAIL B24 (196) |
| `type_bound` | type variables and bounds: dispatch | 86 233 248 | pass |
| `type_identifier` | type name: dispatch | 17 | pass |
| `type_list` | inheritance, needed for dispatch | 17 106 | pass |
| `type_parameter` | type variables and bounds: dispatch | 86 233 248 | pass |
| `type_parameters` | type variables and bounds: dispatch | 86 233 248 | pass |
| `type_pattern` | test of a type that declares a variable | 125 127 | FAIL B1, B2 (125) |
| `unary_expression` | value from one operand | 220 | pass |
| `underscore_pattern` | ignored component (preview in 21) | 237 238 | FAIL B1 (237) |
| `update_expression` | `++`/`--`: read and write | 148 149 | pass |
| `uses_module_directive` | no flow inside code: `module-info.java` is excluded by `snapshot.production`. Only `provides ... with` creates classes (ServiceLoader); NOT tested | - | not tested |
| `variable_declarator` | definition | 20 110 200 | pass |
| `void_type` | primitive types: overload choice; no flow | 216 217 218 | pass |
| `while_statement` | control dependence | 62 144 223 | FAIL B7 (144) |
| `wildcard` | bound of an element type | 232 | pass |
| `yield_statement` | value of a switch arm | 129 130 249 | FAIL B2 (249) |

## Errors of the graph

### B1. Pattern bindings are not variables

Programs: 118_instanceof_binding_field, 119_instanceof_binding_call, 120_instanceof_flow_scope, 121_binding_hides_field, 123_record_pattern_nested, 124_record_pattern_var, 125_case_type_pattern, 126_case_record_pattern, 237_unnamed_pattern.

Where: `flowfacts.py` `Method.visit` (300-392) has no branch for `instanceof` with a name, `type_pattern`, `record_pattern_component`; `uses` (236-237) keeps only the left side. Only `javafacts.walk` (240-241) declares the `instanceof` name.

Effect and need: `b.value` is read as field `value` of a field `b` of this class, so the write is lost; a call on `b` goes to every method with the name; a binding that hides a field reads the field. Should declare the binding with its type and define it from the matched value.

Checked: Probe patch that declares the three forms: 118-121, 123, 126, 237 pass. 124 also needs the component type from the record; 125 also needs B2.

### B2. Value of a switch expression is computed after the scope of its arms is gone

Programs: 249_switch_yield_filled_local, 125_case_type_pattern.

Where: `flowfacts.py` `loop` line 434 `self.scope = outer`; `visit` calls `uses(v)` for the whole switch later (line 322).

Effect and need: Locals and bindings of an arm become fields of the class (`('f','?box','value')`). Should collect the value while the arm scope is alive.

Checked: Facts of 249 and 125 show the field atom; 249 passes when the local is declared outside the switch.

### B3. A record pattern does not call the accessor

Programs: 122_record_pattern_accessor.

Where: No call is created for `record_pattern` (`javafacts.walk`, `flowfacts.visit`).

Effect and need: An overriding accessor has no caller. Should add a call to the accessor of every component.

Checked: 122 passes when the accessor is also called in the source.

### B4. Compact constructor has no parameters

Programs: 137_record_compact_validation, 136_record_compact_constructor.

Where: `javafacts.py` line 447 `parameters(m)` returns `[]` for `compact_constructor_declaration` (413-424); `flowgraph.takes` then rejects it for `new R(x)`.

Effect and need: The constructor is never a target. Should take the parameters of the record header (`flowfacts` line 80 already does).

Checked: Probe patch: 137 passes.

### B5. Implicit record accessor and implicit field assignment are not modelled

Programs: 136_record_compact_constructor, 139_record_second_constructor.

Where: `javafacts.declare_type` (492-494) adds the components as fields only: no accessor method, no field write at the end of a compact or canonical constructor.

Effect and need: `r.size()` reads only the constructor arguments, so a component changed in a compact constructor or given by `this(...)` is lost. Should read the field, and the constructor should write it.

Checked: 136 passes with B4 patch + field write + explicit accessor; 139 passes with explicit canonical constructor and accessor (not with either one alone).

### B6. Case labels and guards are not conditions of the arm

Programs: 132_case_label_constant, 242_case_guard_statement.

Where: `flowfacts.py` `loop` 419-426: the condition is `uses(head)` only, also for switch.

Effect and need: A constant in `case X:` of a switch statement and a `when` guard are lost. Should add labels and guards to the condition (of their own arm and the later ones).

Checked: Probe patch that adds label uses: 132 and 242 pass. (133 and 127 pass now only because the value of a switch expression includes its labels.)

### B7. A `break` does not control the code above it in the loop

Programs: 144_break_after_log.

Where: `flowfacts.py` `loop` 419-435 and `sequence` 402-411: the leave condition is added only to later statements and to the code after the loop.

Effect and need: `while (true) { log(); if (c) break; }`: the log does not depend on `c`. Should add the break conditions to the condition of the loop body.

Checked: 144 passes when the same loop is written as do-while.

### B8. `&&`, `||` and `?:` give no condition to the operand they can skip

Programs: 202_ternary_side_effect, 203_and_side_effect, 204_or_side_effect.

Where: `flowfacts.py` `visit` falls to the generic walk (387-392).

Effect and need: A side effect in the right operand or in a branch does not depend on the left operand. Should add it as a condition.

Checked: Probe patch: all three pass.

### B9. `assert` is neither a condition nor a throw

Programs: 165_assert_condition, 166_assert_message.

Where: `flowfacts.py` lines 366-367 record only `throw_statement`.

Effect and need: The assert expression does not reach `catch` or the code after. Should record a conditional throw. Matters only with `-ea` (Surefire enables it).

Checked: Probe patch: both pass.

### B10. Multi-catch takes the first type

Programs: 160_multi_catch.

Where: `flowfacts.py` lines 462-463 `ty[0].named_children[0]`.

Effect and need: `e` gets the type of the first alternative, so overrides of the other types are lost. Should use all alternatives.

Checked: 160 passes with `catch (Failure e)`.

### B11. A lambda that is not an argument has no parameter values

Programs: 178_lambda_in_local, 179_lambda_in_field_argument.

Where: `flowfacts.py` `visit` 372-383 declares the parameters without definitions (`call` 489-495 defines them only for arguments); nothing links `f.accept(x)` to the lambda.

Effect and need: Values given at the later call are lost.

Checked: 178 passes when the lambda is passed as an argument together with the value.

### B12. A method reference passes no values to the parameters of its target

Programs: 180_method_ref_static, 181_method_ref_bound, 183_method_ref_constructor.

Where: `flowfacts.py` `call` 482-486: the reference is a call without arguments; the later `accept`/`apply`/`forEach` is not connected to the target.

Effect and need: Arguments of the interface call or elements of the receiver should reach the parameters.

Checked: Facts: the only caller of the target is the reference, with `args=[]`.

### B13. `Interface.super::m` has no target

Programs: 247_method_ref_super_interface.

Where: The grammar gives `scoped_type_identifier(Greeting, super)`; `flowfacts.recv` returns `'!'` (line 189).

Effect and need: Should resolve to the method of that interface.

Checked: Facts: `<ref> where='!'`, targets `[]`.

### B14. `Interface.super.m()` is treated as a virtual call

Programs: 214_interface_super_call.

Where: `flowfacts.py` `call` takes the identifier as the object (477, 521); the `super` child is ignored.

Effect and need: All overrides become targets (takes a foreign method). Should be a non-virtual call to the interface method.

Checked: Targets of the call in `Both.hello` contain `Third.hello`.

### B15. `close()` of try-with-resources is not a call

Programs: 241_try_close_runs.

Where: `flowfacts.py` `attempt` 440-450; `flowgraph` has no implicit call to `close`.

Effect and need: Code in `close()` has no caller. 157-159 pass only because the field written in `close()` is found without a call.

Checked: 241 passes with an explicit `door.close()`.

### B16. Static and interface initializers have no caller

Programs: 244_interface_field_trigger, 245_static_block_trigger.

Where: `flowgraph.py` 164-176 makes implicit edges only for constructors, nothing calls `<clinit>` on the first use of a class. `javafacts.py` 457 `st = flags_of(m) & F_STATIC` makes an interface constant an instance `<init>`.

Effect and need: Why the initializer ran is lost. Should add an edge from the first static use and mark interface constants static. 57, 173 pass only through the field write.

Checked: 245 passes when the block is an explicit static method.

### B17. An inherited library method called on `this` changes nothing

Programs: 246_inherited_library_call_in_constructor, 172_anonymous_initializer_block.

Where: `flowgraph.py` `index` line 1251 requires `c.root`; `add(x)` without a receiver has none.

Effect and need: `new ArrayList<>(){{ add(x()); }}` and `class Names extends ArrayList` lose `x`. Should treat it as a change of the object.

Checked: 246 passes when `add` is called on the variable.

### B18. `var` with an anonymous class becomes the base type

Programs: 209_var_anonymous_member.

Where: `flowfacts.py` lines 324-325 replace `var` with the type of the creation.

Effect and need: Fields of the anonymous class are not found. Should keep the class of the creation.

Checked: Probe patch: passes.

### B19. A comment inside parentheses hides the object

Programs: 211_comment_in_parentheses.

Where: `flowfacts.py` `root` line 258 `n.named_children[0]` is the comment; the same form is at line 288 and `javafacts.receiver` 159.

Effect and need: Should skip comments, as `recv` line 157 does.

Checked: Probe patch: passes.

### B20. `(x) = v` is a parse error of tree-sitter-java 0.23.5

Programs: 212_parenthesized_assignment.

Where: The tree has `ERROR(inferred_parameters)`; this is the grammar, not our code. No other case file has a parse error.

Effect and need: The assignment disappears. Rare in real code.

Checked: Parse tree printed.

### B21. Type of `c ? a : b` is the type of `a`

Programs: 199_ternary_receiver.

Where: `flowfacts.py` `recv` 169-171.

Effect and need: `(c ? new Fast() : new Slow()).work()` loses `Slow.work`. Should be unknown or the common supertype.

Checked: Probe patch (unknown): passes.

### B22. `var` from a ternary or switch expression has no type

Programs: 243_var_switch_many_types.

Where: `flowgraph.py` `find_type` takes a definition only when `len(d.atoms) == 1` (line 1131); then `find` line 276 allows at most 6 methods with the name.

Effect and need: With 7 or more implementations the call has no target (200 and 201 pass only because there are two).

Checked: Probe patch with limit 60: passes.

### B23. Generic method: the first argument gives the type variable

Programs: 195_generic_method_two_types.

Where: `flowgraph.py` `inferred` (from line 1158) returns the first argument type.

Effect and need: `pick(new Circle(), new Square())` is `Circle`. Should be the common supertype.

Checked: 195 passes with the arguments swapped.

### B24. Explicit type argument of a call is ignored

Programs: 196_generic_method_type_witness.

Where: `type_arguments` of `method_invocation` is read by nobody (`flowfacts.call`, `flowgraph.result`).

Effect and need: `Main.<Item>first(x).label()` goes to every `label`.

Checked: 196 passes when the result is written in an `Item` variable.

### B25. Type of a shift is the wider operand

Programs: 219_shift_type.

Where: `flowfacts.py` `recv` 176-182.

Effect and need: `int << long` is `int` in Java; the wrong overload is taken.

Checked: Probe patch: passes.

### B26. A field imported by `import static` is not found

Programs: 235_static_import_on_demand.

Where: `flowgraph.py` `find_place` (from line 958) does not look at static imports (`find_type` does).

Effect and need: Reads of the field lose its writes.

Checked: Probe patch: passes.

### B27. Calls inside a string template are not calls (preview syntax)

Programs: 239_string_template, 240_string_template_multiline.

Where: `javafacts.py` `walk` lines 338-340 returns on `string_literal`.

Effect and need: Should walk `string_interpolation`. String templates were removed in Java 23.

Checked: Probe patch: both pass.

### B28. Annotation values are not data

Programs: 227_annotation_value, 228_annotation_pair_and_array, 229_annotation_default.

Where: `javafacts.members` has no branch for `annotation_type_element_declaration`; nothing links `getAnnotation(X.class).value()` to annotation arguments or defaults.

Effect and need: A changed annotation value is lost.

Checked: Facts: the reflective call has no targets.

### B29. An alias taken with a variable index is lost

Programs: 153_array_row_alias.

Where: `flowgraph.py` `holders` line 1284 follows a definition only when `len(d.atoms) == 1`.

Effect and need: `int[] row = grid[i]; row[0] = x;` has two atoms (`grid`, `i`), so the write does not reach `grid`. Should follow the object and ignore the index.

Checked: Probe patch that follows every variable and field atom: passes.
