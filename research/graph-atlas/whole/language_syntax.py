"""Lossless topology for a single parse. Additional role tags are syntactic hints."""
from collections import Counter
from functools import lru_cache
import hashlib
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
import tempfile

from tree_sitter import Language, Parser

VERSIONS = {p.split("==")[0]: p.split("==")[1] for p in
            Path("whole/language-versions.txt").read_text().splitlines() if p}
GRAMMARS = {".go": "go", ".rs": "rust", ".m": "objc", ".mm": "objc cpp",
            ".scala": "scala", ".kt": "kotlin", ".kts": "kotlin", ".groovy": "groovy",
            ".pl": "perl", ".rb": "ruby", ".py": "python", ".sh": "bash", ".sql": "sql",
            ".php": "php", ".js": "javascript", ".ts": "typescript"}
FUNCTION = set("""function_definition function_declaration method_definition method_declaration
function_item function_expression arrow_function lambda lambda_expression method singleton_method
subroutine_declaration_statement subroutine_declaration function_signature_item
anonymous_function anonymous_function_creation_expression closure_expression""".split())
TYPES = set("""class_specifier class_definition class_declaration class class_interface
class_implementation protocol_declaration interface_declaration enum_declaration struct_type
type_spec struct_specifier union_specifier struct_item enum_item trait_item impl_item
object_definition trait_definition type_alias""".split())
CALLS = set("""call call_expression method_invocation invocation_expression message_expression
function_call_expression method_call_expression scoped_call_expression function_call command
macro_invocation invocation member_call_expression subroutine_call_expression""".split())
PARAM = set("""parameter parameter_declaration optional_parameter_declaration
required_parameter optional_parameter simple_parameter variadic_parameter parameter_definition
self_parameter typed_parameter default_parameter parameter_assignment formal_parameter""".split())
DECL = set("""variable_declarator declaration var_spec const_spec let_declaration static_item
const_item property_declaration variable_declaration short_var_declaration
local_variable_declaration lexical_declaration field_declaration property_element
variable_declaration_statement variable_assignment""".split())
ASSIGN = set("""assignment assignment_statement assignment_expression augmented_assignment
compound_assignment_expr compound_assignment_expression short_var_declaration
variable_assignment update_expression inc_statement dec_statement""".split())
NAMES = set("""identifier field_identifier simple_identifier variable_name variable
name instance_variable class_variable constant property_identifier shorthand_property_identifier
shorthand_field_identifier scoped_identifier bareword command_name""".split())
FIELDS = {"field_declaration", "property_element", "property_declaration"}
COUNTS = """nodes contains error missing diagnostics functions types call_sites parameters
locals globals fields static assignments names reads writes calls unresolved_names
single_name ambiguous_name links""".split()


@lru_cache(maxsize=None)
def parser(lang):
    mod = lang
    project = "tree-sitter-" + mod
    assert version("tree-sitter") == VERSIONS["tree-sitter"]
    assert version(project) == VERSIONS[project]
    package = import_module("tree_sitter_" + mod)
    api = "language_" + mod if mod in ("php", "typescript") else "language"
    return Parser(Language(getattr(package, api)()))


def position(parent, field, carry):
    """Propagate only through transparent wrappers or the selected member."""
    if parent == "short_var_declaration" and field == "left":
        return "define"
    if parent in ("variable_assignment", "operator_assignment") and field in ("left", "name"):
        return "writes"
    if parent in ASSIGN and (field in ("left", "target", "argument", "variable", "name")
                             or parent in ("inc_statement", "dec_statement")):
        return "writes"
    if parent in CALLS and field in ("function", "name", "method", "callee"):
        return "calls"
    if parent in FUNCTION | TYPES | DECL | PARAM and field in ("name", "declarator", "pattern", "variable"):
        return "define"
    if parent in ("parameter", "parameters", "method_parameters", "variable_declaration") and not field:
        return "define"
    if parent in ("selector_expression", "field_expression", "attribute", "member_expression"):
        return carry if field in ("field", "attribute", "property") else ""
    if parent in ("expression_list", "pattern_list", "tuple_pattern", "parenthesized_expression",
                  "command_name", "variable_name", "scalar", "function_declarator"):
        return carry
    return ""


