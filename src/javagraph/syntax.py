"""Reads one Java file: its classes, methods, calls, uses of fields and log statements. Knows nothing about the other files.

Names of types are kept as written, without type arguments; `[]` is kept. Lines start at 1.
"""

import re
import zlib
from functools import lru_cache
from typing import NamedTuple

import tree_sitter_java
from tree_sitter import Language, Parser, Query, QueryCursor

JAVA = Language(tree_sitter_java.language())
CONSTRUCTOR, STATIC_BLOCK, ANONYMOUS_BODY, COMPONENTS = "<init>", "<clinit>", "<anonymous>", "<components>"

TYPE_KINDS = {"class_declaration": "class", "interface_declaration": "interface", "enum_declaration": "enum",
              "record_declaration": "record", "annotation_type_declaration": "annotation"}
FIELD_NODES = ("field_declaration", "constant_declaration")
COMMENTS = ("line_comment", "block_comment")
LITERAL_VALUES = ("decimal_integer_literal", "string_literal", "true", "false", "null_literal")

LEVELS = {"trace", "debug", "info", "warn", "warning", "error", "fatal", "severe", "fine", "finer", "finest", "log", "logp",
          "exception", "audit", "logInfo", "logWarn", "logError", "logDebug", "logTrace"}
# The word has to end after "log": login is not a logger.
LOGGER = re.compile(r"^(?i:(_|s_|m_)?(static)?(perf|audit|state|event|my|class|request|console)?_?)"
                    r"(LOG(GER|GING|S)?(?![A-Za-z])|[Ll]og(ger|ging|s)?(?![a-z]))\w*$")
QUIET_ANNOTATIONS = ("SuppressWarnings", "Deprecated")      # nobody calls a method because of these
LEAVES_METHOD = {"return_statement", "throw_statement", "assert_statement", "object_creation_expression", "explicit_constructor_invocation", "array_access",
                 "cast_expression"}
LOGGER_CALLS = ("getLog", "getLogger", "atInfo", "atWarn", "atError")

WORD = re.compile(r"[A-Za-z][A-Za-z0-9]*")
CAMEL = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
# Strings are matched too: `//` inside one is no comment.
COMMENT_OR_STRING = re.compile(rb'''("""(?:\\.|[^\\])*?"""|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])+')|//[^\n]*|/\*.*?\*/''', re.S)


def blank_comments(data):
    """The source with spaces in the place of comments: they are not a part of the program, and in the tree they can stand between any two nodes."""
    return COMMENT_OR_STRING.sub(lambda m: m.group(1) or re.sub(rb"[^\n]", b" ", m.group()), data)


STOP_WORDS = set("the a an of to in is for and or be on by with not no this that it as at from was are if can will new null true "
                 "false int long string void return get set java org apache com util".split())
IMPORT = re.compile(r"import (static )?([\w.$]+?)( ?\. ?\*)? ?;")

CLASS_NAME = re.compile(r"([a-z]\w*\.)+[A-Z][\w$]*")
MEMBER_NAME = re.compile(r"[a-z_$][\w$]*")
METHOD_LOOKUPS = (b"getMethod", b"getDeclaredMethod", b"getMethods", b"getDeclaredMethods", b"findStatic", b"findVirtual", b"findSpecial", b"bind")
CONSTANTS = Query(JAVA, """(class_literal) @class
                           (string_literal) @text
                           (binary_expression operator: "+" right: [(string_literal) (binary_expression)]) @text
                           (method_invocation name: (identifier) @call)""")


class Import(NamedTuple):
    name: str
    is_static: bool
    is_wildcard: bool


class TypeRef(NamedTuple):
    """A type as written: Map<String, List<Foo>> is TypeRef('Map', (TypeRef('String', ()), TypeRef('List', (TypeRef('Foo', ()),))))."""
    name: str
    args: tuple = ()


class TypeDecl(NamedTuple):
    name: str               # with the classes around it: Outer$Inner; Outer$1 for an anonymous class
    kind: str               # class, interface, enum, record, annotation, anonymous
    supers: list            # names of the superclass and the interfaces
    super_args: list        # the type arguments of each of them
    type_params: dict       # type variable -> names of its bounds
    bound_args: dict        # type variable -> TypeRef of its first bound, when that has type arguments
    start: int
    end: int
    fields: dict            # name -> TypeRef
    private_fields: set
    extends_class: bool     # the first of the supers is a class; an interface can only be meant in `new X() {...}`
    outer: int              # index of the class around it in the file, -1 for a top-level class
    method: int             # index of the method it is declared in, -1 for a member of a class


