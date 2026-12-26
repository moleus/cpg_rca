"""Facts about one Java file, without any knowledge of the rest of the project.

parse(bytes) returns a tuple of plain Python values, so it can be marshalled and cached by blob hash:
  (package, imports, types, methods)
  imports: list of (name, is_static, is_wildcard)
  types:   list of (binary_name, kind, supers, start, end, fields{name: type}, outer_index)
  methods: list of M tuples, see the M_* indexes below.
Lines are 1-based. Type names are simple or dotted names as written, without generics.
"""

import re
import zlib

import tree_sitter_java
from tree_sitter import Language, Parser

LANG = Language(tree_sitter_java.language())
M_TYPE, M_NAME, M_PARAMS, M_RET, M_START, M_END, M_FLAGS, M_CALLS, M_READS, M_WRITES, M_LOGS, M_THROWS, M_TOKENS = range(13)
F_CTOR, F_STATIC, F_ABSTRACT, F_PUBLIC, F_CLINIT, F_NULLRET, F_TEST, F_CATCH, F_SYNC, F_FIELD, F_PRIVATE, F_PACKAGE, F_ANNOTATED, F_VARARGS = (1 << i for i in range(14))
VOCAB = 1 << 20
LEVELS = {"trace", "debug", "info", "warn", "warning", "error", "fatal", "severe", "fine", "finer", "finest", "log", "logp",
          "exception", "audit", "logInfo", "logWarn", "logError", "logDebug", "logTrace"}
LOGGER = re.compile(r"^(?i:(_|s_|m_)?(static)?(perf|audit|state|event|my|class|request|console)?_?)(LOG(GER|GING|S)?(?![A-Za-z])|[Ll]og(ger|ging|s)?(?![a-z]))\w*$")   # the word ends: login and Login are not loggers
WORD = re.compile(r"[A-Za-z][A-Za-z0-9]*")
CAMEL = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
TYPES = {"class_declaration": "class", "interface_declaration": "interface", "enum_declaration": "enum",
         "record_declaration": "record", "annotation_type_declaration": "annotation"}
STOP = set("the a an of to in is for and or be on by with not no this that it as at from was are if can will new null true "
           "false int long string void return get set java org apache com util".split())


def words(text):
    for w in WORD.findall(text):
        parts = [p.lower() for p in CAMEL.findall(w)]
        if len(parts) > 1:
            yield w.lower()
        yield from parts


def token(word):
    return zlib.crc32(word.encode()) & (VOCAB - 1)


def tokens(text):
    return [token(w) for w in words(text) if len(w) > 1 and w not in STOP]


def inner(node):
    """The first child that is code: a comment can stand before it."""
    return next(c for c in node.named_children if not c.type.endswith("comment"))


def base_type(node):
    """Name of a type node as written, generics and arrays removed."""
    if node is None:
        return ""
    t = node.type
    if t == "generic_type":
        return base_type(node.named_children[0]) if node.named_children else ""
    if t == "array_type":
        return base_type(node.child_by_field_name("element")) + "[]" * max(1, node.child_by_field_name("dimensions").text.count(b"["))
    if t == "annotated_type":
        return base_type(node.named_children[-1])
    if t == "scoped_type_identifier":
        return re.sub(r"<.*?>|\s|@\w+", "", node.text.decode("utf8", "replace"))
    return node.text.decode("utf8", "replace")


class _File:
    def __init__(self):
        self.package = ""
        self.imports = []
        self.types = []
        self.methods = []
        self.anon = {}         # node id of a call -> its index in the calls of its method
        self.logged = set()    # node ids of the calls that are both a log statement and a call without a receiver
        self.nodes = []        # per method: (declaration, body nodes, _Body)
        self.enclosing = {}    # index of a class declared inside a method -> index of that method
        self.class_of = {}     # node id of a class declaration or of a creation with a body -> index of the class


class _Body:
    __slots__ = ("calls", "reads", "writes", "logs", "throws", "words", "locals", "flags", "slot")

    def __init__(self):
        self.calls, self.reads, self.writes, self.logs, self.throws = [], [], [], [], []
        self.words, self.locals, self.flags = set(), {}, 0


def _text(node):
    return node.text.decode("utf8", "replace")


