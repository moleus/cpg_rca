"""Make a program that shows an error as small as possible while the error stays.

An error is {"what": "lost", "mark": k, "way": w, "from": [k0, w0]}: the mark changes the LOG line and its method is not in the slice,
or {"what": "dead", "id": n, "from": [k0, w0], "absent": "none" or "all"}: the method with the probe enter(n) runs and pruning removes it."""

import re
import sys
import time

import gen
import more                                                             # noqa: F401
from javafacts import LANG
from tree_sitter import Parser

PARSER = Parser(LANG)
STATEMENTS = {"block", "switch_block_statement_group", "constructor_body", "static_initializer"}
HOLDERS = {"class_body", "interface_body", "enum_body", "enum_body_declarations", "record_body"}
EXPRESSIONS = {"method_invocation", "object_creation_expression", "binary_expression", "ternary_expression", "parenthesized_expression", "cast_expression", "unary_expression",
               "switch_expression", "lambda_expression", "array_access", "field_access", "assignment_expression", "array_creation_expression", "identifier", "string_literal",
               "decimal_integer_literal", "true", "false", "method_reference", "instanceof_expression", "update_expression", "decimal_floating_point_literal",
               "character_literal", "null_literal", "this"}
SMALL = {"identifier", "string_literal", "decimal_integer_literal", "true", "false", "null_literal", "this", "character_literal", "decimal_floating_point_literal"}


def text(n):
    return n.text.decode()


def walk(n):
    stack = [n]
    while stack:
        x = stack.pop()
        yield x
        stack.extend(reversed(x.named_children))


def value_of(s, m):
    """End of the call zz.P.x(k, E) that the match m opens, and E."""
    i, depth, quote = m.end(), 1, ""
    while depth:
        ch = s[i]
        if quote:
            i += ch == "\\"
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        i += 1
    return i, s[m.end():i - 1]


CHANGE = {"i": ("(%s + 1)", "(%s * 2 + 11)", "(-%s - 7)"), "z": ("!%s",) * 3, "s": ('(%s + "~")', '(%s + "").substring(0, 0)', '("#" + %s)'),
          "c": ("(char) (%s + 1)", "(char) (%s ^ 32)", "'q'"), "o": ("null",) * 3}
CHANGE["j"] = CHANGE["d"] = CHANGE["i"]


def keep_only(s, mark, enter, base=None):
    """The probed text with one mark and one probe of a method; the change of the base becomes a part of the program."""
    s = re.sub(r"zz\.P\.enter\((\d+)\); ?", lambda m: m.group() if int(m.group(1)) == enter else "", s)
    s = re.sub(r"if \(zz\.P\.on\((\d+)\)\) ([^\n]*)", lambda m: m.group() if int(m.group(1)) == mark else ";" if base and int(m.group(1)) == base[0] else m.group(2), s)
    while True:
        ms = [m for m in re.finditer(r"zz\.P\.([ijzscdo]|init)\((\d+), ", s) if int(m.group(2)) not in ((mark,) if m.group(1) != "init" else (enter,))]
        if not ms:
            return s
        m = ms[-1]
        end, e = value_of(s, m)
        solid = re.fullmatch(r"[\w.]+|\"\w*\"", e)
        new = e if solid else "(" + e + ")"
        if base and int(m.group(2)) == base[0] and m.group(1) != "init":
            new = CHANGE[m.group(1)][base[1]] % new if "%s" in CHANGE[m.group(1)][base[1]] else CHANGE[m.group(1)][base[1]]
        s = s[:m.start()] + new + s[end:]