NO_TYPE_REF = TypeRef("")


class CallSite(NamedTuple):
    name: str               # CONSTRUCTOR for `new`, this(...) and super(...), ANONYMOUS_BODY for the class body after `new X()`,
                            # COMPONENTS for the accessors that a record pattern runs
    arity: int              # -1 for a method reference
    line: int
    target: object = None   # "this" or "super" of a constructor call, index of the class of an anonymous body


class LogStatement(NamedTuple):
    level: str
    message: tuple          # pieces of literal text, None for every value between them
    line: int
    is_certain: bool        # every run of the method writes it: nothing before it can leave the method or fail


class MethodDecl(NamedTuple):
    owner: int              # index of its class in the file
    name: str
    params: tuple           # types of the parameters
    returns: TypeRef
    type_params: dict
    bound_args: dict
    start: int
    end: int
    is_static: bool
    is_abstract: bool
    is_public: bool
    is_private: bool
    is_package: bool        # no access modifier
    is_override: bool       # marked @Override
    is_annotated: bool      # an annotation can name the method for a framework
    is_varargs: bool
    is_constructor: bool    # a constructor or an instance initializer block
    is_initializer: bool    # a static or instance block, or the values of a field declaration
    is_field: bool          # no method in the text: the values of a field declaration, an implied member of a record
    returns_null: bool
    calls: tuple            # CallSite
    reads: tuple            # (owner, field), the owner as BodyReader.owner_of describes it
    writes: tuple
    logs: tuple             # LogStatement
    throws: int             # number of `throw new`
    words: tuple            # hashed words of the names and texts in the body


NO_FLAGS = dict.fromkeys((name for name in MethodDecl._fields if name.startswith("is_")), False)


class SourceFile(NamedTuple):
    package: str
    imports: list
    types: list             # TypeDecl
    methods: list           # MethodDecl
    named_classes: set      # X.class and "a.b.X": reflection can create them
    named_methods: set      # texts that can be the name of a method
    looks_up_methods: bool  # calls something like getMethod(name)
    annotation_classes: dict    # index of a class -> classes that annotations inside it name


EMPTY_FILE = SourceFile("", [], [], [], set(), set(), False, {})


# ---------- words ----------
def words(text):
    """Words of a text in lower case; a name in camel case gives itself and its parts."""
    for w in WORD.findall(text):
        parts = [p.lower() for p in CAMEL.findall(w)]
        if len(parts) > 1:
            yield w.lower()
        yield from parts


def token(word):
    return zlib.crc32(word.encode()) & 0xFFFFF


@lru_cache(1 << 16)
def tokens(text):
    return tuple({token(w) for w in words(text) if len(w) > 1 and w not in STOP_WORDS})


# ---------- small readers of syntax nodes ----------
def text_of(node):
    """Source text. In a file that is not quite Java, such as a template, the parser adds nodes without text: they get a name that nothing else has."""
    return node.text.decode("utf8", "replace") or "?"


def line_of(node):
    return node.start_point[0] + 1


def end_line(node):
    return node.end_point[0] + 1


def without_comments(node):
    return [c for c in node.named_children if c.type not in COMMENTS]


def inner(node):
    """The code inside parentheses; a comment can stand before it."""
    return without_comments(node)[0]


def simple_class_name(name):
    """The name in the text: Outer$1Step is Step."""
    return name.rsplit("$", 1)[-1].lstrip("0123456789")


def base_type(node):
    """Name of a type as written, without type arguments."""
    if node is None:
        return ""
    kind = node.type
    if kind == "generic_type":
        return base_type(node.named_children[0]) if node.named_children else ""
    if kind == "array_type":
        return base_type(node.child_by_field_name("element")) + "[]" * max(1, node.child_by_field_name("dimensions").text.count(b"["))
    if kind == "annotated_type":
        return base_type(node.named_children[-1])
    if kind == "scoped_type_identifier":
        return re.sub(r"<.*?>|\s|@\w+", "", text_of(node))
    return text_of(node)


def type_args(node):
    """Type arguments of a written type as TypeRefs."""
    while node is not None and node.type in ("array_type", "annotated_type"):
        node = node.child_by_field_name("element") or node.named_children[-1]
    if node is None or node.type != "generic_type":
        return ()
    out = []
    for arg in node.named_children[-1].named_children:
        if arg.type == "wildcard":
            arg = arg.named_children[-1] if arg.named_children else None
        out.append(TypeRef(base_type(arg), type_args(arg)))
    return tuple(out)


