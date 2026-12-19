import gzip, json, subprocess, sys, hashlib
from functools import lru_cache
from collections import Counter
import tree_sitter as ts
import tree_sitter_java as java
from .data import root
from .report import by_key, save
from .sets import collection

language = ts.Language(java.language())
parser = ts.Parser(language)
query = ts.Query(
    language,
    "[(method_declaration) (constructor_declaration) (field_declaration) (constant_declaration)] @m",
)


def fingerprint(node):
    h = hashlib.sha256()
    stack = [node]
    while stack:
        x = stack.pop()
        if x.type in {"block_comment", "line_comment"}:
            continue
        if x.child_count:
            stack.extend(reversed(x.children))
        else:
            h.update(len(x.text).to_bytes(4, "big"))
            h.update(x.text)
    return h.digest()


@lru_cache(maxsize=1024)
def parse(p, ref, path):
    raw = subprocess.check_output(
        ["git", "-C", str(root / (p + ".git")), "show", ref + ":" + path]
    )
    tree = parser.parse(raw)
    methods = {}
    fields = []
    for node in ts.QueryCursor(query).captures(tree.root_node).get("m", []):
        lo = node.start_point.row + 1
        hi = node.end_point.row + 1
        if node.type in {"field_declaration", "constant_declaration"}:
            fields.append(fingerprint(node))
        elif node.child_by_field_name("body"):
            key = f"{path}:{lo}-{hi} " + node.child_by_field_name("name").text.decode(
                errors="replace"
            )
            methods[key] = fingerprint(node)
    return methods, Counter(fields), int(tree.root_node.has_error)


def run(wave):
    refs = (
        by_key(collection(wave) + "-pairs")
        if wave != "dev"
        else by_key("zookeeper") | by_key("flink")
    )
    output = []
    for k, r in by_key("mechanism-" + wave).items():
        p = r["repo"]
        pre, post = (refs[k][s] for s in ("parent", "fix"))
        d = json.loads(
            gzip.decompress((root / "remote" / p / (k + ".gz")).read_bytes())
        )
        if wave != "dev":
            files = subprocess.check_output(
                [
                    "git",
                    "-C",
                    str(root / (p + ".git")),
                    "diff",
                    "--no-renames",
                    "--diff-filter=M",
                    "--name-only",
                    pre,
                    post,
                ],
                text=True,
            ).splitlines()
        else:
            files = json.loads(
                next(row["paths"] for row in apache if row["issue"] == k)
            )
        changed = []
        matched = []
        field_added = field_removed = errors = 0
        for path in sorted(set(filter(prod, files))):
            a, x, e = parse(p, pre, path)
            b, y, f = parse(p, post, path)
            errors += e + f
            field_removed += sum((x - y).values())
            field_added += sum((y - x).values())
            same = set(b.values())
            for key in sorted(set(d["gold"]) & a.keys()):
                (matched if a[key] in same else changed).append(key)
        assert sorted(changed + matched) == d["gold"], k
        top = json.loads(r["top"])
        output.append(
            dict(
                issue=k,
                repo=p,
                scope=r["scope"],
                gold=len(d["gold"]),
                changed=len(changed),
                unchanged=len(matched),
                removed_fields=field_removed,
                added_fields=field_added,
                parse_errors=errors,
                substantive_hit=int(
                    0 < int(r["distant"]) <= 10 and any(g in top for g in changed)
                ),
                unchanged_keys=json.dumps(matched, separators=(",", ":")),
            )
        )
    save("substance-" + wave, output)
    print(
        wave,
        len(output),
        Counter((r["scope"], bool(r["gold"]), bool(r["changed"])) for r in output),
        sum(r["unchanged"] for r in output),
    )
    print(
        "only trivia or movement",
        [r["issue"] for r in output if r["gold"] and not r["changed"]],
    )


if __name__ == "__main__":
    from build import prod
    from .data import rows, source

    apache = list(rows(source / "cases.csv"))
    run(sys.argv[2])