class Shrinker:
    def __init__(self, files, error, server, make, until):
        """make(files) reads a program: fuzz.Program."""
        self.server, self.make, self.until = server, make, until
        self.error, self.tried, self.asked = error, set(), 0
        mark, enter = error.get("mark"), error.get("id")
        base = error["from"] if error["from"][0] >= 0 else None
        self.files = {p: keep_only(s, mark, enter, base) for p, s in files.items()}

    def fails(self, files, equal=False):
        """Is the error still there?"""
        files = {p: gen.watch(s) for p, s in files.items()}
        key = hash(tuple(sorted(files.items())))
        if key in self.tried and not equal:
            return False
        self.tried.add(key)
        try:
            q = self.make(files)
        except Exception:
            return False
        if q.log is None or q.log[0] is None:
            return False
        import prune
        from javafacts import M_NAME
        e = self.error
        if e["what"] == "extra":
            if e["method"] not in {q.name(m) for m in q.slice() if not isinstance(m, tuple)}:
                return False
            self.asked += 1
            return self.server.ask(q.main, {}, q.probed, [], 1)[0] == "OK"
        if e["what"] == "lost":
            g = next((g for g, ks in q.marks.items() if e["mark"] in ks), None)
            if g is None or g in q.slice() or g in q.slice(limit=1e9, budget=10 ** 9):
                return False
            plan = [[e["mark"]]]
        else:
            m = q.enters.get(e["id"])
            if m is None:
                return False
            plan = []
        self.asked += 1
        status, answer = self.server.ask(q.main, q.plain if equal else {}, q.probed, plan, 1)
        if status != "OK":
            return False
        if e["what"] == "lost":
            x = answer[1].split(";")[0].split(":")
            return x[0] != "-" and x[2] in ("value", "throw")
        live = {q.enters[int(k)] for k in answer[2].split(";")[0].split("=")[1].split(",") if k and int(k) in q.enters}
        main = next(m for m in range(q.snap.n) if q.snap.m(m)[M_NAME] == "main" and q.snap.path(m)[:-5].replace("/", ".") == q.main)
        absent = [x for x in range(q.snap.n) if x not in live and x in q.observable] if e.get("absent") == "all" else ()
        return m in live and m not in prune.possible(q.graph, [main], absent)

    def attempt(self, path, edits):
        """edits: [(start byte, end byte, new text)]"""
        data = self.files[path].encode()
        for a, b, new in sorted(edits, reverse=True):
            data = data[:a] + new.encode() + data[b:]
        s = re.sub(r"\n[ \t]*(?=\n)", "", data.decode())
        return self.use({**self.files, path: s})

    def use(self, files):
        if files != self.files and time.time() < self.until and self.fails(files):
            self.files = files
            return True
        return False

    def tree(self, path):
        return PARSER.parse(self.files[path].encode()).root_node

    def run(self):
        if not self.fails(self.files):
            return None
        size = None
        while size != self.files and time.time() < self.until:
            size = dict(self.files)
            for p in sorted(self.files, key=lambda p: -len(self.files[p])):
                if len(self.files) > 1 and "// LOG" not in self.files[p]:
                    self.use({k: v for k, v in self.files.items() if k != p})
            for step in (self.members, self.statements, self.unwrap, self.expressions, self.parameters, self.heads):
                for p in list(self.files):
                    step(p)
            self.join()
        return self.files

    def chunks(self, p, lists):
        """Delete parts of lists of nodes: big parts first."""
        done = False
        for index in range(10 ** 6):
            ls = lists(self.tree(p))
            if index >= len(ls):
                return done
            size = len(ls[index])
            while size and time.time() < self.until:
                at = 0
                while True:
                    ls = lists(self.tree(p))
                    if index >= len(ls) or at >= len(ls[index]):
                        break
                    part = ls[index][at:at + size]
                    if self.attempt(p, [(part[0].start_byte, part[-1].end_byte, "")]):
                        done = True
                    else:
                        at += size
                size //= 2

    def members(self, p):
        self.chunks(p, lambda root: [n.named_children for n in walk(root) if n.type in HOLDERS and n.named_children])
        self.chunks(p, lambda root: [[n] for n in root.named_children if n.type.endswith("_declaration") and n.type != "package_declaration"])

    def statements(self, p):
        self.chunks(p, lambda root: [n.named_children for n in walk(root) if n.type in STATEMENTS | {"switch_block"} and n.named_children])

    def each(self, p, options):
        """options(node) gives lists of edits; after a success the same place is tried again."""
        i = 0
        while time.time() < self.until:
            nodes = list(walk(self.tree(p)))
            if i >= len(nodes):
                return
            if not any(self.attempt(p, e) for e in options(nodes[i])):
                i += 1

    def unwrap(self, p):
        def options(n):
            if n.type in ("if_statement", "for_statement", "while_statement", "do_statement", "enhanced_for_statement", "try_statement", "try_with_resources_statement",
                          "synchronized_statement", "labeled_statement", "switch_expression", "block"):
                if n.type == "block" and n.parent.type != "block":
                    return
                for b in ([n] if n.type == "block" else []) + [x for c in n.named_children for x in ([c] if not c.type.endswith("_clause") else [c.named_children[-1]])]:
                    if b.type == "block":
                        yield [(n.start_byte, n.end_byte, text(b)[1:-1].strip() or ";")]
                    elif b.type.endswith("_statement"):
                        yield [(n.start_byte, n.end_byte, text(b))]
                    if b.type == "switch_block":
                        for g in b.named_children:
                            yield [(n.start_byte, n.end_byte, "\n".join(text(x) for x in g.named_children if x.type not in ("switch_label", "break_statement")))]
                for c in n.named_children:
                    if c.type.endswith("_clause"):
                        yield [(c.start_byte, c.end_byte, "")]
                alt = n.child_by_field_name("alternative")
                if alt is not None:
                    yield [(n.child_by_field_name("consequence").end_byte, alt.end_byte, "")]
        self.each(p, options)

    def expressions(self, p):
        def options(n):
            if n.type not in EXPRESSIONS or n.parent.type in ("import_declaration", "package_declaration", "scoped_identifier") or "zz.P" in text(n)[:5]:
                return
            for f in ("name", "field"):
                x = n.parent.child_by_field_name(f)
                if x is not None and x.id == n.id:
                    return
            if n.type not in SMALL:
                near = [c for a in n.named_children for c in [a] + a.named_children + [b for x in a.named_children for b in x.named_children]]
                if "zz.P." in text(n):
                    near = [x for x in walk(n) if "zz.P." in text(x)][1:]
                for c in near:
                    if c.type in EXPRESSIONS:
                        yield [(n.start_byte, n.end_byte, text(c))]
                if n.type == "lambda_expression":
                    b = n.child_by_field_name("body")
                    if b.type == "block" and b.named_children and b.named_children[-1].type == "return_statement" and b.named_children[-1].named_children:
                        yield [(b.start_byte, b.end_byte, text(b.named_children[-1].named_children[0]))]
            if n.type not in ("true", "false", "null_literal", "decimal_integer_literal", "string_literal") and "zz.P." not in text(n):
                for new in ("0", '""', "true"):
                    yield [(n.start_byte, n.end_byte, new)]
        self.each(p, options)

    def parameters(self, p):
        """Remove a parameter with the arguments of all calls."""
        for name in dict.fromkeys(text(n.child_by_field_name("name")) for n in walk(self.tree(p)) if n.type in ("method_declaration", "constructor_declaration")):
            i = 0
            while time.time() < self.until and i < 4:
                files, found = dict(self.files), False
                for q in self.files:
                    cuts = []
                    for n in walk(self.tree(q)):
                        a = None
                        if n.type in ("method_declaration", "constructor_declaration") and text(n.child_by_field_name("name")) == name:
                            a = n.child_by_field_name("parameters")
                            found |= i < len(a.named_children)
                        elif n.type == "method_invocation" and text(n.child_by_field_name("name")) == name or n.type == "object_creation_expression" and text(
                                n.child_by_field_name("type")).split("<")[0].split(".")[-1] == name:
                            a = n.child_by_field_name("arguments")
                        if a is not None and i < len(a.named_children):
                            kids = a.named_children
                            cuts.append((kids[i].start_byte, kids[i + 1].start_byte) if i + 1 < len(kids) else (kids[i - 1].end_byte if i else kids[i].start_byte, kids[i].end_byte))
                    data = self.files[q].encode()
                    last = 10 ** 9
                    for a, b in sorted(cuts, reverse=True):
                        if b <= last:
                            data, last = data[:a] + data[b:], a
                    files[q] = data.decode()
                if not found:
                    break
                if not self.use(files):
                    i += 1

    def heads(self, p):
        def options(n):
            if n.type in ("modifiers", "superclass", "super_interfaces", "extends_interfaces", "throws", "permits"):
                if n.type == "modifiers":
                    words = text(n).split()
                    for w in words:
                        yield [(n.start_byte, n.end_byte, " ".join(x for x in words if x != w))]
                else:
                    yield [(n.start_byte, n.end_byte, "")]
            if n.type == "local_variable_declaration":
                v = n.child_by_field_name("declarator").child_by_field_name("value")
                if v is not None and v.type in ("method_invocation", "object_creation_expression"):
                    yield [(n.start_byte, n.end_byte, text(v) + ";")]
        self.each(p, options)

    def join(self):
        """One file without a package."""
        if len(self.files) == 1 and "package " not in next(iter(self.files.values())):
            return
        main = next(p for p, s in self.files.items() if "void main(String[] args)" in s)
        parts, imports = [], set()
        for p in [main] + [p for p in self.files if p != main]:
            s = self.files[p]
            imports |= {x for x in re.findall(r"^import [^\n]*;", s, re.M) if x.startswith("import java.")}
            s = re.sub(r"^(import|package) [^\n]*;\n*", "", s, flags=re.M)
            parts.append(s if p == main else re.sub(r"^public ", "", s, count=1, flags=re.M))
        self.use({main.split("/")[-1]: "\n".join(sorted(imports) + parts)})


def shape(files):
    """The program without its names and constants: equal shapes are the same error."""
    names, out = {}, []
    for w in re.findall(r"[A-Za-z_]\w*|\d+L?|\"[^\"]*\"|[^\s\w]", "\n".join(gen.plain(s) for _, s in sorted(files.items()))):
        if w[0] == '"':
            w = '""'
        elif w[0].isdigit():
            w = "0"
        elif w not in KNOWN:
            w = names.setdefault(w, "n%d" % len(names))
        out.append(w)
    return " ".join(out)


KNOWN = set("""package import class interface enum record extends implements public private protected static final abstract return if else for while do switch case default
break continue try catch finally throw new this super void int long boolean char double var instanceof yield synchronized assert true false null String Integer Long Boolean Override
System out println printf main args java util function stream""".split()) | set(gen.WHERE)