def type_params(node):
    """Type variables that a class or a method declares, with their bounds: <T extends Foo<T> & Bar> gives {'T': ('Foo', 'Bar')}."""
    return {name: tuple(map(base_type, bounds)) or ("Object",) for name, bounds in written_bounds(node)}


def bound_args(node):
    """{type variable: TypeRef of its first bound} for the generic bounds."""
    first = {name: TypeRef(base_type(bounds[0]), type_args(bounds[0])) for name, bounds in written_bounds(node) if bounds}
    return {name: bound for name, bound in first.items() if bound.args}


def written_bounds(node):
    """[(type variable, nodes of its bounds)]"""
    out = []
    for param in (p for child in node.children if child.type == "type_parameters" for p in child.named_children):
        name = next((x for x in param.named_children if x.type in ("type_identifier", "identifier")), None)
        bound = next((x for x in param.named_children if x.type == "type_bound"), None)
        if name is not None:
            out.append((text_of(name), bound.named_children if bound is not None else []))
    return out


def array_suffix(node):
    """`int x[]` is an array too."""
    dimensions = node.child_by_field_name("dimensions")
    return "[]" * dimensions.text.count(b"[") if dimensions is not None else ""


def arguments(node):
    """Arguments of a call without the comments between them."""
    args = node.child_by_field_name("arguments")
    return [a for a in args.named_children if a.type not in COMMENTS] if args is not None else []


def parameters(node):
    """[(name, type, type arguments)] of a method, a constructor or a record."""
    out = []
    holder = node.child_by_field_name("parameters")
    for x in holder.named_children if holder is not None else ():
        if x.type == "formal_parameter":
            kind = x.child_by_field_name("type")
            out.append((text_of(x.child_by_field_name("name")), base_type(kind) + array_suffix(x), type_args(kind)))
        elif x.type == "spread_parameter":
            name = next((c for c in x.named_children if c.type == "variable_declarator"), None)
            kind = next((c for c in x.named_children if c.type not in ("modifiers", "variable_declarator")), None)
            if name is not None and kind is not None:
                out.append((text_of(name.child_by_field_name("name")), base_type(kind) + "[]", type_args(kind)))
    return out


def super_types(node):
    """Nodes of the superclass and the interfaces in the order of the text."""
    out = []
    for child in node.children:
        if child.type in ("superclass", "super_interfaces", "extends_interfaces"):
            for x in child.named_children:
                out += x.named_children if x.type == "type_list" else [x]
    return out


def modifiers(node):
    """Keywords and annotations of a declaration. The keywords are nodes: the text of an annotation can hold the same words."""
    holder = next((c for c in node.children if c.type == "modifiers"), None)
    marks = holder.children if holder is not None else []
    words = {c.type for c in marks}
    annotations = [text_of(c.child_by_field_name("name")).split(".")[-1] for c in marks if c.type in ("annotation", "marker_annotation")]
    return dict(is_static="static" in words, is_abstract="abstract" in words, is_public="public" in words, is_private="private" in words,
                is_package=not words & {"public", "protected", "private"}, is_override=holder is not None and b"@Override" in holder.text,
                is_annotated=any(name not in QUIET_ANNOTATIONS for name in annotations))


def is_varargs(node):
    params = node.child_by_field_name("parameters")
    return params is not None and any(x.type == "spread_parameter" for x in params.named_children)


def components(record):
    """Nodes of the components of a record."""
    return [x for x in record.child_by_field_name("parameters").named_children if x.type in ("formal_parameter", "spread_parameter")]


def has_constructor(enum_body):
    return any(m.type == "constructor_declaration" for b in enum_body.named_children if b.type == "enum_body_declarations" for m in b.named_children)


# ---------- log statements ----------
def is_log_call(name, receiver):
    if name not in LEVELS:
        return False
    if receiver is None:
        return name.startswith("log")
    text = text_of(receiver) if receiver.end_byte - receiver.start_byte < 60 else ""
    last = text.split(".")[-1].replace("()", "")
    return bool(LOGGER.match(last)) or last in LOGGER_CALLS


def log_level(name, args):
    """`log(Level.WARNING, ...)` names the level in the first argument."""
    level = text_of(args[0]).split(".")[-1] if name in ("log", "logp") and args else name
    return level.lower().replace("log", "")


def message_of(args):
    """Text of the first argument that has any: pieces of literal text, None for every value between them."""
    for a in args:
        out = []
        message_parts(a, out)
        if any(out):
            return tuple(out)
    return ()