def literal_parts(node, out):
    """Flatten a string expression into literal text and None for each dynamic part."""
    t = node.type
    if t == "string_literal":
        s = _text(node)
        s = s[3:-3] if s.startswith('"""') else s[1:-1]
        out.append(s.replace('\\"', '"').replace("\\n", " ").replace("\\t", " ").replace("\\'", "'"))
    elif t == "binary_expression" and node.child_by_field_name("operator").type == "+":
        literal_parts(node.child_by_field_name("left"), out)
        literal_parts(node.child_by_field_name("right"), out)
    elif t == "parenthesized_expression" and node.named_children:
        literal_parts(inner(node), out)
    elif t == "method_invocation":
        name = _text(node.child_by_field_name("name"))
        args = node.child_by_field_name("arguments").named_children
        recv = node.child_by_field_name("object")
        if name == "format" and args:
            for a in args[:2]:
                if a.type in ("string_literal", "binary_expression"):
                    literal_parts(a, out)
                    return
            out.append(None)
        elif name in ("append", "toString") and recv is not None:
            literal_parts(recv, out)
            for a in args:
                literal_parts(a, out)
        else:
            out.append(None)
    elif t == "object_creation_expression" and base_type(node.child_by_field_name("type")).startswith("StringBu"):
        for a in node.child_by_field_name("arguments").named_children:
            literal_parts(a, out)
    else:
        out.append(None)


def message(args):
    for a in args:
        out = []
        literal_parts(a, out)
        if any(p for p in out):
            return tuple(out)
    return ()


def receiver(node, body, f):
    """A compact description of the receiver: '' this, 'T:x' type, '?x' a field name, '#i' result of call i, '!' unknown."""
    if node is None or node.type == "this":
        return ""
    t = node.type
    if t == "super":
        return "^"
    if t == "identifier":
        x = _text(node)
        if x in body.locals:
            return "T:" + body.locals[x] if body.locals[x] else "!"
        return "?" + x
    if t == "field_access":
        o, x = node.child_by_field_name("object"), _text(node.child_by_field_name("field"))
        if o is not None and o.type == "this":
            return "?" + x
        if o is not None and o.type in ("identifier", "field_access"):
            s = _text(node)
            if re.fullmatch(r"[\w.$]+", s) and (x[:1].isupper() or x[:1] == "$"):
                return "T:" + s
        return "!"
    if t == "method_invocation":
        return "#" + str(f.anon.get(node.id, -1))
    if t == "object_creation_expression":
        return "T:" + base_type(node.child_by_field_name("type"))
    if t == "parenthesized_expression" and node.named_children:
        return receiver(inner(node), body, f)
    if t == "cast_expression":
        return "T:" + base_type(node.child_by_field_name("type"))
    if t == "array_access":
        r = receiver(node.child_by_field_name("array"), body, f)
        return r[:-2] if r.endswith("[]") else "!"
    if t in ("string_literal", "binary_expression"):
        return "T:String"
    return "!"


def arity(args):
    return sum(not a.type.endswith("comment") for a in args.named_children)


def dims(node):
    """int x[] is an array too."""
    d = node.child_by_field_name("dimensions")
    return "[]" * _text(d).count("[") if d is not None else ""


def _declare(node, body):
    typ = base_type(node.child_by_field_name("type"))
    if typ == "var":
        typ = ""
    for d in node.children_by_field_name("declarator"):
        n = d.child_by_field_name("name")
        v = d.child_by_field_name("value")
        ty = typ
        if not ty and v is not None and v.type == "object_creation_expression":
            ty = base_type(v.child_by_field_name("type"))
        if n is not None:
            body.locals[_text(n)] = ty + dims(d) if ty else ty


