import re
from collections import defaultdict

import numpy as np
import tree_sitter as ts
import tree_sitter_java

JAVA = ts.Language(tree_sitter_java.language())
METHODS = ts.Query(JAVA, "[(method_declaration) (constructor_declaration)] @m")
FRAME = re.compile(r"([\w$]+)\.([\w$<>]+)\(([\w$]+)\.java:\d+\)$")
OPS = ("stack", "tabs", "namespace", "bytes", "uri123", "uri125")
ARMS = ("owner", "method", "operator", "joint", "rotate")


def triggers(obs):
    logs, headers, frames = obs
    text = "\n".join([*logs, *headers])
    flags = set()
    if "EmptyStackException" in text:
        flags.add("stack")
    if re.search(r"(?:ClassNotFoundException|could not find or load main class)\s*:?\s*-", text, re.IGNORECASE):
        flags.add("tabs")
    if "DOMException" in text and re.search("namespace", text, re.IGNORECASE):
        flags.add("namespace")
    if re.search(r"(?:cannot be cast to|cannot be cast to class)\s+(?:class\s+)?\[B\b", text):
        flags.add("bytes")
    if re.search(r"(?:invalid|illegal|malformed|unescaped) (?:uri|url|char)", text, re.IGNORECASE):
        for char in "{}":
            if re.search(r"https?://\S*" + re.escape(char), text, re.IGNORECASE):
                flags.add("uri" + str(ord(char)))
    names = set()
    for line in frames:
        match = FRAME.search(line)
        if not match:
            continue
        cls, name, stem = match.groups()
        inner = cls.rsplit("$", 1)[-1]
        if "$" in cls and inner and not inner[0].isdigit() and "$" not in name:
            names.add((stem, inner, inner if name == "<init>" else name))
    return flags, names


def check_probes(rows):
    if sorted((r["operator"], r["failed"], r["control"]) for r in rows) != sorted(
            (kind, "1", "0") for kind in OPS):
        raise ValueError("invalid JVM controls")


def owners(raw):
    root = ts.Parser(JAVA).parse(re.sub(rb"\r\n?", b"\n", raw)).root_node
    result = defaultdict(list)
    for node in ts.QueryCursor(METHODS).captures(root).get("m", []):
        name = node.child_by_field_name("name")
        parent = node.parent.parent
        owner = parent.child_by_field_name("name") if parent else None
        if not name or not owner or node.has_error or parent.type not in {
                "class_declaration", "record_declaration", "interface_declaration", "enum_declaration"}:
            continue
        key = (node.start_point.row + 1, node.end_point.row + 1, name.text.decode("utf8", "replace"))
        result[key].append(owner.text.decode("utf8", "replace"))
    return result


TOKEN = re.compile(r'''//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*' ''', re.DOTALL | re.VERBOSE)
BOUND = re.compile(r"\bif\s*\(\s*(\w+)\s*<\s*(0[xX][\dA-Fa-f]+|\d+)((?:\s*\|\|\s*\1\s*==\s*(?:0[xX][\dA-Fa-f]+|\d+))+)\s*\)\s*\{?\s*\w+\s*\.\s*append\s*\(\s*'%'\s*\)")


def operator(flags, body):
    if not flags:
        return 0
    code = TOKEN.sub(lambda m: " " if m[0].startswith("/") else m[0], body)
    blank = TOKEN.sub(" ", code)
    bits = 0
    size = r"\b\w*stack\w*size\s*\(\s*\)\s*>\s*0\b|\bstack\s*\.\s*size\s*\(\s*\)\s*>\s*0\b"
    if ("stack" in flags and re.search(size, blank, re.IGNORECASE)
            and re.search(r"\b(?:restore\w*|pop)\s*\(", blank, re.IGNORECASE)):
        bits |= 1
    if ("tabs" in flags and "\\t" not in code
            and all(re.search(r'\.replace\s*\(\s*"\\' + c + r'"\s*,\s*" "\s*\)', code) for c in "nr")):
        bits |= 2
    if "namespace" in flags and re.search(r"\.createElementNS\s*\(\s*null\s*,", blank):
        bits |= 4
    if "bytes" in flags and re.search(r"\(\s*byte\s*\[\s*]\s*\)\s*[\w(]", blank):
        bits |= 8
    for j, flag in enumerate(OPS[4:], 4):
        if flag in flags:
            c = int(flag[3:])
            for m in BOUND.finditer(code):
                numbers = [m[2], *re.findall(r"==\s*(0[xX][\dA-Fa-f]+|\d+)", m[3])]
                if any(re.match("^0[0-9]", n) for n in numbers):
                    continue
                floor, *other = (int(n, 0) for n in numbers)
                if c >= floor and c not in other:
                    bits |= 1 << j
    return bits


def signals(rows, direct, source, flags, names):
    groups = defaultdict(list)
    by_name = defaultdict(set)
    for stem, cls, name in names:
        by_name[name].add((stem, cls))
    for i, row in enumerate(rows):
        if len(row) != 25 or row[0] or row[3] not in ("0", "1") or row[15] not in ("0", "1", "2", "3"):
            raise ValueError("inventory")
        if i >= direct:
            if not row[1].startswith("u"):
                raise ValueError("tail")
            continue
        if row[1] != str(i + 1):
            raise ValueError("order")
        if (names or flags) and row[3] == "1":
            path, tail = row[2].rsplit(":", 1)
            span, name = tail.split(" ", 1)
            lo, hi = map(int, span.split("-"))
            groups[path].append((i, lo, hi, name))
    if not 0 <= direct <= len(rows):
        raise ValueError("count")
    hits = defaultdict(set)
    labels = np.zeros(len(rows), dtype=np.uint8)
    mask = np.zeros_like(labels)
    valid = []
    bad = 0
    for path, group in groups.items():
        raw = source[path]
        lines = re.split(r"\r\n?|\n", raw.decode("utf8", "replace"))
        stem = path.rsplit("/", 1)[-1].removesuffix(".java")
        index = None
        for i, lo, hi, name in group:
            if not 0 < lo <= hi <= len(lines):
                bad += 1
                continue
            if name in by_name:
                if index is None:
                    index = owners(raw)
                values = index[lo, hi, name]
                for old, cls in by_name[name]:
                    if old != stem:
                        labels[i] = 1
                    if values == [cls]:
                        hits[old, cls, name].add((i, old != stem))
            if row_open := (rows[i][15] == "0"):
                valid.append(i)
            if flags and row_open:
                mask[i] = operator(flags, "\n".join(lines[lo - 1:hi]))
    owner = np.zeros_like(labels)
    for options in hits.values():
        if len(options) == 1:
            i, moved = next(iter(options))
            if moved:
                owner[i] = 1
    valid.sort()
    ix = np.array(valid, dtype=int)
    pool = np.zeros_like(labels)
    pool[ix] = 1
    method = labels * pool
    owner *= pool
    operation = (mask > 0).astype(np.uint8)
    joint = owner + operation
    control = np.zeros_like(labels)
    control[ix] = np.roll(joint[ix], len(ix) // 2)
    return dict(zip(ARMS, (owner, method, operation, joint, control), strict=True)), mask, len(ix), bad


def reorder(base, marks):
    from whole.path_mass import worst

    n = len(base)
    assert base.shape == marks.shape == (n,) and np.all((0 < base) & (base <= n))
    assert np.all((0 <= marks) & (marks <= 2))
    tier = np.where(base <= 6, 0, 3 - marks.astype(np.int64))
    return worst(-(tier * (n + 1) + base)).astype("<i4")