def message_parts(node, out):
    kind = node.type
    if kind == "string_literal":
        s = text_of(node)
        s = s[3:-3] if s.startswith('"""') else s[1:-1]
        out.append(s.replace('\\"', '"').replace("\\n", " ").replace("\\t", " ").replace("\\'", "'"))
    elif kind == "binary_expression" and node.child_by_field_name("operator").type == "+":
        message_parts(node.child_by_field_name("left"), out)
        message_parts(node.child_by_field_name("right"), out)
    elif kind == "parenthesized_expression" and node.named_children:
        message_parts(inner(node), out)
    elif kind == "method_invocation":
        built_message(node, out)
    elif kind == "object_creation_expression" and base_type(node.child_by_field_name("type")).startswith("StringBu"):
        for a in node.child_by_field_name("arguments").named_children:
            message_parts(a, out)
    else:
        out.append(None)


def built_message(node, out):
    """String.format(...) and builder.append(...).toString()."""
    name, receiver = text_of(node.child_by_field_name("name")), node.child_by_field_name("object")
    args = node.child_by_field_name("arguments").named_children
    if name == "format" and args:
        template = next((a for a in args[:2] if a.type in ("string_literal", "binary_expression")), None)
        if template is not None:
            message_parts(template, out)
        else:
            out.append(None)
    elif name in ("append", "toString") and receiver is not None:
        for x in [receiver] + args:
            message_parts(x, out)
    else:
        out.append(None)


def is_certain(node):
    """Does the log call run on every call of the method? Only when it is a statement of the body itself and everything before it is harmless."""
    statement = node.parent
    block = statement.parent
    if statement.type != "expression_statement" or block.parent.type not in ("method_declaration", "constructor_declaration"):
        return False
    for before in block.named_children:
        if can_fail(before):
            return False
        if before == statement:
            return True
    return False


def can_fail(node):
    """Can the code leave the method or throw an exception? A call always can."""
    kind = node.type
    if kind in ("lambda_expression", "class_body"):
        return False                            # does not run here
    if kind in LEAVES_METHOD or kind == "binary_expression" and node.child_by_field_name("operator").type in "/%":
        return True
    if kind == "field_access":                  # Type.NAME and this.name cannot fail, the object of another one can be null
        owner = node.child_by_field_name("object")
        return owner.type not in ("this", "super") and not text_of(owner)[:1].isupper()
    if kind == "method_invocation":
        return not is_log_call(text_of(node.child_by_field_name("name")), node.child_by_field_name("object")) or any(map(can_fail, arguments(node)))
    return any(map(can_fail, node.named_children))