def walk(root, direct=False):
    cursor = root.walk()
    stack = []
    i = 0
    while True:
        n = cursor.node
        i += 1
        parent, scope, container, carry = stack[-1] if stack else (0, "", "", "")
        field = cursor.field_name or ""
        typ = n.type
        role = ""
        if typ in FUNCTION:
            role = scope = "functions"
        elif typ in TYPES:
            role = scope = "types"
        elif typ in CALLS:
            role = "call_sites"
        elif typ in PARAM:
            role = "parameters"
        elif typ in DECL:
            role = ("fields" if typ in FIELDS or scope == "types" else
                    "locals" if scope == "functions" else "globals")
        elif typ in ASSIGN:
            role = "assignments"
        elif typ == "static":
            role = "static"
        elif typ in NAMES and n.child_count == 0:
            if container in FUNCTION | TYPES and field in ("name", "declarator"):
                role = "define"
            elif container in DECL | PARAM and field in ("declarator", "name", "pattern", "variable"):
                role = "define"
            elif container in ASSIGN and field in ("left", "target", "argument", "variable", "name"):
                role = "writes"
            elif container in CALLS and field in ("function", "name", "method", "callee"):
                role = "calls"
            else:
                role = "reads"
        hint = ""
        if not direct:
            hint = position(container, field, carry)
            if not n.is_named and typ != "static":
                role = ""
            elif typ == "property_declaration" and scope == "functions":
                role = "locals"
            elif n.child_count == 0 and n.is_named and (
                typ in NAMES or typ == "varname" or (typ == "word" and hint == "calls")
                or (typ == "function" and hint == "calls")):
                role = hint or "reads"
        yield i, parent, n, field, role
        if cursor.goto_first_child():
            stack.append((i, scope, typ, hint))
            continue
        while not cursor.goto_next_sibling():
            if not cursor.goto_parent():
                return
            stack.pop()


def generate(root, raw, stream, direct=False):
    bindings = Counter()
    sites = []
    for i, parent, node, field, role in walk(root, direct):
        flags = int(node.is_named) + 2*node.is_error + 4*node.is_missing + 8*node.has_error
        a, b = node.start_byte, node.end_byte
        stream.write(f"N {i} {parent} {a} {b} {flags} {node.type.encode().hex()} {field or '-'} {role or '-'}\n".encode())
        if role in ("define", "writes", "reads", "calls"):
            name = hashlib.sha256(raw[a:b]).hexdigest()
            sites.append((i, role, name))
            if role == "define":
                bindings[name] += 1
    for i, role, name in sites:
        state = "unresolved_names" if not bindings[name] else (
            "single_name" if bindings[name] == 1 else "ambiguous_name")
        a, b = (name, i) if role == "reads" else (i, name)
        stream.write(f"E {role} {a} {b} {state}\n".encode())


def check(stream, root, raw, output=None):
    """Validate preorder containment, all ranges, name endpoint digests and record counts."""
    depth = []
    counts = Counter()
    expected = {}
    definitions = Counter()
    digest = hashlib.sha256()
    for line in stream:
        digest.update(line)
        if output is not None:
            output.write(line)
        if line.startswith(b"N "):
            _, i, parent, a, b, flags, typ, field, role = line.split()
            i, parent, a, b, flags = map(int, (i, parent, a, b, flags))
            role = role.decode()
            assert i == counts["nodes"] + 1 and 0 <= a <= b <= len(raw)
            if i == 1:
                assert parent == 0 and bool(flags & 8) == root.has_error
            else:
                while depth and depth[-1][0] != parent:
                    depth.pop()
                assert depth and depth[-1][1] <= a <= b <= depth[-1][2]
                counts["contains"] += 1
            depth.append((i, a, b))
            counts["nodes"] += 1
            counts["error"] += bool(flags & 2)
            counts["missing"] += bool(flags & 4)
            if role in ("reads", "writes", "calls", "define"):
                key = hashlib.sha256(raw[a:b]).hexdigest().encode()
                expected[i] = role, key
                if role == "define":
                    definitions[key] += 1
            if role != "-" and role != "define":
                counts[role] += 1
        else:
            marker, role, a, b, state = line.split()
            assert marker == b"E"
            i, name = (int(b), a) if role == b"reads" else (int(a), b)
            assert expected.pop(i) == (role.decode(), name)
            assert state == (b"unresolved_names" if not definitions[name] else
                             b"single_name" if definitions[name] == 1 else b"ambiguous_name")
            counts[state.decode()] += 1
            counts["links"] += 1
    assert not expected and counts["nodes"] == root.descendant_count == counts["contains"] + 1
    counts["diagnostics"] = int(root.has_error)
    counts["names"] = counts["links"]
    return {**{k: counts[k] for k in COUNTS}, "syntax": digest.hexdigest()}


def analyze(raw, lang, scratch, output=None, direct=False):
    root = parser(lang).parse(raw).root_node
    with tempfile.TemporaryFile(dir=scratch) as stream:
        generate(root, raw, stream, direct)
        stream.seek(0)
        return check(stream, root, raw, output)