def walk(node, body, f, type_index):
    """Post-order walk of a method body. Nested classes become their own types."""
    t = node.type
    if t in ("line_comment", "block_comment"):
        return
    if t in TYPES:
        f.enclosing[len(f.types)] = body.slot
        declare_type(node, f, type_index, local=True)
        return
    if t == "local_variable_declaration":
        for d in node.children_by_field_name("declarator"):
            v = d.child_by_field_name("value")
            if v is not None:
                walk(v, body, f, type_index)
        _declare(node, body)
        body.words.update(words(_text(node.child_by_field_name("type"))))
        for d in node.children_by_field_name("declarator"):
            body.words.update(words(_text(d.child_by_field_name("name"))))
        return
    if t == "enhanced_for_statement":
        n = node.child_by_field_name("name")
        body.locals[_text(n)] = base_type(node.child_by_field_name("type"))
    elif t == "resource":                                 # try (...) calls close() on it, nobody writes that call
        name = node.child_by_field_name("name")
        if name is not None:
            body.locals[_text(name)] = base_type(node.child_by_field_name("type"))
        for c in node.named_children:
            walk(c, body, f, type_index)
        f.anon[node.id] = len(body.calls)
        body.calls.append(("close", 0, node.start_point[0] + 1, receiver(name or inner(node), body, f)))
        return
    elif t in ("type_pattern", "record_pattern_component"):
        parts = [c for c in node.named_children if c.type != "modifiers" and not c.type.endswith("comment")]
        if len(parts) == 2 and parts[1].type == "identifier":
            body.locals[_text(parts[1])] = "" if _text(parts[0]) == "var" else base_type(parts[0])
    elif t == "catch_formal_parameter":
        n = node.child_by_field_name("name")
        c = [x for x in node.named_children if x.type == "catch_type"]
        body.locals[_text(n)] = base_type(c[0].named_children[0]) if c and c[0].named_children else ""
        body.flags |= F_CATCH
        body.words.update(words(_text(node)))
        return
    elif t == "lambda_expression":
        p = node.child_by_field_name("parameters")
        if p is not None:
            if p.type == "identifier":
                body.locals[_text(p)] = ""
            else:
                for x in p.named_children:
                    if x.type == "identifier":
                        body.locals[_text(x)] = ""
                    elif x.type == "formal_parameter":
                        body.locals[_text(x.child_by_field_name("name"))] = base_type(x.child_by_field_name("type"))
        b = node.child_by_field_name("body")
        if b is not None:
            walk(b, body, f, type_index)
        return
    elif t == "instanceof_expression" and node.child_by_field_name("name") is not None:
        body.locals[_text(node.child_by_field_name("name"))] = base_type(node.child_by_field_name("right"))

    if t == "method_invocation":
        obj, args = node.child_by_field_name("object"), node.child_by_field_name("arguments")
        name = _text(node.child_by_field_name("name"))
        if obj is not None:
            walk(obj, body, f, type_index)
        for a in args.named_children:
            walk(a, body, f, type_index)
        real = [a for a in args.named_children if not a.type.endswith("comment")]
        otext = _text(obj) if obj is not None and obj.end_byte - obj.start_byte < 60 else ""
        last = otext.split(".")[-1].replace("()", "")
        line = node.child_by_field_name("name").start_point[0] + 1
        if name in LEVELS and (LOGGER.match(last) or last in ("getLog", "getLogger", "atInfo", "atWarn", "atError")
                               or (obj is None and name.startswith("log"))):
            level = name
            if name in ("log", "logp") and real:
                level = _text(real[0]).split(".")[-1].lower()
            body.logs.append((level.lower().replace("log", ""), message(real), line, node.end_point[0] + 1))
            body.words.update(words(" ".join(p for p in body.logs[-1][1] if p)))
            if obj is None:                     # log(x) may be a method of the class: a logger helper or a logarithm
                f.logged.add(node.id)
                f.anon[node.id] = len(body.calls)
                body.calls.append((name, len(real), line, ""))
            return
        f.anon[node.id] = len(body.calls)
        body.calls.append((name, len(real), line, receiver(obj, body, f)))
        body.words.update(words(name))
        return
    if t == "record_pattern":                             # it takes the record apart with the accessors, nobody writes these calls
        f.anon[node.id] = len(body.calls)
        body.calls.append(("<components>", 0, node.start_point[0] + 1, "T:" + base_type(inner(node))))
    if t == "object_creation_expression":
        ty = base_type(node.child_by_field_name("type"))
        args = node.child_by_field_name("arguments")
        for a in args.named_children:
            walk(a, body, f, type_index)
        f.anon[node.id] = len(body.calls)
        body.calls.append(("<init>", arity(args), node.start_point[0] + 1, "T:" + ty))
        body.words.update(words(ty))
        for c in node.named_children:
            if c.type == "class_body":
                body.calls.append(("<anonymous>", -1, node.start_point[0] + 1, "@%d" % len(f.types)))
                f.enclosing[len(f.types)] = body.slot
                f.class_of[node.id] = len(f.types)
                anonymous(c, ty, f, type_index)
        return
    if t == "enum_constant":
        args = node.child_by_field_name("arguments")
        for a in args.named_children if args is not None else ():
            walk(a, body, f, type_index)
        f.anon[node.id] = len(body.calls)
        body.calls.append(("<init>", arity(args) if args is not None else 0, node.start_point[0] + 1, "T:" + simple_name(f.types[type_index][0])))
        return
    if t == "explicit_constructor_invocation":
        args = node.child_by_field_name("arguments")
        for a in args.named_children:
            walk(a, body, f, type_index)
        c = node.child_by_field_name("constructor")
        f.anon[node.id] = len(body.calls)
        body.calls.append(("<init>", arity(args), node.start_point[0] + 1, "^" if c.type == "super" else ""))
        return
    if t == "method_reference":
        kids = node.named_children
        if kids:
            if kids[0].type != "super":
                walk(kids[0], body, f, type_index)
            r = receiver(kids[0], body, f)
            name = _text(kids[-1]) if len(kids) > 1 else "<init>"
            if r.startswith("?") and r[1:2].isupper():
                r = "T:" + r[1:]
            f.anon[node.id] = len(body.calls)
            body.calls.append((name, -1, node.start_point[0] + 1, r))
            body.words.update(words(name))
        return
    if t == "throw_statement" and node.named_children:
        e = node.named_children[0]
        if e.type == "object_creation_expression":
            a = e.child_by_field_name("arguments").named_children
            body.throws.append((base_type(e.child_by_field_name("type")), message(a), node.start_point[0] + 1, node.end_point[0] + 1))
    elif t == "return_statement" and node.named_children and node.named_children[0].type == "null_literal":
        body.flags |= F_NULLRET
    elif t == "assignment_expression":
        left = node.child_by_field_name("left")
        right = node.child_by_field_name("right")
        walk(right, body, f, type_index)
        _write(left, body, f, type_index)
        if node.child_by_field_name("operator").type != "=":
            _read(left, body, f)
        return
    elif t == "update_expression" and node.named_children:
        _write(node.named_children[0], body, f, type_index)
        _read(node.named_children[0], body, f)
        return
    elif t == "synchronized_statement":
        body.flags |= F_SYNC
    elif t == "field_access":
        if _read(node, body, f):
            return
    elif t == "identifier":
        _read(node, body, f)
        return
    elif t in ("string_literal", "type_identifier"):
        body.words.update(words(_text(node)))
        return
    for c in node.named_children:
        walk(c, body, f, type_index)