# ---------- the file ----------
class SyntaxTree:
    """A parsed file: its declarations and the syntax nodes they come from."""

    def __init__(self, data):
        self.package, self.imports, self.types, self.methods = "", [], [], []
        self.bodies = []            # per method: (node of the declaration, nodes of its body)
        self.call_index = {}        # node id of a call -> its index in MethodDecl.calls
        self.logger_calls = set()   # node ids of calls like log(x): a log statement or a method of the class
        self.class_index = {}       # node id of a class declaration, or of a `new` or an enum constant with a body -> index of the class
        self._constants = {}        # node id -> text of a string constant
        self.shared = {}            # equal values of the methods are kept once
        self.root = Parser(JAVA).parse(blank_comments(data)).root_node
        for node in self.root.named_children:
            if node.type == "package_declaration":
                self.package = text_of(node.named_children[-1])
            elif node.type == "import_declaration":
                m = IMPORT.match(re.sub(r"\s+", " ", text_of(node)))
                if m:
                    self.imports.append(Import(m.group(2), bool(m.group(1)), bool(m.group(3))))
            elif node.type in TYPE_KINDS:
                self.declare_type(node, -1)

    def source_file(self):
        return SourceFile(self.package, self.imports, self.types, self.methods, *self.named_by_constants())

    def declare_type(self, node, outer, method=-1):
        is_record, supers = node.type == "record_declaration", super_types(node)
        fields = {n: TypeRef(t, a) for n, t, a in parameters(node)} if is_record else {}
        index = self.class_index[node.id] = len(self.types)
        self.types.append(TypeDecl(
            self.full_class_name(text_of(node.child_by_field_name("name")), outer, method), TYPE_KINDS[node.type], [base_type(x) for x in supers],
            [type_args(x) for x in supers], type_params(node), bound_args(node), line_of(node), end_line(node), fields, set(),
            node.child_by_field_name("superclass") is not None, outer, method))
        body = node.child_by_field_name("body")
        if body is not None:
            self.declare_members(body, index)
            if is_record:
                self.declare_implied_members(node, body, index)

    def full_class_name(self, name, outer, method):
        """Two methods can declare a class with one name, so the compiler numbers the local classes: Outer$1Step, Outer$2Step."""
        if outer < 0:
            return name
        prefix = self.types[outer].name + "$"
        if method < 0:
            return prefix + name
        others = [t.name[len(prefix):] for t in self.types if t.kind != "anonymous" and t.name.startswith(prefix)]
        return f"{prefix}{1 + sum(x != name and x.lstrip('0123456789') == name for x in others)}{name}"

    def declare_implied_members(self, record, body, index):
        """The accessors and the constructor that a record has without a text of their own."""
        own, params = [m for m in self.methods if m is not None and m.owner == index], parameters(record)
        for node, (name, kind, args) in zip(components(record), params):
            if not any(m.name == name and not m.params for m in own):
                self.add_method(node, [], index, name, returns=TypeRef(kind, args), is_public=True, is_field=True)
        is_compact = any(m.type == "compact_constructor_declaration" for m in body.named_children)
        if not is_compact and not any(m.name == CONSTRUCTOR and m.params == tuple(kind for _, kind, _ in params) for m in own):
            self.add_method(record.child_by_field_name("parameters"), [], index, CONSTRUCTOR, params, is_constructor=True, is_field=True,
                            is_varargs=is_varargs(record))

    def declare_anonymous(self, node, body, base, base_args, outer, method=-1):
        """The class of `new Base() {...}` or of an enum constant with a body. They are numbered within the named class around them."""
        named = outer
        while self.types[named].kind == "anonymous" and self.types[named].outer >= 0:
            named = self.types[named].outer
        prefix = self.types[named].name + "$"
        number = 1 + sum(t.kind == "anonymous" and t.name.startswith(prefix) for t in self.types)
        index = self.class_index[node.id] = len(self.types)
        self.types.append(TypeDecl(f"{prefix}{number}", "anonymous", [base], base_args, {}, {}, line_of(body), end_line(body), {}, set(),
                                   node.type != "enum_constant", outer, method))
        self.declare_members(body, index)

    def declare_members(self, body, index):
        for node in body.named_children:
            if node.type in FIELD_NODES:
                self.declare_fields(node, index)
        for node in body.named_children:
            kind = node.type
            if kind == "method_declaration":
                self.declare_method(node, index)
            elif kind in ("constructor_declaration", "compact_constructor_declaration"):
                self.declare_constructor(node, index)
            elif kind == "static_initializer":
                self.add_method(node, node.named_children, index, STATIC_BLOCK, is_static=True, is_initializer=True)
            elif kind == "block":
                self.add_method(node, [node], index, CONSTRUCTOR, is_constructor=True, is_initializer=True)
            elif kind in FIELD_NODES:
                self.declare_field_values(node, index)
            elif kind in TYPE_KINDS:
                self.declare_type(node, index)
            elif kind == "enum_body_declarations":
                self.declare_members(node, index)
            elif kind == "enum_constant":
                self.declare_enum_constant(node, body, index)

    def declare_fields(self, node, index):
        kind, decl = node.child_by_field_name("type"), self.types[index]
        args, is_private = type_args(kind), modifiers(node)["is_private"]
        for d in node.children_by_field_name("declarator"):
            name, value = text_of(d.child_by_field_name("name")), d.child_by_field_name("value")
            named = self.class_name(value) if value is not None and not args else None
            decl.fields[name] = TypeRef(base_type(kind) + array_suffix(d), (TypeRef(named),) if named else args)
            if is_private:
                decl.private_fields.add(name)

    def declare_field_values(self, node, index):
        values = [d.child_by_field_name("value") for d in node.children_by_field_name("declarator")]
        values = [v for v in values if v is not None and v.type not in LITERAL_VALUES]
        if values:
            is_static = node.type == "constant_declaration" or modifiers(node)["is_static"]         # a field of an interface is static
            self.add_method(node, values, index, STATIC_BLOCK if is_static else CONSTRUCTOR, is_static=is_static, is_initializer=True, is_field=True)

    def declare_enum_constant(self, node, enum_body, index):
        own = simple_class_name(self.types[index].name)
        self.types[index].fields[text_of(node.child_by_field_name("name"))] = TypeRef(own)
        if node.child_by_field_name("arguments") is not None or b"(" in enum_body.text and has_constructor(enum_body):
            self.add_method(node, [node], index, STATIC_BLOCK, is_static=True, is_initializer=True, is_field=True)
        body = node.child_by_field_name("body")
        if body is not None:
            self.declare_anonymous(node, body, own, [], index)

    def declare_method(self, node, index):
        kind, body, flags = node.child_by_field_name("type"), node.child_by_field_name("body"), modifiers(node)
        flags["is_abstract"] |= body is None
        self.add_method(node, [body] if body is not None else [], index, text_of(node.child_by_field_name("name")), parameters(node),
                        TypeRef(base_type(kind) + array_suffix(node), type_args(kind)), is_varargs=is_varargs(node), **flags)

    def declare_constructor(self, node, index):
        body = node.child_by_field_name("body")
        header = node.parent.parent if node.type == "compact_constructor_declaration" else node         # a compact one has the parameters of the record
        self.add_method(node, [body] if body is not None else [], index, CONSTRUCTOR, parameters(header), is_constructor=True, is_varargs=is_varargs(header),
                        **modifiers(node))

    def add_method(self, node, bodies, owner, name, params=(), returns=NO_TYPE_REF, **flags):
        slot = len(self.methods)
        self.methods.append(None)           # the classes declared inside the method come after it
        self.bodies.append((node, bodies))
        read = BodyReader(self, owner, slot, params)
        for b in bodies:
            read.visit(b)
        self.methods[slot] = MethodDecl(
            owner, name, tuple(p[1] for p in params), returns, type_params(node), bound_args(node), line_of(node), end_line(node),
            returns_null=read.returns_null, calls=tuple(read.calls), reads=tuple(read.reads), writes=tuple(read.writes), logs=tuple(read.logs),
            throws=read.throws, words=tuple(sorted(read.words)), **NO_FLAGS | flags)

    def constant_text(self, node):
        """Text of a string constant, written in one piece or as a sum; None for other expressions."""
        if node.type == "string_literal":
            return text_of(node)[1:-1]
        if node.type != "binary_expression" or node.child_by_field_name("operator").type != "+":
            return None
        if node.id not in self._constants:          # a long sum is asked for at every one of its parts
            right = self.constant_text(node.child_by_field_name("right"))
            left = self.constant_text(node.child_by_field_name("left")) if right is not None else None
            self._constants[node.id] = left + right if left is not None else None
        return self._constants[node.id]

    def class_name(self, node):
        """Full name of a class in a string constant, None for other expressions."""
        text = self.constant_text(node)
        return text if text and CLASS_NAME.fullmatch(text) else None

    def named_by_constants(self):
        """The last four fields of SourceFile."""
        found = QueryCursor(CONSTANTS).captures(self.root)
        literals = [(n, base_type(n.named_children[0])) for n in found.get("class", ()) if n.named_children]
        texts = {self.constant_text(n) for n in found.get("text", ())} - {None, ""}
        looks_up = any(n.text in METHOD_LOOKUPS for n in found.get("call", ()))
        in_annotations = {}
        for n, name in literals:
            if inside_annotation(n):
                in_annotations.setdefault(self.class_around(n), set()).add(name)
        return ({name for _, name in literals} | {t for t in texts if CLASS_NAME.fullmatch(t)},
                {t for t in texts if MEMBER_NAME.fullmatch(t)}, looks_up, in_annotations)

    def enum_name(self, constant):
        return simple_class_name(self.types[self.class_around(constant.parent)].name)

    def class_around(self, node):
        while node is not None:
            if node.type in TYPE_KINDS:
                return self.class_index.get(node.id, -1)
            if node.type == "class_body" and node.parent.id in self.class_index:
                return self.class_index[node.parent.id]
            node = node.parent
        return -1


