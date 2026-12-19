"""Cross-check detailed replay and publish distances. Excludes ambiguous method IDs."""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path

from score import hit, rank, save, zipped
from source import cases, work
from verify import MODES, read

EXTRA = [
    "deep_values",
    "deep_receiver",
    "deep_bothcall",
    "stack_only",
    "first_frame",
    "first_log",
    "first_both",
    "raw_exact",
    "raw_methods",
    "prod_walk",
]
BASE = ["values", "receiver", "bothcall", "log", "exact"]
ALL = BASE + EXTRA + ["balanced"]


def check_path(trace, depth, node_count):
    seq = trace.split(",")
    assert len(seq) == depth + 1 and 0 < int(seq[-1]) <= node_count
    stack = []
    for edge in reversed(seq[:-1]):
        node, op, site = edge.split(":")
        assert 0 < int(node) <= node_count
        ix = int(site)
        assert (ix > 0) == (op in ("argument", "return"))
        if op == "return":
            stack.append(ix)
        elif op == "argument" and stack:
            assert stack.pop() == ix
        elif op in ("store", "load"):
            stack = []
        assert op not in ("indexedBuffer", "voidReceiver")


def collect(source, key, build, targets, distances, missed, paths):
    path = key + ".all"
    current = json.loads((source / (path + ".json")).read_text())
    for k in (
        "input_manifest",
        "digest",
        "tree",
        "methods",
        "nodes",
        "edges",
        "methodEdges",
        "unvisitedSites",
        "diagnostics",
        "syntax",
        "logs",
        "frameCalls",
        "sourceInvocations",
    ):
        assert str(current[k]) == build[k], (key, k, current.get(k), build.get(k))
    assert (
        current["astRoots"]
        == current["parsed"]
        == current["astNodes"] - current["astEdges"]
    )
    assert current["astSites"] == current["sourceInvocations"]
    assert current["tagged"] == current.get("edge_argument", 0) + current.get(
        "edge_return", 0
    )
    assert current["extra_observed"] == sum(
        current["extra_" + k] for k in ("unique", "absent", "ambiguous")
    )
    assert current["extra_unique"] >= current["extra_matchedLines"]
    keep = [
        "astNodes",
        "astEdges",
        "astRoots",
        "astSites",
        "balancedStates",
        "capped",
        "tagged",
        "rejectedTransitions",
        "missedEmptyMethod",
        "missedOutsideMethod",
        "missedProduction",
        "missed_source",
        "missed_other",
        "missed_unknown",
        "extraCalls",
        "lookupFailure",
    ]
    out = {"issue": key, "repo": current["repo"], "digest": current["digest"]}
    out.update({k: current.get(k, 0) for k in keep})
    out.update({k: v for k, v in current.items() if k.startswith("extra_")})
    methods = {}
    base = {}
    bal = {}
    ext = {}
    missed_count = 0
    headers = 0
    with gzip.open(source / (path + ".tsv.gz"), "rt") as f:
        for line in f:
            if line[0] not in "RHUBZD":
                continue
            r = line.rstrip("\n").split("\t")
            if r[0] == "H":
                out["astDigest"] = r[1]
            elif r[0] == "U":
                missed.writerow([key, *r[1:]])
                missed_count += 1
            elif r[0] == "B":
                i = int(r[1])
                depth = int(r[2])
                check_path(r[3], depth, current["nodes"])
                assert i not in bal
                bal[i] = (depth, r[3])
            elif r[0] == "R":
                i = int(r[1])
                assert i == 1 + len(methods)
                methods[i] = r[2]
                base[i] = tuple(int(r[10 + 2 * MODES.index(m)]) for m in BASE)
            elif r[0] == "Z":
                i = int(r[1])
                if i == 0:
                    assert r[2:] == EXTRA
                    headers += 1
                else:
                    assert i not in ext and len(r) == len(EXTRA) + 2
                    ext[i] = tuple(map(int, r[2:]))
            elif r[0] == "D":
                assert r[1] == out["digest"]
    assert (
        missed_count
        == current["unvisitedSites"]
        == sum(out["missed_" + k] for k in ("source", "other", "unknown"))
    )
    assert (
        len(methods) == current["methods"]
        and headers == 1
        and len(out["astDigest"]) == 64
    )
    assert bal.keys() <= methods.keys() and ext.keys() <= methods.keys()
    freq = Counter(methods.values())
    grouped = {}
    null = (-1,) * len(EXTRA)
    for i, name in methods.items():
        b = base[i]
        e = ext.get(i, null)
        d = bal.get(i, (-1, None))[0]
        assert all(
            (u if u <= 24 else -1) == v for u, v in zip(e[:3], b[:3], strict=True)
        )
        assert d < 0 or 0 < b[1] <= d <= 24
        assert e[-1] < 0 or 0 < b[1] <= e[-1] <= 24
        if d > 0 or max(e) > 0:
            distances.writerow([key, i, *e, d])
        if freq[name] != 1:
            continue
        if name in targets and d > 0:
            paths.writerow([key, i, name, d, bal[i][1]])
        grouped[name] = b + e + (d,)
    out["lost_balanced"] = sum(v[1] > 0 and v[-1] < 0 for v in grouped.values())
    out["longer_balanced"] = sum(v[1] > 0 and v[-1] > v[1] for v in grouped.values())
    out["lost_prod_walk"] = sum(v[1] > 0 and v[-2] < 0 for v in grouped.values())
    return out, grouped