def _field(node, body, f):
    """(owner description, field name) if the node can be a field, otherwise None."""
    if node.type == "identifier":
        x = _text(node)
        return None if x in body.locals else ("", x)
    if node.type == "field_access":
        o, x = node.child_by_field_name("object"), _text(node.child_by_field_name("field"))
        r = receiver(o, body, f)
        return (r, x)
    return None


def _read(node, body, f):
    k = _field(node, body, f)
    if node.type == "identifier":
        body.words.update(words(_text(node)))
    if k:
        body.reads.append((k[0], k[1], node.start_point[0] + 1))
        body.words.update(words(k[1]))
        o = node.child_by_field_name("object") if node.type == "field_access" else None
        if o is not None and o.type not in ("this", "super", "identifier"):
            return False
        if o is not None and o.type == "identifier":
            _read(o, body, f)
        return True
    return False


def _write(node, body, f, type_index):
    if node.type == "array_access":
        walk(node.child_by_field_name("index"), body, f, type_index)
        array = node.child_by_field_name("array")
        if array.type not in ("identifier", "field_access", "array_access"):
            walk(array, body, f, type_index)                  # a()[0] = x calls a
        return _write(array, body, f, type_index)
    if node.type == "field_access" and node.child_by_field_name("object").type not in ("this", "super", "identifier"):
        walk(node.child_by_field_name("object"), body, f, type_index)
    k = _field(node, body, f)
    if k:
        body.writes.append((k[0], k[1], node.start_point[0] + 1))
        body.words.update(words(k[1]))


QUIET_ANNOTATIONS = {"SuppressWarnings", "Deprecated"}      # no tool calls a method because of these


