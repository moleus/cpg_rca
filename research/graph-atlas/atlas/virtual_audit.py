from collections import Counter
import sys
from .virtual import virtual, extended, enrich
from .virtual_inputs import population
from .receiver_graph import augment, augmented, trace
from .variables import Graph, effects
from .variable_inputs import cases, artifact, base, files
from .variable_audit import index, match, observed_roots
from .slice_features import candidates
from .field_audit import descriptions
from .report import save, read

modes = ("ancestor", "receiver", "dispatch", "collections", "frame_calls", "all_calls")
kinds = {"read", "write", "call", "local", "op", "literal"}


def inspect(r, desc, origin, folder=None):
    key = r["issue"]
    d = artifact(r, "remote")
    original = origin == "original"
    folder = folder or base / ("reanalysis" if original else "receiver") / key
    skip = not files(d)["blind"] if original else False
    active = d["anchors"][:6] + d["stack"][:10]
    gold = set(d["gold"]) - set(active)
    if original:
        allowed = gold
    else:
        allowed = candidates(
            d,
            *[
                artifact(r, k)
                for k in ("handoff", "producer", "valueflow", "carriers", "scenarios")
            ],
        )
    metrics = dict(
        issue=key,
        repo=r["repo"],
        cohort=origin,
        strict=int(r.get("strict", 1)),
        gold=len(gold),
        eligible=len(gold & allowed),
    )
    stats = Counter()
    logs = set()
    frames = set()
    calls = set()
    others = set()
    mapped = {}
    frame_index = index(d["stack"][:10])
    active_index = index(active)
    possible = index(sorted(gold))
    if not skip:
        g = augment(Graph(folder))
        stats.update(enrich(g, folder))
        logs, frames = observed_roots(d["anchors"], d["stack"], g.nodes, desc)
        for i, n in g.nodes.items():
            if n.kind in ("call", "throw") and match(active_index, n):
                others.add(i)
                if match(frame_index, n):
                    calls.add(i)
            if n.kind in kinds:
                k = match(possible, n)
                if k:
                    mapped[i] = k
        stats["errors"] = g.errors
    metrics.update(
        mapped=len(set(mapped.values())),
        logs=len(logs),
        frames=len(frames),
        frame_calls=len(calls),
        all_calls=len(others),
        **{
            k: stats[k]
            for k in ("errors", "dispatch", "container", "unmapped", "complex")
        },
    )
    first = {}
    for mode, roots, relations in zip(
        modes,
        [logs | frames] * 4 + [logs | frames | calls, logs | frames | others],
        [effects, augmented, virtual, extended, extended, extended],
    ):
        paths = g.search(sorted(roots), relations, True, 24) if roots else {}
        targets = {}
        upstream = set()
        writes = set()
        for i, p in paths.items():
            if not p:
                continue
            n = g.nodes[i]
            if n.kind in kinds and n.method and not match(active_index, n):
                upstream.add((n.file, n.start, n.method))
            if i not in mapped:
                continue
            k = mapped[i]
            targets.setdefault(k, i)
            if (
                n.kind == "write"
                and n.declaration
                and g.nodes[n.declaration].kind in ("instance", "static")
            ):
                writes.add(k)
            if k not in first:
                first[k] = dict(
                    issue=key,
                    mode=mode,
                    target=k,
                    in_pool=int(k in allowed) if not original else "",
                    edges=len(p),
                    path=trace(g, i, p),
                )
        metrics[mode + "_methods"] = len(upstream)
        metrics[mode + "_targets"] = len(targets)
        metrics[mode + "_eligible"] = len(set(targets) & allowed)
        metrics[mode + "_writers"] = len(writes)
    return metrics, list(first.values())


def run(group):
    items = {
        "original": list(cases()),
        "past": population()[:313],
        "new": population()[313:],
    }[group]
    desc = descriptions({r["issue"] for r in items})
    audit = []
    paths = []
    for j, r in enumerate(items):
        if j % 25 == 0:
            print(j, r["issue"], flush=True)
        record, found = inspect(r, desc[r["issue"]], group)
        audit.append(record)
        paths += found
    save("virtual-" + group, audit)
    if paths:
        save("virtual-" + group + "-paths", paths)
    for m in modes:
        print(
            group,
            m,
            sum(r[m + "_targets"] > 0 for r in audit),
            sum(r[m + "_eligible"] > 0 for r in audit),
            sum(r[m + "_methods"] for r in audit),
        )


def report():
    original = read("virtual-original")
    past = read("virtual-past")
    new = read("virtual-new")
    assert (len(original), len(past), len(new)) == (271, 313, 28)
    result = []
    strict = {r["issue"] for r in read("receivers-audit") if int(r["clean"])}
    for cohort, rows in [
        ("original", original),
        ("strict", [r for r in original if int(r["strict"])]),
        ("past", past),
        ("new", [r for r in new if r["issue"] in strict]),
    ]:
        for m in modes:
            result.append(
                dict(
                    group=cohort,
                    mode=m,
                    n=len(rows),
                    mapped=sum(int(r["mapped"]) > 0 for r in rows),
                    targets=sum(int(r[m + "_targets"]) > 0 for r in rows),
                    eligible=sum(int(r[m + "_eligible"]) > 0 for r in rows)
                    if cohort in ("past", "new")
                    else "",
                    writers=sum(int(r[m + "_writers"]) > 0 for r in rows),
                    reached_methods=sum(int(r[m + "_methods"]) for r in rows),
                )
            )
    save("virtual-summary", result)


if __name__ == "__main__":
    report() if sys.argv[2] == "report" else run(sys.argv[2])
