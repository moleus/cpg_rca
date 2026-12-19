"""Kept separate from retrieval. Shared boundary convention with atlas d9b468e."""

import json
import re
import subprocess
from collections import Counter

import tree_sitter as ts

from index_java import LANG, PARSER, captures, field, name, row
from inputs import BASE, TMP, cases, read, root, tree, write

Q = ts.Query(LANG, "[(method_declaration) (constructor_declaration)] @m")
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def changed(lo, hi, start, length):
    return lo <= start < hi if length == 0 else lo < start + length and hi >= start


def blocks(text):
    item = None
    for line in text.splitlines():
        m = HUNK.match(line)
        if m:
            if item:
                yield item
            a, n, b, p = m.groups()
            item = [int(a), int(n or 1), int(b), int(p or 1), False]
        elif item and line.startswith(("+", "-")):
            s = line[1:].strip()
            if s and not s.startswith(("//", "/*", "*", "import ", "package ")):
                item[-1] = True
    if item:
        yield item


def label(c, x):
    vcs = ["git", "-C", str(root(c["repo"]) / c["repo"])]
    paths = json.loads(x["paths"])
    files = tree(c)
    assert len(paths) == int(x["java_files"]) and set(paths) <= files.keys()
    methods = []
    summary = Counter()
    for path in paths:
        raw = subprocess.check_output(
            [
                *vcs,
                "diff",
                "--no-ext-diff",
                "--no-renames",
                "--unified=0",
                x["parent"],
                x["fix"],
                "--",
                path,
            ]
        )
        hunks = list(blocks(raw.decode("utf8", "replace")))
        src = subprocess.check_output([*vcs, "cat-file", "blob", files[path]])
        parsed = PARSER.parse(src).root_node
        summary["parse_errors"] += int(parsed.has_error)
        summary["hunks"] += len(hunks)
        hit = False
        for n in sorted(captures(Q, parsed).get("m", []), key=lambda n: n.start_byte):
            body = field(n, "body")
            if not body:
                continue
            lo, hi = row(n), n.end_point.row + 1
            applicable = [h for h in hunks if changed(lo, hi, h[0], h[1])]
            if not applicable:
                continue
            hit = True
            methods.append(
                [
                    path,
                    n.start_byte,
                    lo,
                    hi,
                    name(n),
                    int(any(h[-1] for h in applicable)),
                ]
            )
        summary["mapped_paths"] += int(hit)
    return dict(
        issue=c["key"],
        repo=c["repo"],
        split=c["split"],
        files=len(paths),
        hunks=summary["hunks"],
        mapped_files=summary["mapped_paths"],
        parse_errors=summary["parse_errors"],
        methods=len(methods),
        noncomment=sum(m[-1] for m in methods),
    ), methods


def main():
    data = {x["issue"]: x for x in read(BASE / "cases.csv")}
    counts = []
    mapped = {}
    cache = TMP / "labels"
    cache.mkdir(exist_ok=True)
    for i, c in enumerate(cases()):
        key = c["key"]
        path = cache / (key + ".json")
        if not path.exists():
            result = label(c, data[key])
            path.write_text(json.dumps(result))
        attrs, methods = json.loads(path.read_bytes())
        counts.append(attrs)
        mapped[key] = methods
        if not i % 200:
            print(i, key, flush=True)
    write("boundaries.csv", counts)
    (TMP / "changed.json").write_text(json.dumps(mapped))
    print(Counter((a["repo"], a["methods"] > 0) for a in counts))


if __name__ == "__main__":
    main()