def access_of(node):
    """Who can see the method, and does an annotation name it for somebody."""
    modifiers = next((c for c in node.children if c.type == "modifiers"), None)
    marks = modifiers.children if modifiers is not None else ()
    words = {c.type for c in marks}
    out = F_PRIVATE if "private" in words else 0 if words & {"public", "protected"} else F_PACKAGE
    if any(c.type in ("annotation", "marker_annotation") and _text(c.child_by_field_name("name")).split(".")[-1] not in QUIET_ANNOTATIONS for c in marks):
        out |= F_ANNOTATED
    return out


def flags_of(node):
    out = 0
    for c in node.children:
        if c.type == "modifiers":
            words = {x.type for x in c.children}              # the keywords only: the text of an annotation can hold the same words
            out |= F_STATIC if "static" in words else 0
            out |= F_ABSTRACT if "abstract" in words else 0
            out |= F_PUBLIC if "public" in words else 0
            out |= F_TEST if "@Test" in _text(c) else 0
            out |= F_SYNC if "synchronized" in words else 0
    return out


def emit(node, name, params, ret, flags, bodies, f, type_index, init=()):
    body = _Body()
    body.flags = flags
    for n, ty in params:
        body.locals[n] = ty
    slot = body.slot = len(f.methods)
    f.methods.append(None)
    f.nodes.append((node, bodies, body))
    for b in bodies:
        walk(b, body, f, type_index)
    doc = sorted({token(w) for w in body.words if len(w) > 1 and w not in STOP})
    f.methods[slot] = (type_index, name, tuple(ty for _, ty in params), ret, node.start_point[0] + 1, node.end_point[0] + 1,
                       body.flags, tuple(body.calls), tuple(body.reads), tuple(body.writes), tuple(body.logs), tuple(body.throws), doc)


def parameters(node):
    out = []
    p = node.child_by_field_name("parameters")
    for x in p.named_children if p is not None else ():
        if x.type == "formal_parameter":
            out.append((_text(x.child_by_field_name("name")), base_type(x.child_by_field_name("type")) + dims(x)))
        elif x.type == "spread_parameter":
            d = [c for c in x.named_children if c.type == "variable_declarator"]
            ty = [c for c in x.named_children if c.type not in ("modifiers", "variable_declarator")]
            if d and ty:
                out.append((_text(d[0].child_by_field_name("name")), base_type(ty[0]) + "[]"))
    return out


def varargs_of(node):
    p = node.child_by_field_name("parameters")
    return F_VARARGS if p is not None and any(x.type == "spread_parameter" for x in p.named_children) else 0


def has_constructor(body):
    return any(m.type == "constructor_declaration" for b in body.named_children if b.type == "enum_body_declarations" for m in b.named_children)


def members(body, f, index):
    for m in body.named_children:
        t = m.type
        if t in ("field_declaration", "constant_declaration"):
            ty = base_type(m.child_by_field_name("type"))
            for d in m.children_by_field_name("declarator"):
                f.types[index][5][_text(d.child_by_field_name("name"))] = ty + dims(d)
    for m in body.named_children:
        t = m.type
        if t == "method_declaration":
            b = m.child_by_field_name("body")
            fl = flags_of(m) | access_of(m) | varargs_of(m) | (0 if b is not None else F_ABSTRACT)
            emit(m, _text(m.child_by_field_name("name")), parameters(m), base_type(m.child_by_field_name("type")) + dims(m), fl,
                 [b] if b is not None else [], f, index)
        elif t in ("constructor_declaration", "compact_constructor_declaration"):
            b = m.child_by_field_name("body")
            header = m.parent.parent if t == "compact_constructor_declaration" else m      # a compact one has the record's
            emit(m, "<init>", parameters(header), "", flags_of(m) | varargs_of(header) | F_CTOR, [b] if b is not None else [], f, index)
        elif t == "static_initializer":
            emit(m, "<clinit>", [], "", F_CLINIT | F_STATIC, m.named_children, f, index)
        elif t == "block":
            emit(m, "<init>", [], "", F_CTOR | F_CLINIT, [m], f, index)
        elif t in ("field_declaration", "constant_declaration"):
            values = [d.child_by_field_name("value") for d in m.children_by_field_name("declarator")]
            values = [v for v in values if v is not None and v.type not in ("decimal_integer_literal", "string_literal",
                                                                            "true", "false", "null_literal")]
            if values:
                st = F_STATIC if t == "constant_declaration" else flags_of(m) & F_STATIC      # a field of an interface is static
                emit(m, "<clinit>" if st else "<init>", [], "", F_CLINIT | F_FIELD | st, values, f, index)
        elif t in TYPES:
            declare_type(m, f, index)
        elif t == "enum_body_declarations":
            members(m, f, index)
        elif t == "enum_constant":
            f.types[index][5][_text(m.child_by_field_name("name"))] = simple_name(f.types[index][0])
            b = m.child_by_field_name("body")
            if m.child_by_field_name("arguments") is not None or b"(" in body.text and has_constructor(body):
                emit(m, "<clinit>", [], "", F_CLINIT | F_FIELD | F_STATIC, [m], f, index)
            if b is not None:
                f.class_of[m.id] = len(f.types)
                anonymous(b, simple_name(f.types[index][0]), f, index)


