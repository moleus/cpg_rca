import re, json, subprocess, sys, pickle, zlib
from collections import defaultdict, Counter
from functools import lru_cache
from .data import root, source, rows, cohort, queries
from build import lines, prod, digest, HEADS
import tree_sitter as ts, tree_sitter_java

lang = ts.Language(tree_sitter_java.language())
parser = ts.Parser(lang)
methods = ts.Query(lang, "[ (method_declaration) (constructor_declaration) ] @m")
calls = ts.Query(lang, "(method_invocation) @c")
repo = sys.argv[2]
cache = root / ("cache-" + repo)
cache.mkdir(exist_ok=True)
git = ["git", "-C", str(root / (repo + ".git"))]
batch = subprocess.Popen(
    git + ["cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
)


def run(*args):
    return subprocess.check_output(git + list(args)).decode()


def tokens(text):
    return re.findall("[a-z]{2,}", re.sub("([a-z0-9])([A-Z])", r"\1 \2", text).lower())


def inspect(blob):
    batch.stdin.write(blob.encode() + b"\n")
    batch.stdin.flush()
    n = int(batch.stdout.readline().split()[2])
    raw = batch.stdout.read(n)
    assert batch.stdout.read(1) == b"\n"
    tree = parser.parse(raw)
    out = []
    for m in sorted(
        ts.QueryCursor(methods).captures(tree.root_node).get("m", []),
        key=lambda x: x.start_byte,
    ):
        body = m.child_by_field_name("body")
        if not body:
            continue
        name = m.child_by_field_name("name").text.decode(errors="replace")
        arity = m.child_by_field_name("parameters").named_child_count
        edges, logs = [], []
        for c in ts.QueryCursor(calls).captures(body).get("c", []):
            fn = c.child_by_field_name("name").text.decode(errors="replace")
            args = c.child_by_field_name("arguments")
            edges.append((fn, args.named_child_count))
            if fn.lower() in (
                "debug",
                "info",
                "error",
                "warn",
                "trace",
                "fatal",
                "log",
            ):
                logs.append(
                    (c.start_byte, tuple(tokens(c.text.decode(errors="replace"))))
                )
        out.append(
            (
                m.start_point.row + 1,
                m.end_point.row + 1,
                name,
                arity,
                Counter(tokens(m.text.decode(errors="replace"))),
                sorted(set(edges)),
                sorted(logs),
            )
        )
    return tree.root_node.has_error, out


@lru_cache(maxsize=16000)
def parse(blob):
    path = cache / blob
    if not path.exists():
        data = inspect(blob)
        path.write_bytes(zlib.compress(pickle.dumps(data)))
        return data
    return pickle.loads(zlib.decompress(path.read_bytes()))


def tree(parent):
    return {
        p: h.split()[2]
        for line in run("ls-tree", "-r", parent).splitlines()
        for h, p in [line.split("\t", 1)]
        if prod(p) and h.split()[1] == "blob"
    }


def truth(r, files, targets):
    fix, parent = r["fix"], r["parent"]
    assert run("show", "-s", "--format=%P", fix).strip() == parent
    assert r["issue"] in run("show", "-s", "--format=%s", fix).upper()
    modified = {
        p
        for p in run("diff", "--diff-filter=M", "--name-only", parent, fix).splitlines()
        if prod(p)
    }
    assert targets == modified and targets <= files.keys(), r["issue"]
    gold, unmapped, total = set(), 0, 0
    for p in sorted(targets):
        patch = run("diff", "--no-ext-diff", "--unified=0", parent, fix, "--", p)
        for start, count in re.findall(r"^@@ -(\d+)(?:,(\d+))? ", patch, re.M):
            a, n = int(start), int(count or 1)
            total += 1
            hits = [
                (hi - lo, lo, hi, name)
                for lo, hi, name, *_ in parse(files[p])[1]
                if (lo <= a < hi if not n else lo < a + n and hi >= a)
            ]
            if not hits:
                unmapped += 1
            for _, lo, hi, name in hits:
                gold.add((p, lo, hi, name))
    return gold, unmapped, total


def cases():
    targets = defaultdict(set)
    for r in rows(source / ("validation" if repo == "kafka" else ".") / "targets.csv"):
        targets[r["issue"]].add(r["path"])
    reports = queries()
    head = (
        json.loads((source / "validation/holdout.json").read_text())
        if repo == "kafka"
        else HEADS
    )
    history = set(run("rev-list", head[repo]).splitlines())
    for r in cohort(repo):
        key = r["issue"]
        assert r["fix"] in history
        fields = reports[key]
        assert digest(fields) == r["fields_sha256"], key
        logs = list(lines(fields["description"] or ""))
        assert len(logs) == int(r["log_lines"])
        files = tree(r["parent"])
        assert len(files) == int(r["candidates"]), key
        yield r, files, logs, targets[key]


if __name__ == "__main__":
    for r, files, logs, targets in cases():
        gold, miss, n = truth(r, files, targets)
        print(r["issue"], len(files), len(gold), miss, n, flush=True)
        for blob in files.values():
            parse(blob)
