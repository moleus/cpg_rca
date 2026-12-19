import subprocess
from functools import lru_cache
from collections import Counter
from .ancestry import population
from .data import root
from .substance import parser, language, ts, fingerprint
from .report import save

query = ts.Query(language, "[(field_declaration) (constant_declaration)] @decl")


def declarations(raw):
    tree = parser.parse(raw)
    result = []
    for field in ts.QueryCursor(query).captures(tree.root_node).get("decl", []):
        owner = []
        node = field.parent
        while node:
            if node.type in (
                "class_declaration",
                "enum_declaration",
                "interface_declaration",
                "record_declaration",
                "annotation_type_declaration",
            ):
                owner.append(
                    node.child_by_field_name("name").text.decode(errors="replace")
                )
            node = node.parent
        for item in field.children_by_field_name("declarator"):
            name = item.child_by_field_name("name").text.decode(errors="replace")
            modifiers = next((x for x in field.children if x.type == "modifiers"), None)
            flags = {c.type for c in modifiers.children} if modifiers else set()
            static = "static" in flags or field.type == "constant_declaration"
            result.append(
                (
                    field.start_point.row + 1,
                    item.start_point.row + 1,
                    ".".join(reversed(owner)),
                    name,
                    "static" if static else "instance",
                    int("transient" in flags),
                    fingerprint(field),
                )
            )
    return sorted(result), int(tree.root_node.has_error)


@lru_cache(maxsize=1024)
def source(repo, sha, name):
    return declarations(
        subprocess.check_output(
            ["git", "-C", root / (repo + ".git"), "show", sha + ":" + name]
        )
    )


def extract(r):
    from build import prod

    p = r["repo"]
    names = (
        subprocess.check_output(
            [
                "git",
                "-C",
                root / (p + ".git"),
                "diff",
                "--no-renames",
                "--diff-filter=M",
                "--name-only",
                "-z",
                r["parent"],
                r["fix"],
                "--",
                "*.java",
            ]
        )
        .decode(errors="replace")
        .split("\0")
    )
    for f in sorted(set(filter(prod, names))):
        before, err = source(p, r["parent"], f)
        after, err2 = source(p, r["fix"], f)
        old = Counter((a, b, h) for _, _, a, b, _, _, h in before)
        new = Counter((a, b, h) for _, _, a, b, _, _, h in after)
        for side, items, remain, other in (
            ("parent", before, old - new, after),
            ("fix", after, new - old, before),
        ):
            for line, decl, owner, name, kind, transient, h in items:
                k = owner, name, h
                if not remain[k]:
                    continue
                remain[k] -= 1
                peers = [t for t in other if t[2:4] == (owner, name)]
                yield dict(
                    issue=r["issue"],
                    side=side,
                    path=f,
                    line=line,
                    declarator=decl,
                    owner=owner,
                    name=name,
                    kind=kind,
                    transient=transient,
                    paired=int(len(peers) == 1),
                    flipped=int(len(peers) == 1 and peers[0][5] != transient),
                    diagnostics=err + err2,
                )


if __name__ == "__main__":
    data = []
    for i, r in enumerate(population()):
        data.extend(extract(r))
        if i % 50 == 0:
            print(i, len(data), flush=True)
    save("field-edits", data)
    print(len(data), len({r["issue"] for r in data}))