def evaluate(key, repo, methods, frozen):
    names = frozen["names"]
    scores = frozen["scores"]
    targets = set(frozen["gold"])
    eligible = targets.intersection(names)
    truth = [k in targets for k in names]
    assert rank(scores, truth) == frozen["baseline"]
    rows = []
    for j, mode in enumerate(ALL):
        d = {k: v[j] for k, v in methods.items() if v[j] > 0}
        reached = d.keys() & targets
        pool = [k for k in names if k in d]
        added = [
            s + (0.32 / (3 + d[k]) if k in d else 0)
            for k, s in zip(names, scores, strict=True)
        ]
        r = rank(added, truth)
        rows.append(
            {
                "issue": key,
                "repo": repo,
                "model": mode,
                "baseline": frozen["baseline"],
                "rank": r,
                "reachable": len(d),
                "pool": len(pool),
                "targets": len(reached),
                "eligible": len(eligible & reached),
                "closest": min((d[k] for k in reached), default=0),
                "farthest": max(d.values(), default=0),
            }
        )
    return rows


def summary(rows):
    by = {(r["model"], r["issue"]): r for r in rows}
    out = []
    for mode in ALL:
        a = [r for r in rows if r["model"] == mode]
        wins = {r["issue"] for r in a if hit(r["rank"])}
        base = {r["issue"] for r in a if hit(r["baseline"])}
        ref = mode.removeprefix("deep_") if mode.startswith("deep_") else "receiver"
        reach = {r["issue"] for r in a if r["targets"] > 0}
        orig = {r["issue"] for r in a if by[ref, r["issue"]]["targets"] > 0}
        out.append(
            {
                "model": mode,
                "n": len(a),
                "reachable": sum(r["reachable"] for r in a),
                "pool": sum(r["pool"] for r in a),
                "reached": len(reach),
                "eligible": sum(r["eligible"] > 0 for r in a),
                "compared_to": ref,
                "added": len(reach - orig),
                "removed": len(orig - reach),
                "farthest": max(r["farthest"] for r in a),
                "first": sum(r["rank"] == 1 for r in a),
                "top10": len(wins),
                "gain": len(wins - base),
                "loss": len(base - wins),
                "mrr30": round(
                    sum(1 / r["rank"] for r in a if 0 < r["rank"] <= 30) / len(a), 7
                ),
            }
        )
    return out


def run(root, output, subset, sample=False):
    cohort = "past" if sample else "new"
    label = "sample" if sample else "new"

    original = {
        r["issue"]: r for r in read(root / f"{cohort}-build.csv") if r["scope"] == "all"
    }
    ref = {
        r["issue"]: r for r in read(root / f"{cohort}-ranks.csv") if r["scope"] == "all"
    }
    from sample import ids

    selected = set(ids()) if sample else None
    output.mkdir(exist_ok=True, parents=True)
    stats = []
    ranks = []
    with (
        zipped(output / f"{label}-extra.tsv.gz") as dist,
        zipped(output / f"{label}-missed.tsv.gz") as missed,
        zipped(output / f"{label}-balanced.tsv.gz") as paths,
    ):
        dist.writerow(["issue", "id", *EXTRA, "balanced"])
        missed.writerow(
            [
                "issue",
                "file",
                "line",
                "offset",
                "kind",
                "arity",
                "owner",
                "target",
                "resolution",
            ]
        )
        paths.writerow(["issue", "id", "method", "distance", "route"])
        for r in cases():
            if (
                r["cohort"] != cohort
                or (selected is not None and r["issue"] not in selected)
                or (subset and r["repo"] not in subset)
            ):
                continue
            key = r["issue"]
            frozen = json.loads(
                gzip.decompress((work / "input" / (key + ".ranking.gz")).read_bytes())
            )
            record, methods = collect(
                work / ("sample" if sample else "extended"),
                key,
                original[key],
                set(frozen["gold"]),
                dist,
                missed,
                paths,
            )
            stats.append(record)
            for x in evaluate(key, r["repo"], methods, frozen):
                mode = x["model"]
                if mode in BASE:
                    assert x["rank"] == int(ref[key][mode])
                    assert x["targets"] == int(ref[key][mode + "_targets"])
                ranks.append(x)
    save(output / f"{label}-extra-build.csv", stats)
    save(output / f"{label}-extra-ranks.csv", ranks)
    save(output / f"{label}-extra-summary.csv", summary(ranks))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path("results"))
    p.add_argument("--output", type=Path, default=Path("results"))
    p.add_argument("--projects", nargs="+")
    p.add_argument("--sample", action="store_true")
    a = p.parse_args()
    run(a.root, a.output, a.projects, a.sample)
