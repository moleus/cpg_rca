import gzip, json, re, sys, html
from collections import defaultdict
from .data import queries, root
from .slice_inputs import select, population
from .variable_inputs import artifact, base
from .variables import Graph, effects, computations
from .variable_audit import index, match, observed_roots

down = re.compile(
    r"\b(?:negative|below|underflow|too (?:low|small)|less than|non.?negative)\b", re.I
)
up = re.compile(
    r"\b(?:overflow|exceed\w*|above|too (?:high|large|big)|greater than|positive limit)\b",
    re.I,
)
symptom = re.compile(
    r"(?:\b(?:ERROR|WARN|FATAL|SEVERE|INFO|DEBUG)\b|[\w.]+(?:Exception|Error|Throwable):)"
)
opposite = {"PREFIX_DECREMENT", "POSTFIX_DECREMENT", "MINUS_ASSIGNMENT", "MINUS"}
positive = {"PREFIX_INCREMENT", "POSTFIX_INCREMENT", "PLUS_ASSIGNMENT", "PLUS"}


def signal(g, anchors, stack, keys, desc):
    nodes = g.nodes
    logs, frames = observed_roots(anchors, stack, nodes, desc)
    suspects = index(sorted(keys))
    observed = "\n".join(
        l[:600] for l in html.unescape(desc).splitlines() if symptom.search(l)
    )
    lo, hi = bool(down.search(observed)), bool(up.search(observed))

    def direction(i):
        if lo == hi:
            return 0
        names = {
            nodes[j].name
            for j, r in g.back.get(i, ())
            if r == "assign" and nodes[j].kind == "op"
        }
        delta = int(bool(positive & names)) - int(bool(opposite & names))
        return delta if hi else -delta

    def backward(s, allowed):
        return g.search(sorted(s), allowed, reverse=True, depth=24)

    plain = backward(logs | frames, computations)
    flow = backward(logs | frames, effects)
    checks = {
        i
        for i in frames
        if nodes[i].kind == "call"
        and nodes[i].name
        in {"checkArgument", "checkState", "checkNotNull", "requireNonNull"}
    }

    def at_frame(j):
        return any(r == "operand" and dest in frames for dest, r in g.out.get(j, ()))

    active = {
        e.dest for e in g.edges if e.relation == "argument" and at_frame(e.source)
    }

    def off_frame(i, j, r):
        return r == "argument" and i in active and not at_frame(j)

    throws = g.search(
        sorted(checks or {i for i in frames if nodes[i].kind == "throw"}),
        effects,
        reverse=True,
        depth=24,
        skip=off_frame,
    )
    values = defaultdict(lambda: [0] * 9)
    proof = {}
    for i, path in flow.items():
        n = nodes[i]
        if (
            n.kind not in {"call", "write", "read", "op", "literal", "local"}
            or not path
        ):
            continue
        key = match(suspects, n)
        if not key:
            continue
        decl = nodes.get(n.declaration)
        state = bool(n.kind == "write" and decl and decl.kind in {"instance", "static"})
        v = values[key]
        q = round(4 / (3 + len(path)), 6)
        d = direction(i) if state and i in throws else 0
        feats = [
            q,
            q * int(i in plain),
            q * int(path[0][0] in logs),
            q * int(i in throws),
            q * state,
            int(state and i in throws),
            int(d > 0),
            int(d < 0),
            int(n.file != nodes[path[0][0]].file) * q,
        ]

        def point(j):
            x = nodes[j]
            return f"{x.file.rsplit('/', 1)[-1]}@{x.line}.{x.column}/{x.kind}/{x.name}"

        if key not in proof or (feats[6], feats[5], feats[4], q) > (
            v[6],
            v[5],
            v[4],
            v[0],
        ):
            proof[key] = point(i) + "".join(
                " -" + r + "-> " + point(j) for j, r in reversed(throws.get(i, path))
            )
        values[key] = [max(a, b) for a, b in zip(v, feats)]
    return dict(
        values=dict(sorted(values.items())),
        proof=dict(sorted(proof.items())),
        logs=len(logs),
        frames=len(frames),
        diagnostics=g.errors,
    )


def candidates(d, h, more, val, c, s):
    masked = (
        set(c["frames"])
        | {k for k, v in more["values"].items() if v[0]}
        | {k for k, v in d["features"].items() if v[3] or v[4]}
    )
    return (
        {k for k, v in h["values"].items() if v[0]}
        | set(val["added"])
        | set(c["added"])
        | set(s["added"])
    ) - masked


def analyze(row, description):
    d, h, more, val, c, s = [
        artifact(row, k)
        for k in ("remote", "handoff", "producer", "valueflow", "carriers", "scenarios")
    ]
    names = select(d["anchors"], d["stack"], d["features"])
    if not names:
        return dict(values={}, proof={}, logs=0, frames=0, diagnostics=None, dropped=[])
    dest = base / "slice" / row["issue"]
    actual = (dest / "paths").read_text().splitlines()
    dropped = sorted(set(names) - set(actual))
    assert len(dropped) <= 1 and actual == [p for p in names if p not in dropped]
    keys = candidates(d, h, more, val, c, s)
    g = Graph(dest)
    return dict(
        **signal(g, d["anchors"], d["stack"], keys, description), dropped=dropped
    )


def run(group):
    rows = population(group)
    active = {row["issue"] for row in rows}
    q = queries()
    for folder in (
        "fresh",
        "reserve",
        "next",
        "fourth",
        "fifth",
        "sixth",
        "seventh",
        "eighth",
    ):
        for p in (root / folder / "jira").glob("*/*.json"):
            for item in json.loads(p.read_bytes())["issues"]:
                if item["key"] in active:
                    q[item["key"]] = item["fields"]
    for row in rows:
        key = row["issue"]
        data = analyze(row, q[key]["description"] or "")
        data["issue"] = key
        folder = root / "slices" / row["repo"]
        folder.mkdir(exist_ok=True, parents=True)
        (folder / (key + ".gz")).write_bytes(
            gzip.compress(json.dumps(data, separators=(",", ":")).encode(), mtime=0)
        )
    print(group, len(rows))


if __name__ == "__main__":
    run(sys.argv[2])
