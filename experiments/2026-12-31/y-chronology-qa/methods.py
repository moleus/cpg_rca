"""Static checks for a small sample of modified production Java files."""
from dataclasses import dataclass
from difflib import SequenceMatcher
from io import BytesIO
import re
from zipfile import ZipFile

from tree_sitter import Language, Parser
import tree_sitter_java
from audit import check

PARSER = Parser(Language(tree_sitter_java.language()))


@dataclass(frozen=True)
class Method:
    owner: tuple
    name: str
    params: bytes
    start: int
    end: int
    lines: bytes

    def key(self):
        return self.owner, self.name, self.params


def spans(raw):
    """Zero-based line spans, inclusive. Use exact method lines for the N check."""
    lines = raw.split(b"\n")
    root = PARSER.parse(raw).root_node
    check(not root.has_error, "invalid Java parse")
    stack = [(root, ())]
    while stack:
        node, owner = stack.pop()
        if node.type in {"class_declaration", "interface_declaration", "enum_declaration",
                         "record_declaration"}:
            owner += (node.child_by_field_name("name").text,)
        if node.type in {"constructor_declaration", "method_declaration"}:
            if node.child_by_field_name("body") is None:
                continue
            start, end = node.start_point.row, node.end_point.row
            yield Method(owner, node.child_by_field_name("name").text.decode(),
                         node.child_by_field_name("parameters").text, start, end,
                         b"\n".join(lines[start:end+1]))
        stack.extend((child, owner) for child in node.named_children)


def changed(raw, old, new, offset=0):
    """Resolve edited old lines and both sides of pure insertions."""
    methods = list(spans(raw))
    changes = set()

    def code(line):
        return line.strip() and not line.lstrip().startswith((b"//", b"/*", b"*", b"import "))

    for op, i, j, k, end in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        indices = [p for p in range(i, j) if code(old[p])]
        if not indices and not any(code(x) for x in new[k:end]):
            continue
        for line in indices or [i-1]:
            left = offset + line
            right = left if indices else offset + j
            matches = [m for m in methods if m.start <= left and right <= m.end]
            if matches:
                changes.add(min(matches, key=lambda m: m.end-m.start))
    return changes


def patch_parts(text):
    """Small-sample contract. Exactly one hunk in one production file."""
    path = None
    chunks = []
    it = iter(text.split("\n"))
    for line in it:
        if line.startswith("--- "):
            path = line[4:].split("\t")[0]
            other = next(it)
            check(other.startswith("+++ ") and other[4:].split("\t")[0] == path, "path drift")
        elif line.startswith("@@ "):
            header = re.match(r"@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@", line)
            check(header and path, "unsupported patch")
            a, b = map(int, header.groups("1"))
            old, new = [], []
            while len(old) < a or len(new) < b:
                row = next(it)
                check(row and row[0] in " +-", "bad hunk")
                if row[0] != "+":
                    old.append(row[1:].encode())
                if row[0] != "-":
                    new.append(row[1:].encode())
            check(len(old) == a and len(new) == b, "hunk size mismatch")
            if "src/main/java/" in path and path.endswith(".java"):
                chunks.append((path, old, new))
    check(len(chunks) == 1, "sample requires one production hunk")
    return chunks[0]


def locate(lines, part):
    return [i for i, line in enumerate(lines) if line == part[0] and lines[i:i+len(part)] == part]


def transition(raw, final, old, new):
    before, after = raw.splitlines(), final.splitlines()
    offsets = locate(before, old)
    check(len(offsets) == 1, "no unique old context")
    match = not locate(before, new) and not locate(after, old) and len(locate(after, new)) == 1
    targets = changed(raw, old, new, offsets[0])
    check(len(targets) == 1, "expected a single proposed method")
    return match, targets.pop()


def replay(engine, tree, query, current, expected_size):
    """Only the old release and report text go into the ranker."""
    with BytesIO() as data:
        with ZipFile(data, "w") as archive:
            for path, body in sorted(tree.items()):
                archive.writestr("source/src/main/java/" + path, body)
        universe, _ = engine.corpus(data)
    check(len(universe) == expected_size, "J universe mismatch")
    initial = engine.rank(universe, query)["order"]
    later = engine.rank(universe, current)["order"] if current != query else initial
    return universe, initial, later


def positions(prediction, path, target):
    universe, initial, later = prediction
    hits = [i for i, m in enumerate(universe) if m.file == "src/main/java/" + path
            and m.start == target.start+1 and m.end == target.end+1 and m.name == target.name]
    check(len(hits) == 1, "unresolved method index")
    index = hits[0]
    return [{arm: ids.index(index)+1 if index in ids else 51 for arm, ids in orders.items()}
            for orders in (initial, later)]