def supers_of(node):
    out = []
    for c in node.children:
        if c.type in ("superclass", "super_interfaces", "extends_interfaces"):
            stack = list(c.named_children)
            while stack:
                x = stack.pop(0)
                if x.type == "type_list":
                    stack = list(x.named_children) + stack
                else:
                    out.append(base_type(x))
    return out


def simple_name(binary):
    """The name in the text of a class of this binary name: Outer$1Step is Step."""
    return binary.rsplit("$", 1)[-1].lstrip("0123456789")


def declare_type(node, f, outer, local=False):
    name = _text(node.child_by_field_name("name"))
    binary = f.types[outer][0] + "$" + name if outer >= 0 else name
    if local:                                                  # as javac names it: two methods can have a class of one name
        prefix = f.types[outer][0] + "$"
        n = 1 + sum(1 for t in f.types if t[1] != "anonymous" and t[0].startswith(prefix) and t[0][len(prefix):].lstrip("0123456789") == name != t[0][len(prefix):])
        binary = f"{prefix}{n}{name}"
    index = f.class_of[node.id] = len(f.types)
    f.types.append((binary, TYPES[node.type], supers_of(node), node.start_point[0] + 1, node.end_point[0] + 1, {}, outer))
    if node.type == "record_declaration":
        for n, ty in parameters(node):
            f.types[index][5][n] = ty
    b = node.child_by_field_name("body")
    if b is not None:
        members(b, f, index)
        if node.type == "record_declaration":
            implicit_members(node, b, f, index)


def implicit_members(record, body, f, index):
    """The accessors and the canonical constructor that a record has without a text of their own."""
    header = record.child_by_field_name("parameters")
    declared = [f.methods[m] for m in range(len(f.methods)) if f.methods[m] is not None and f.methods[m][M_TYPE] == index]
    accessors = {m[M_NAME] for m in declared if not m[M_PARAMS]}
    components = [x for x in header.named_children if x.type in ("formal_parameter", "spread_parameter")]
    for x, (name, ty) in zip(components, parameters(record)):
        if name not in accessors:
            emit(x, name, [], ty, F_PUBLIC | F_FIELD, [], f, index)
    types = tuple(ty for _, ty in parameters(record))
    compact = any(m.type == "compact_constructor_declaration" for m in body.named_children)
    if not compact and not any(m[M_NAME] == "<init>" and m[M_PARAMS] == types for m in declared):
        emit(header, "<init>", parameters(record), "", F_CTOR | F_FIELD | varargs_of(record), [], f, index)


def anonymous(body, base, f, outer):
    top = outer
    while f.types[top][6] >= 0 and f.types[top][1] == "anonymous":
        top = f.types[top][6]
    n = 1 + sum(1 for t in f.types if t[1] == "anonymous" and t[0].startswith(f.types[top][0] + "$"))
    index = len(f.types)
    f.types.append((f"{f.types[top][0]}${n}", "anonymous", [base], body.start_point[0] + 1, body.end_point[0] + 1, {}, outer))
    members(body, f, index)


def parse_file(data):
    f = _File()
    root = f.root = Parser(LANG).parse(data).root_node
    for c in root.named_children:
        if c.type == "package_declaration":
            f.package = _text(c.named_children[-1])
        elif c.type == "import_declaration":
            s = re.sub(r"\s+", " ", _text(c))
            m = re.match(r"import (static )?([\w.$]+?)( ?\. ?\*)? ?;", s)
            if m:
                f.imports.append((m.group(2), bool(m.group(1)), bool(m.group(3))))
        elif c.type in TYPES:
            declare_type(c, f, -1)
    return f


def parse(data):
    f = parse_file(data)
    return (f.package, f.imports, f.types, f.methods)
