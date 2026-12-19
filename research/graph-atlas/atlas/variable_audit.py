import html, re
from collections import Counter, defaultdict
from pathlib import Path
from .data import queries
from .report import save
from .variables import Graph, effects, computations
from .variable_inputs import cases, files, base, artifact

frame = re.compile(
    r"\bat (?:[\w.$@/-]+/)?([\w.$]+)\.([\w$<>]+)\(([\w$]+)\.java:(\d+)\)"
)
kinds = "local parameter static instance".split()


def index(keys):
    result = defaultdict(list)
    for key in keys:
        path, span = key.rsplit(":", 1)
        pos, name = span.split(" ", 1)
        lo, hi = map(int, pos.split("-"))
        result[path].append((lo, hi, name, key))
    return result


def match(index, n):
    if not n.method or n.method == "<clinit>":
        return
    for lo, hi, fn, key in index.get(n.file, ()):
        if lo <= n.start <= n.line <= hi and (
            n.method == fn or n.method == "<init>" and fn[:1].isupper()
        ):
            return key


def observed_roots(anchors, stack, nodes, desc):
    stack = index(stack[:10])
    anchors = index(anchors[:6])
    observed = set()
    for cls, name, file, ln in frame.findall(html.unescape(desc)):
        if name == "<init>":
            name = cls.split("$")[-1].split(".")[-1]
        observed.add((file, name, int(ln)))
    logs = set()
    frames = set()
    for i, n in nodes.items():
        if (
            n.kind == "call"
            and n.name.lower()
            in {"info", "warn", "error", "fatal", "trace", "debug", "log", "warning"}
            and match(anchors, n)
        ):
            logs.add(i)
        if n.kind in {"call", "read", "write", "throw", "guard", "op"}:
            st = match(stack, n)
            if st and (Path(n.file).stem, st.rsplit(" ", 1)[-1], n.line) in observed:
                frames.add(i)
    return logs, frames


def analyze(row, d, desc, mode, proof):
    paths = files(d)
    source = (
        mode if mode == "blind" or set(paths[mode]) != set(paths["blind"]) else "blind"
    )
    names = paths[source]
    graph = Graph(base / source / row["issue"]) if names else None
    nodes = graph.nodes if graph else {}
    result = dict(
        issue=row["issue"],
        repo=row["repo"],
        scope=row["scope"],
        strict=row["strict"],
        mode=mode,
        files=len(names),
        diagnostics=graph.errors if graph else "",
        nodes=len(nodes),
        edges=len(graph.edges) if graph else 0,
    )
    gold = index(d["gold"])
    logs, frames = observed_roots(d["anchors"], d["stack"], nodes, desc)
    counts = Counter()
    target = {}
    for i, n in nodes.items():
        counts[n.kind] += 1
        if n.kind in ("read", "write") and n.declaration:
            counts["bound"] += 1
        t = match(gold, n)
        if t:
            target[i] = t
    seeds = logs | frames
    result.update(
        gold=len(d["gold"]),
        target_files=len(set(gold) & set(names)),
        mapped=len(set(target.values())),
        logs=len(logs),
        frames=len(frames),
        roots=len(seeds),
        accesses=counts["read"] + counts["write"],
        bound=counts["bound"],
        **{k: counts[k] for k in kinds},
    )
    result["old_field"] = int(
        any(tag == "field" and path[-1] in d["gold"] for tag, path, ln in proof)
    )
    result["old_slice"] = row["sliced"]
    traces = []
    for category, roots, relations in [
        ("log", logs, effects),
        ("frame", frames, effects),
        ("plain", seeds, effects - {"control"}),
        ("value", seeds, computations),
        ("all", seeds, effects),
    ]:
        linked = (
            graph.search(sorted(roots), relations, reverse=True, depth=24)
            if roots
            else {}
        )
        sources = [
            i
            for i in linked
            if i in target
            and linked[i]
            and target[i] not in d["anchors"][:6] + d["stack"][:10]
            and nodes[i].kind in {"read", "write", "call", "local", "op", "literal"}
        ]
        result[category + "_targets"] = len({target[i] for i in sources})
        if category != "all":
            continue
        result.update(
            {k + "_upstream": sum(nodes[j].kind == k for j in linked) for k in kinds}
        )
        result["cross_file"] = sum(
            nodes[j].file != nodes[linked[j][0][0]].file for j in sources
        )
        for k in ("instance", "static"):
            writes = [
                j
                for j in linked
                if nodes[j].kind == "write"
                and nodes[j].declaration
                and nodes[nodes[j].declaration].kind == k
            ]
            result[k + "_writes"] = len(writes)
            result[k + "_targets"] = len({target[j] for j in writes if j in sources})
        seen = set()
        for i in sources:
            n = nodes[i]
            name = target[i]
            label = (
                nodes[n.declaration].kind
                if n.kind == "write" and n.declaration
                else "other"
            )
            if (name, label) in seen:
                continue
            seen.add((name, label))
            path = [j for j, r in linked[i]] + [i]

            def point(j):
                v = nodes[j]
                return f"{Path(v.file).stem}.{v.method}@{v.line}.{v.column}/{v.kind}/{v.name}"

            traces.append(
                dict(
                    issue=row["issue"],
                    mode=mode,
                    method=name,
                    origin=label,
                    root="frame" if path[0] in frames else "log",
                    trace=point(i)
                    + "".join(
                        " -" + r + "-> " + point(j) for j, r in reversed(linked[i])
                    ),
                )
            )
    return result, traces


def main():
    data = queries()
    results = []
    witnesses = []
    for row in cases():
        d = artifact(row, "remote")
        proof = artifact(row, "producer")["proof"]
        desc = data[d["issue"]]["description"] or ""
        for mode in ("blind", "ranked", "assisted"):
            r, w = analyze(row, d, desc, mode, proof)
            results.append(r)
            witnesses.extend(w)
    assert len(results) == 813
    save("variable-audit", results)
    save("variable-witnesses", witnesses)
    summary = []
    for mode in ("blind", "ranked", "assisted"):
        for group in ("all", "remote", "strict", "unresolved"):
            rows = [
                r
                for r in results
                if r["mode"] == mode
                and (
                    group == "all"
                    or group == r["scope"]
                    or group == "strict"
                    and int(r["strict"])
                )
            ]
            keys = list(rows[0])[5:]
            count = {k: sum(int(r[k] or 0) > 0 for r in rows) for k in keys}
            summary.append(dict(mode=mode, group=group, n=len(rows), **count))
            print(
                mode,
                group,
                len(rows),
                {
                    k: count[k]
                    for k in "files diagnostics mapped roots old_field all_targets plain_targets instance_targets static_targets cross_file".split()
                },
                flush=True,
            )
    save("variable-summary", summary)


if __name__ == "__main__":
    main()