def inside_annotation(node):
    while node is not None and node.type not in TYPE_KINDS and node.type != "block":
        if node.type == "annotation":
            return True
        node = node.parent
    return False


# ---------- the body of one method ----------
class BodyReader:
    """Collects the calls, uses of fields, log statements and words of one method, in the order in which the arguments come before the call."""

    def __init__(self, tree, owner, slot, params):
        self.tree, self.owner, self.slot = tree, owner, slot
        self.calls, self.reads, self.writes, self.logs, self.words = [], [], [], [], set()
        self.locals = {name: kind for name, kind, _ in params}
        self.throws, self.returns_null = 0, False

    def visit(self, node):
        handle = HANDLERS.get(node.type)
        if handle is None or not handle(self, node):
            for child in node.named_children:
                self.visit(child)

    def visit_all(self, nodes):
        for node in nodes:
            self.visit(node)

    def note_words(self, node):
        self.words.update(tokens(text_of(node)))
        return True

    # The handlers return True when the children of the node need no visit.
    def on_comment(self, node):
        return True

    def on_type(self, node):
        self.tree.declare_type(node, self.owner, self.slot)
        return True

    def on_local_variable(self, node):
        declarators = node.children_by_field_name("declarator")
        for d in declarators:
            value = d.child_by_field_name("value")
            if value is not None:
                self.visit(value)
        kind = node.child_by_field_name("type")
        declared = base_type(kind)
        self.note_words(kind)
        for d in declarators:
            name, value = d.child_by_field_name("name"), d.child_by_field_name("value")
            own = declared
            if declared in ("var", ""):
                own = base_type(value.child_by_field_name("type")) if value is not None and value.type == "object_creation_expression" else ""
            self.locals[text_of(name)] = own + array_suffix(d) if own else own
            self.note_words(name)
        return True

    def on_loop_variable(self, node):
        self.locals[text_of(node.child_by_field_name("name"))] = base_type(node.child_by_field_name("type"))

    def on_resource(self, node):
        """try (...) calls close() on it, nobody writes that call."""
        if node.child_by_field_name("name") is not None:
            self.on_loop_variable(node)
        self.visit_all(node.named_children)
        self.add_call(node, "close", 0, line_of(node))
        return True

    def on_pattern(self, node):
        parts = [c for c in without_comments(node) if c.type != "modifiers"]
        if len(parts) == 2 and parts[1].type == "identifier":
            self.locals[text_of(parts[1])] = "" if text_of(parts[0]) == "var" else base_type(parts[0])

    def on_record_pattern(self, node):
        """It takes the record apart with the accessors, nobody writes these calls."""
        self.add_call(node, COMPONENTS, 0, line_of(node))

    def on_instanceof(self, node):
        name = node.child_by_field_name("name")
        if name is not None:
            self.locals[text_of(name)] = base_type(node.child_by_field_name("right"))

    def on_catch_parameter(self, node):
        kinds = next((x.named_children for x in node.named_children if x.type == "catch_type"), None)
        self.locals[text_of(node.child_by_field_name("name"))] = base_type(kinds[0]) if kinds else ""
        return self.note_words(node)

    def on_lambda(self, node):
        params = node.child_by_field_name("parameters")
        for x in ([params] if params.type == "identifier" else params.named_children) if params is not None else ():
            if x.type == "identifier":
                self.locals[text_of(x)] = ""
            elif x.type == "formal_parameter":
                self.locals[text_of(x.child_by_field_name("name"))] = base_type(x.child_by_field_name("type"))
        body = node.child_by_field_name("body")
        if body is not None:
            self.visit(body)
        return True

    def on_call(self, node):
        receiver, name_node, args = node.child_by_field_name("object"), node.child_by_field_name("name"), arguments(node)
        name, line = text_of(name_node), line_of(name_node)
        if receiver is not None:
            self.visit(receiver)
        self.visit_all(args)
        if is_log_call(name, receiver):
            message = message_of(args)
            self.logs.append(LogStatement(log_level(name, args), message, line, receiver is not None and is_certain(node)))
            self.words.update(tokens(" ".join(p for p in message if p)))
            if receiver is None:            # log(x) may be a method of the class: a logger helper or a logarithm
                self.tree.logger_calls.add(node.id)
                self.add_call(node, name, len(args), line)
        else:
            self.add_call(node, name, len(args), line)
            self.words.update(tokens(name))
        return True

    def add_call(self, node, name, arity, line, target=None):
        self.tree.call_index[node.id] = len(self.calls)
        self.calls.append(CallSite(name, arity, line, target))

    def on_creation(self, node):
        kind, args = node.child_by_field_name("type"), arguments(node)
        name = base_type(kind)
        self.visit_all(args)
        self.add_call(node, CONSTRUCTOR, len(args), line_of(node))
        self.words.update(tokens(name))
        for body in node.named_children:
            if body.type == "class_body":
                self.calls.append(CallSite(ANONYMOUS_BODY, -1, line_of(node), len(self.tree.types)))
                self.tree.declare_anonymous(node, body, name, [type_args(kind)], self.owner, self.slot)
        return True

    def on_enum_constant(self, node):
        args = arguments(node)
        self.visit_all(args)
        self.add_call(node, CONSTRUCTOR, len(args), line_of(node))
        return True

    def on_constructor_call(self, node):
        args = arguments(node)
        self.visit_all(args)
        self.add_call(node, CONSTRUCTOR, len(args), line_of(node), node.child_by_field_name("constructor").type)
        return True

    def on_method_reference(self, node):
        parts = node.named_children
        if parts:
            if parts[0].type != "super":
                self.visit(parts[0])
            name = text_of(parts[-1]) if len(parts) > 1 else CONSTRUCTOR
            self.add_call(node, name, -1, line_of(node))
            self.words.update(tokens(name))
        return True

    def on_throw(self, node):
        self.throws += bool(node.named_children) and node.named_children[0].type == "object_creation_expression"

    def on_return(self, node):
        self.returns_null |= bool(node.named_children) and node.named_children[0].type == "null_literal"

    def on_assignment(self, node):
        left = node.child_by_field_name("left")
        self.visit(node.child_by_field_name("right"))
        self.write(left)
        if node.child_by_field_name("operator").type != "=":
            self.read(left)
        return True

    def on_update(self, node):
        if node.named_children:
            self.write(node.named_children[0])
            self.read(node.named_children[0])
        return bool(node.named_children)

    # ---------- fields ----------
    def owner_of(self, node):
        """Object whose field is used: '' this, '^' super, 'T:x' an object of type x, '?x' the field x, '!' unknown."""
        if node is None or node.type == "this":
            return ""
        kind = node.type
        if kind == "super":
            return "^"
        if kind == "identifier":
            name = text_of(node)
            if name in self.locals:
                return "T:" + self.locals[name] if self.locals[name] else "!"
            return "?" + name
        if kind == "field_access":
            holder, name = node.child_by_field_name("object"), text_of(node.child_by_field_name("field"))
            if holder.type == "this":
                return "?" + name
            text = text_of(node)
            is_type = holder.type in ("identifier", "field_access") and (name[:1].isupper() or name[:1] == "$") and re.fullmatch(r"[\w.$]+", text)
            return "T:" + text if is_type else "!"
        if kind in ("object_creation_expression", "cast_expression"):
            return "T:" + base_type(node.child_by_field_name("type"))
        if kind == "parenthesized_expression" and node.named_children:
            return self.owner_of(inner(node))
        if kind == "array_access":
            array = self.owner_of(node.child_by_field_name("array"))
            return array[:-2] if array.endswith("[]") else "!"
        return "T:String" if kind in ("string_literal", "binary_expression") else "!"

    def field_named(self, node):
        """(owner, name) when the node can be a field."""
        if node.type == "identifier":
            name = text_of(node)
            return None if name in self.locals else ("", name)
        if node.type == "field_access":
            return self.owner_of(node.child_by_field_name("object")), text_of(node.child_by_field_name("field"))
        return None

    def read(self, node):
        """Record the use of a field. Returns whether everything inside the node is recorded."""
        field = self.field_named(node)
        if node.type == "identifier":
            self.note_words(node)
        if field is None:
            return False
        self.reads.append(field)
        self.words.update(tokens(field[1]))
        owner = node.child_by_field_name("object") if node.type == "field_access" else None
        if owner is not None and owner.type == "identifier":
            self.read(owner)
        return owner is None or owner.type in ("this", "super", "identifier")

    def on_identifier(self, node):
        self.read(node)
        return True

    def write(self, node):
        while node.type == "array_access":
            self.visit(node.child_by_field_name("index"))
            node = node.child_by_field_name("array")
            if node.type not in ("identifier", "field_access", "array_access"):         # a()[0] = x calls a
                self.visit(node)
        if node.type == "field_access" and node.child_by_field_name("object").type not in ("this", "super", "identifier"):
            self.visit(node.child_by_field_name("object"))
        field = self.field_named(node)
        if field is not None:
            self.writes.append(field)
            self.words.update(tokens(field[1]))


