"""Local syntax records. Offsets are zero-based, end-exclusive. Rows are one-based."""

from functools import lru_cache

from tree_sitter import Language, Parser
import tree_sitter_c
import tree_sitter_cpp

SCOPES = {"compound_statement", "for_statement", "for_range_loop", "if_statement",
          "while_statement", "switch_statement", "catch_clause", "namespace_definition"}
CLASSES = {"class_specifier", "struct_specifier", "union_specifier"}
DECLS = {"declaration", "field_declaration", "parameter_declaration",
         "optional_parameter_declaration", "variadic_parameter_declaration", "for_range_loop"}
NAMES = {"identifier", "field_identifier", "type_identifier", "operator_name",
         "destructor_name", "operator_cast"}
EXPORTED = {"function", "prototype", "global", "field"}
ACCESS = {"call", "read", "write", "update"}


@lru_cache(maxsize=2)
def parser(lang):
    module = {"cpp": tree_sitter_cpp, "c": tree_sitter_c}[lang]
    return Parser(Language(module.language()))


def field(node, name):
    return node.child_by_field_name(name)


def terminal(node):
    """Descend only the naming chain, never argument or initializer expressions."""
    callable_decl = False
    while node is not None and node.type not in NAMES:
        kind = node.type
        if kind in {"qualified_identifier", "template_function", "template_method"}:
            node = field(node, "name")
        elif kind == "field_expression":
            node = field(node, "field")
        elif kind == "parenthesized_declarator":
            node = next(iter(node.named_children), None)
            if node and node.type in {"pointer_declarator", "reference_declarator"}:
                callable_decl = False
        elif kind == "reference_declarator":
            node = next(iter(node.named_children), None)
        elif kind == "parenthesized_expression":
            node = next(iter(node.named_children), None)
        else:
            callable_decl |= kind == "function_declarator"
            node = field(node, "declarator")
    return node, callable_decl


def analyze(raw, lang):
    root = parser(lang).parse(raw).root_node
    nodes = []
    skip = set()
    roles = {}
    owners = {}
    diagnostics = [0, 0]

    def emit(kind, parent, site, name=None, static=False):
        text = raw[name.start_byte:name.end_byte].decode("utf-8", "surrogateescape") if name else ""
        qualified = bool(kind in ACCESS and name and (
            name.type == "field_identifier" or name.parent.type == "qualified_identifier"))
        i = len(nodes)
        nodes.append([kind, parent, site.start_byte, site.end_byte, site.start_point.row + 1,
                      site.end_point.row + 1, text, int(static), int(qualified)])
        return i

    def storage(n):
        return any(x.type == "storage_class_specifier" and x.text == b"static" for x in n.named_children)

    def label(expr, role):
        if expr is None:
            emit("indirect_" + role, scope, n)
            return
        target, _ = terminal(expr)
        if target is not None:
            roles[target.id] = role
        else:
            emit("indirect_" + role, scope, expr)

    work = [(root, -1, False)]
    while work:
        n, scope, inside = work.pop()
        kind = n.type
        if n.id in owners:
            scope = owners.pop(n.id)
        if n.is_error or n.is_missing:
            diagnostics[int(n.is_missing)] += 1
            emit("missing" if n.is_missing else "error", scope, n)
        elif n.has_error and not any(child.has_error for child in n.children):
            # Some preprocessor nodes expose a diagnostic with no visible ERROR child.
            diagnostics[0] += 1
            emit("residual", scope, n)
        if kind == "translation_unit" or kind in SCOPES:
            scope = emit("unit" if kind == "translation_unit" else "scope", scope, n)
        if kind in CLASSES and field(n, "body") is not None:
            name = field(n, "name")
            scope = emit("class", scope, n, name)
            inside = False
        elif kind in {"function_definition", "lambda_expression"}:
            name, _ = terminal(field(n, "declarator"))
            if name:
                skip.add(name.id)
            scope = emit("function" if kind == "function_definition" else "lambda",
                         scope, n, name, storage(n))
            inside = True
        elif kind in DECLS:
            static = storage(n)
            param = "parameter" in kind
            declarators = n.children_by_field_name("declarator")
            if param and not declarators:
                emit("parameter", scope, n)
            defaults = set()
            if kind == "field_declaration":
                last = None
                for pos, part in enumerate(n.children):
                    what = n.field_name_for_child(pos)
                    if what == "declarator":
                        last = part.id
                    if what == "default_value" and last is not None:
                        defaults.add(last)
            for decl in declarators:
                name, fn = terminal(decl)
                if name is None:
                    emit("unknown_decl", scope, decl)
                    continue
                skip.add(name.id)
                if param:
                    tag = "parameter"
                elif fn:
                    tag = "prototype"
                elif kind == "field_declaration":
                    tag = "field"
                else:
                    tag = "local" if inside else "global"
                idx = emit(tag, scope, decl, name, static)
                if tag == "prototype":
                    owners[decl.id] = idx
                elif decl.type == "init_declarator" or decl.id in defaults:
                    emit("init", idx, name, name)
        elif kind == "call_expression":
            label(field(n, "function"), "call")
        elif kind == "assignment_expression":
            op = field(n, "operator")
            label(field(n, "left"), "write" if op and op.type == "=" else "update")
        elif kind == "update_expression":
            label(field(n, "argument"), "update")
        elif kind in {"identifier", "field_identifier", "operator_name", "destructor_name"}:
            if n.id not in skip:
                emit(roles.pop(n.id, "read"), scope, n, n)
        # Missing punctuation is often an anonymous token.
        children = n.children if n.has_error else n.named_children
        work.extend((c, scope, inside) for c in reversed(children) if c.is_named or c.has_error or c.is_missing)
    assert bool(sum(diagnostics)) == root.has_error
    return nodes
