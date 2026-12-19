import sys, json, gzip
from collections import defaultdict, Counter
from .data import root
from .field_audit import descriptions
from .variable_inputs import artifact, base
from .receiver_inputs import rows
from .slice_features import candidates, select
from .variable_audit import index, match, observed_roots
from .variables import Graph, effects
from .receiver_graph import augment, resolved, augmented, trace

channels = "ancestor resolved broad field changed_receiver checked cell cross earliest earliest_write constructor".split()


def signal(g, anchors, stack, keys, desc):
    nodes = g.nodes
    logs, frames = observed_roots(anchors, stack, nodes, desc)
    catalog = index(sorted(keys))

    def back(seeds, allowed):
        return g.search(sorted(seeds), allowed, True, 24)

    calls = {i for i in frames if nodes[i].kind in ("call", "throw")}
    first = set()
    for k in stack[:10]:
        m = index([k])
        keep = {i for i in calls if match(m, nodes[i])}
        if keep:
            first = keep
            break
    invoked = {
        i
        for i in frames
        if nodes[i].name
        in (
            "checkArgument",
            "checkState",
            "checkNotNull",
            "requireNonNull",
            "arraycopy",
            "get",
            "put",
            "getInt",
            "putInt",
            "copyOfRange",
        )
        or nodes[i].kind == "throw"
    }
    old = back(logs | frames, effects)
    typed = back(logs | frames, resolved)
    broad = back(logs | frames, augmented)
    checked = back(invoked, augmented)
    earliest = back(first, augmented)
    values = defaultdict(lambda: [0] * len(channels))
    proof = {}
    strongest = {}
    for i, path in broad.items():
        n = nodes[i]
        if not path or n.kind not in {
            "read",
            "write",
            "op",
            "literal",
            "local",
            "call",
        }:
            continue
        key = match(catalog, n)
        if not key:
            continue
        slot = nodes.get(n.declaration)
        state = bool(n.kind == "write" and slot and slot.kind in ("static", "instance"))

        def q(p):
            return round(4 / (3 + len(p[i])), 6) if i in p else 0

        mutator = bool(
            n.kind == "call"
            and any(rel == "mutation" for _, rel in g.out[i])
            and path[-1][1] == "mutation"
        )
        chosen = next(
            (
                p[i]
                for p in (checked, earliest, broad)
                if i in p and any(rel == "cell" for _, rel in p[i])
            ),
            None,
        )
        strength = q(broad)
        v = [
            q(old),
            q(typed),
            strength,
            strength * state,
            strength * mutator,
            q(checked) * state,
            int(chosen is not None),
            strength * int(n.file != nodes[path[0][0]].file),
            q(earliest),
            q(earliest) * state,
            q(earliest) * state * int(n.method == "<init>"),
        ]
        values[key] = [max(a, b) for a, b in zip(values[key], v)]
        order = v[6], v[5], v[9], v[3], v[4], strength
        if key not in strongest or order > strongest[key]:
            strongest[key] = order
            route = chosen or (checked[i] if v[5] else earliest[i] if v[9] else path)
            proof[key] = trace(g, i, route)
    stats = Counter(e.relation for e in g.edges)
    return dict(
        values=dict(sorted(values.items())),
        proof=dict(sorted(proof.items())),
        edges={
            k: stats[k] for k in ("receiver", "unresolvedReceiver", "mutation", "cell")
        },
        logs=len(logs),
        frames=len(frames),
        diagnostics=g.errors,
    )


def analyze(r, desc, dest=None):
    d, h, more, val, c, s = [
        artifact(r, k)
        for k in ("remote", "handoff", "producer", "valueflow", "carriers", "scenarios")
    ]
    names = select(d["anchors"], d["stack"], d["features"])
    if not names:
        return dict(
            values={},
            proof={},
            edges={},
            logs=0,
            frames=0,
            diagnostics=None,
            dropped=[],
            extra=0,
        )
    dest = dest or base / "receiver" / r["issue"]
    actual = (dest / "paths").read_text().splitlines()
    dropped = sorted(set(names) - set(actual))
    assert len(dropped) <= 1
    keys = candidates(d, h, more, val, c, s)
    g = augment(Graph(dest))
    return dict(
        **signal(g, d["anchors"], d["stack"], keys, desc),
        dropped=dropped,
        extra=len(set(actual) - set(names)),
    )


def run(group):
    items = rows(group)
    desc = descriptions({r["issue"] for r in items})
    for j, r in enumerate(items):
        key = r["issue"]
        data = analyze(r, desc[key])
        data["issue"] = key
        folder = root / "receivers" / r["repo"]
        folder.mkdir(exist_ok=True, parents=True)
        (folder / (key + ".gz")).write_bytes(
            gzip.compress(json.dumps(data, separators=(",", ":")).encode(), mtime=0)
        )
        if j % 25 == 0:
            print(j, key, flush=True)
    print(group, len(items))


if __name__ == "__main__":
    run(sys.argv[2])
