"""Conservative, case-sensitive structural labels for two Java source trees."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from tree_sitter import Language, Parser
import tree_sitter_java


JAVA = Language(tree_sitter_java.language())
TYPES = {"class_declaration", "record_declaration", "interface_declaration",
         "enum_declaration", "annotation_type_declaration"}
METHODS = {"method_declaration", "constructor_declaration", "compact_constructor_declaration"}
COMMENTS = {"line_comment", "block_comment"}
PRIMITIVES = set("byte short int long char boolean float double".split())
# Lexical conventions for ordinary source, not a classpath or a Java resolver.
LANG = set("String Object Boolean Byte Character Short Integer Long Float Double Number "
           "Void Class CharSequence Throwable Exception RuntimeException".split())


def text(node):
    return node.text.decode("utf8")


def leaves(node, omit=()):
    if node is None or node.type in COMMENTS or node.type in omit:
        return
    if not node.child_count or node.type in ("string_literal", "character_literal"):
        yield node
    else:
        for child in node.children:
            yield from leaves(child, omit)


def compact(node, omit=()):
    return "".join(map(text, leaves(node, omit)))


def location(node):
    return [node.start_point.row + 1, node.start_point.column,
            node.end_point.row + 1, node.end_point.column]


def parameters(method, imports, stars, variables):
    full, erased, problems = [], [], set()
    params = method.child_by_field_name("parameters")
    if params is None:
        return (), (), {"unsupported_parameters"}
    for param in params.named_children:
        if param.type in COMMENTS or param.type == "receiver_parameter":
            continue
        if param.type not in ("formal_parameter", "spread_parameter"):
            problems.add("unsupported_parameters")
            continue
        varargs = param.type == "spread_parameter"
        typ = param.child_by_field_name("type")
        if varargs:
            typ = next((n for n in param.named_children if n.type not in
                        COMMENTS | {"modifiers", "variable_declarator"}), None)
        if typ is None:
            problems.add("unsupported_parameters")
            continue
        dims = "[]" if varargs else compact(param.child_by_field_name("dimensions"))
        raw = compact(typ, {"type_arguments"}) + dims
        declared = compact(typ) + dims
        root = raw.split(".")[0].split("[")[0]
        if "@" in declared:
            problems.add("annotated_type")
        if root in variables:
            # Never guess Object for a type variable whose bound might differ.
            problems.add("type_variable")
        elif root in imports:
            if len(imports[root]) != 1:
                problems.add("ambiguous_import")
            else:
                raw = next(iter(imports[root])) + raw[len(root):]
        elif root in PRIMITIVES or ("." in raw and root[:1].islower()):
            pass
        elif stars:
            problems.add("wildcard_import")
        elif root in LANG:
            raw = "java.lang." + raw
        else:
            problems.add("unresolved_type")
        full.append(declared)
        erased.append(raw)
    return tuple(full), tuple(erased), problems


@dataclass
class Method:
    path: str
    owner: str
    name: str
    full: tuple
    erased: tuple
    node: object
    body: object
    issues: set

    @property
    def key(self):
        return self.owner, self.name, self.erased

    @property
    def identifier(self):
        line, col, _, _ = location(self.node)
        return f"{self.path}|{self.owner}#{self.name}({','.join(self.erased)})@{line}:{col}"

    @property
    def tokens(self):
        return list(leaves(self.body))

    def export(self):
        return dict(id=self.identifier, path=self.path, owner=self.owner, name=self.name,
                    declared=self.full, erased=self.erased, span=location(self.node),
                    body_span=location(self.body) if self.body else None,
                    uncertainties=sorted(self.issues))


def parse(path, source):
    data = source.encode("utf8")
    root = Parser(JAVA).parse(data).root_node
    if root.has_error:
        raise ValueError("syntax")
    if b"\\u" in data:
        raise ValueError("unicode_escape")
    package, imports, stars = "", defaultdict(set), False
    for node in root.named_children:
        if node.type == "package_declaration":
            package = compact(node.named_children[-1]) + "."
        if node.type == "import_declaration":
            target = compact(node)[len("import"):-1]
            if target.endswith(".*") or any(c.type == "static" for c in node.children):
                stars = True
            else:
                imports[target.rsplit(".", 1)[-1]].add(target)
    found = []

    def walk(node, names=(), variables=frozenset(), local=False):
        if node.type in TYPES | METHODS:
            tp = node.child_by_field_name("type_parameters")
            if tp:
                variables = variables | {
                    text(child) for t in tp.named_children for child in t.named_children
                    if child.type == "type_identifier"}
        if node.type in TYPES:
            if node.parent.type not in {"program", "class_body", "enum_body_declarations",
                                        "interface_body", "annotation_type_body"}:
                local = True
            names += (text(node.child_by_field_name("name")),)
        if node.type == "class_body" and node.parent.type in {
                "object_creation_expression", "enum_constant"}:
            local = True
            names += ("?anon" + str(location(node)[0]),)
        if node.type in METHODS:
            args, erased, issues = parameters(node, imports, stars, variables)
            if local or not names:
                issues.add("local_or_anonymous")
            name = text(node.child_by_field_name("name")) if node.type == "method_declaration" else "<init>"
            body = node.child_by_field_name("body")
            method = Method(path, package + "$".join(names), name, args, erased, node, body, issues)
            found.append(method)
            # Do not let a local declaration inherit the enclosing method's ID.
            if body and any(c.type in TYPES or c.type == "class_body" for c in descendants(body)):
                issues.add("nested_class")
            local = True
        for child in node.named_children:
            walk(child, names, variables, local)

    walk(root)
    outside = tuple(map(text, leaves(root, METHODS)))
    return found, outside


def descendants(node):
    for child in node.named_children:
        yield child
        yield from descendants(child)


def edits(left, right):
    return [dict(op=op, before=[a, b], after=[c, d])
            for op, a, b, c, d in SequenceMatcher(None, left, right, autojunk=False).get_opcodes()
            if op != "equal"]


def insertions(a, b):
    """If all old tokens survive in order, show one anchored alignment."""
    if len(b) <= len(a) or len(a) < 2 or a[0] != "{" or a[-1] != "}":
        return None
    i, gaps = 1, []
    for j in range(1, len(a)):
        start = i
        if j == len(a) - 1:
            i = len(b) - 1
        else:
            while i < len(b) - 1 and a[j] != b[i]:
                i += 1
        if i >= len(b) or a[j] != b[i] or (j < len(a) - 1 and i == len(b) - 1):
            return None
        if i > start:
            gaps.append(dict(op="insert", before=[j, j], after=[start, i]))
        i += 1
    return gaps or None


def evidence(old, new):
    before, after = old.tokens, new.tokens
    a, b = list(map(text, before)), list(map(text, after))
    if a == b:
        return "unchanged", []
    gaps = insertions(a, b)
    delta = gaps or edits(a[1:-1], b[1:-1])
    if not gaps:
        for h in delta:
            for side in ("before", "after"):
                h[side] = [i + 1 for i in h[side]]
    for h in delta:
        for side, tokens in (("before", before), ("after", after)):
            start, end = h[side]
            if start == end:
                h[side + "_anchors"] = [location(tokens[start - 1]), location(tokens[start])]
            else:
                h[side + "_span"] = location(tokens[start])[:2] + location(tokens[end - 1])[2:]
    return ("insertion_only" if gaps else "direct"), delta


def group(methods, key):
    groups = defaultdict(list)
    for m in methods:
        groups[key(m)].append(m)
    return groups


def map_sources(before: dict[str, str], after: dict[str, str]):
    methods = {"before": [], "after": []}
    files, problems = [], []
    for path in sorted(before.keys() | after.keys()):
        info = {"path": path}
        contexts = {}
        for side, snapshot in (("before", before), ("after", after)):
            contexts[side] = ()
            info[side + "_sha256"] = None
            if path not in snapshot:
                continue
            src = snapshot[path]
            info[side + "_sha256"] = hashlib.sha256(src.encode()).hexdigest()
            try:
                decls, contexts[side] = parse(path, src)
                methods[side].extend(decls)
            except (ValueError, RecursionError) as exc:
                problems.append(dict(path=path, side=side, reason=str(exc) if
                                     isinstance(exc, ValueError) else "depth"))
        info["outside_changed"] = contexts["before"] != contexts["after"]
        info["line_edits"] = edits(before.get(path, "").splitlines(), after.get(path, "").splitlines())
        files.append(info)

    pre, post = (group(ms, lambda m: m.key) for ms in methods.values())
    unmatched = dict(inserted=[], overload=[], moved=[], removed=[], ambiguous=[])
    candidates = dict(direct=[], insertion_only=[])
    matched, left, right = [], [], []

    def abstain(side, method, reasons, unchanged_text=False):
        unmatched["ambiguous"].append(dict(side=side, id=method.identifier,
                                          reasons=sorted(reasons), unchanged_text=unchanged_text))

    def moved(a, b, hint):
        unmatched["moved"].append(dict(before=a.identifier, after=b.identifier, hint=hint))

    for key in sorted(pre.keys() | post.keys()):
        olds, news = pre.get(key, []), post.get(key, [])
        reasons = set().union(*(m.issues for m in olds + news))
        if max(len(olds), len(news)) > 1:
            reasons.add("duplicate_erasure")
        if olds and news:
            a, b = olds[0], news[0]
            if a.full != b.full:
                reasons.add("declared_type_changed")
            if bool(a.body) != bool(b.body):
                reasons.add("body_presence_changed")
        if reasons:
            # Keep opaque declarations visible but do not veto an unrelated edit
            # just because an untouched declaration has an unresolved parameter.
            unchanged = (len(olds) == len(news) == 1 and a.path == b.path
                         and a.node.text == b.node.text)
            for side, group_ in (("before", olds), ("after", news)):
                for decl in group_:
                    abstain(side, decl, reasons, unchanged)
        elif not olds:
            right.extend(news)
        elif not news:
            left.extend(olds)
        elif a.path != b.path:
            moved(a, b, "path_changed")
        else:
            kind, delta = evidence(a, b)
            header_change = tuple(map(text, leaves(a.node, {"block", "constructor_body"}))) != tuple(
                map(text, leaves(b.node, {"block", "constructor_body"})))
            matched.append(dict(before=a.identifier, after=b.identifier, kind=kind,
                                header_changed=header_change, token_edits=delta))
            if kind in candidates:
                candidates[kind].append(a.identifier)

    # Move hints are for manual review only. Never assign the old ID to a new name.
    def fingerprint(m):
        return m.erased, tuple(map(text, m.tokens))

    old_by_body, new_by_body = group(left, fingerprint), group(right, fingerprint)
    old_names = {(k[0], k[1]) for k in pre}
    paired_names = {(k[0], k[1]) for k in pre.keys() & post.keys()}
    lost_names = {(m.owner, m.name) for m in left}
    gained_names = {(m.owner, m.name) for m in right}
    for fp in sorted(old_by_body.keys() | new_by_body.keys()):
        olds, news = old_by_body.get(fp, []), new_by_body.get(fp, [])
        if olds and news and len(fp[1]) > 2:
            if len(olds) == len(news) == 1:
                moved(olds[0], news[0], "same_tokens_and_erased_parameters")
            else:
                for side, group_ in (("before", olds), ("after", news)):
                    for m in group_:
                        abstain(side, m, {"nonunique_move"})
            continue
        for side, group_ in (("before", olds), ("after", news)):
            for m in group_:
                name = (m.owner, m.name)
                if name in lost_names & gained_names:
                    abstain(side, m, {"signature_drift"})
                elif side == "before":
                    unmatched["removed"].append(m.identifier)
                elif name in paired_names:
                    unmatched["overload"].append(m.identifier)
                elif name in old_names:
                    abstain(side, m, {"unresolved_peer"})
                else:
                    unmatched["inserted"].append(m.identifier)

    unresolved = (any(v for k, v in unmatched.items() if k != "ambiguous")
                  or any(not r["unchanged_text"] for r in unmatched["ambiguous"])
                  or any(f["outside_changed"] for f in files)
                  or any(m["header_changed"] for m in matched))
    if problems:
        # A partial parse could hide an overload, duplicate or move in either tree.
        state = "parse_error"
        candidates = dict(direct=[], insertion_only=[])
    elif not any(candidates.values()):
        state = "unknown" if unresolved else "no_body_change"
    elif unresolved:
        state = "partial"
    elif candidates["insertion_only"]:
        state = "needs_gap_review"
    else:
        state = "direct"
    inputs = [(f["path"], f["before_sha256"], f["after_sha256"]) for f in files]
    snapshot = hashlib.sha256(json.dumps(inputs, separators=(",", ":")).encode()).hexdigest()
    return dict(schema=1, snapshot=snapshot, files=files, errors=problems, state=state,
                declarations={s: [m.export() for m in ms] for s, ms in methods.items()},
                matched=matched, unmatched=unmatched, candidates=candidates,
                causal_evidence=None)


def read_tree(root):
    if not root.is_dir():
        raise ValueError(f"Expected a directory: {root}")
    return {f.relative_to(root).as_posix(): f.read_bytes().decode("utf8")
            for f in sorted(root.rglob("*.java")) if f.is_file() and not f.is_symlink()}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("before", type=Path)
    cli.add_argument("after", type=Path)
    args = cli.parse_args()
    result = map_sources(read_tree(args.before), read_tree(args.after))
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(2 if result["errors"] else 0)