HANDLERS = {
    **dict.fromkeys(COMMENTS, BodyReader.on_comment), **dict.fromkeys(TYPE_KINDS, BodyReader.on_type),
    "local_variable_declaration": BodyReader.on_local_variable, "enhanced_for_statement": BodyReader.on_loop_variable, "resource": BodyReader.on_resource,
    "type_pattern": BodyReader.on_pattern, "record_pattern_component": BodyReader.on_pattern, "record_pattern": BodyReader.on_record_pattern,
    "instanceof_expression": BodyReader.on_instanceof, "catch_formal_parameter": BodyReader.on_catch_parameter, "lambda_expression": BodyReader.on_lambda,
    "method_invocation": BodyReader.on_call, "object_creation_expression": BodyReader.on_creation, "enum_constant": BodyReader.on_enum_constant,
    "explicit_constructor_invocation": BodyReader.on_constructor_call, "method_reference": BodyReader.on_method_reference,
    "throw_statement": BodyReader.on_throw, "return_statement": BodyReader.on_return, "assignment_expression": BodyReader.on_assignment,
    "update_expression": BodyReader.on_update, "field_access": BodyReader.read, "identifier": BodyReader.on_identifier,
    "string_literal": BodyReader.note_words, "type_identifier": BodyReader.note_words,
}
