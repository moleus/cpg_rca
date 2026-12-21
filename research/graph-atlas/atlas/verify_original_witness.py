"""Offline cross-check of CSVs. No mirrors, project sources, or JVM required."""

import argparse
import csv
import gzip
from collections import Counter, defaultdict
from pathlib import Path

reference = Path("whole/results/full-roots")
roles = ("none", "log", "frame", "log+frame")
modes = ("values", "receiver")
kinds = ("instance", "static", "local", "parameter")


def read(path):
    with gzip.open(path, "rt") if path.suffix == ".gz" else path.open() as f:
        return list(csv.DictReader(f))


def inventory(d):
    assert int(d["varSyntax"]) == sum(
        int(d[f"var_{scope}_syntax"]) for scope in ("local", "parameter", "field")
    )
    for scope in ("local", "parameter", "field"):
        assert int(d[f"var_{scope}_syntax"]) == sum(
            int(d[f"var_{scope}_{v}"])
            for v in ("unbound", "ambiguous", "missing", "mapped")
        )
    assert sum(
        int(d[f"var_{s}_mapped"]) for s in ("local", "parameter", "field")
    ) == sum(int(v) for k, v in d.items() if k.startswith("varMapped_"))
    for prefix, total in [
        ("varAccess_", "boundAccess"),
        ("varUnbound_", "unboundAccess"),
    ]:
        assert sum(int(v) for k, v in d.items() if k.startswith(prefix)) == int(
            d[total]
        )


def verify(folder):
    cases = {r["issue"]: r for r in read(reference / "cases.csv")}
    targets = {(r["issue"], r["method"]): r for r in read(reference / "targets.csv")}
    inv = read(folder / "cases.csv")
    ids = {r["issue"] for r in inv}
    expected = {
        271: set(cases),
        60: {k for k, r in cases.items() if r["strict"] == "1"},
        4: {"FLINK-16262", "FLINK-29816", "FLINK-9842", "ZOOKEEPER-1319"},
    }
    assert ids == expected[len(inv)]
    roots = defaultdict(dict)
    for r in read(folder / "roots.csv.gz"):
        k = r["issue"]
        assert k in ids and r["method_id"] not in roots[k] and r["role"] in roles[1:]
        roots[k][r["method_id"]] = (r["method"], r["role"])
    for r in inv:
        k = r["issue"]
        c = cases[k]
        assert all(r[a] == c[a] for a in c.keys() & r.keys())
        assert c["trace_strict"] == r["trace_free"]
        assert len(roots[k]) == int(c["methods"]) - int(c["pool"])
        for role, col in [("log", "anchors"), ("frame", "stack")]:
            assert sum(role in v for _, v in roots[k].values()) == int(c[col])
        inventory(r)
        for t in kinds:
            assert int(c["decl_" + t]) == int(r["varMapped_" + t]) + int(
                r["varExtra_" + t]
            )
    for agg in read(folder / "census.csv"):
        sample = [r for r in inv if r.get(agg["group"], "1") == "1"]
        assert len(sample) == int(agg["reports"])
        for a in agg.keys() - {"group", "reports"}:
            assert int(agg[a]) == sum(int(r[a]) for r in sample)
    points = defaultdict(list)
    nodes = {}

    def key(r):
        return r["issue"], r["method_id"], r["mode"]

    for r in read(folder / "steps.csv.gz"):
        k = key(r), r["rule"]
        assert len(points[k]) == int(r["step"])
        points[k].append(r)
        uid = r["issue"], r["id"]
        sig = tuple(
            r[a]
            for a in (
                "owner",
                "op",
                "file",
                "line",
                "decl",
                "kind",
                "name",
                "call",
                "root",
            )
        )
        assert nodes.setdefault(uid, sig) == sig
    fields = {}
    for r in read(folder / "fields.csv.gz"):
        k = key(r), r["kind"]
        assert k not in fields
        fields[k] = r
    paths = read(folder / "paths.csv.gz")
    wanted = {(k, m, v) for k, m in targets if k in ids for v in modes}
    for r in paths:
        k, owner, mode = key(r)
        wanted.remove((k, r["method"], mode))
        t = targets[k, r["method"]]
        assert r["role"] == roles[int(t["role"])] and r["expr"] == t["expr"]
        assert t[mode] == r["distance"] and t["deep_" + mode] == r["unlimited"]
        if int(t["role"]):
            assert (
                roots[k][owner] == (r["method"], r["role"])
                and r["status"] == "direct_root"
            )
        else:
            assert owner not in roots[k] and r["status"] == (
                "reached" if int(t[mode]) > 0 else "unreached"
            )
        for rule in (
            "shortest",
            "static",
            "instance",
            "static_simple",
            "instance_simple",
        ):
            seq = points.pop((key(r), rule), [])
            distance = int(
                r[
                    "distance"
                    if rule == "shortest"
                    else rule
                    if rule.endswith("_simple")
                    else rule + "_walk"
                ]
            )
            assert -1 <= distance <= 24 and distance != 0 and distance + 1 == len(seq)
            edges = [p["edge"] for p in seq[:-1]]
            repeats = {p for p, n in Counter(s["id"] for s in seq).items() if n > 1}
            if seq:
                assert seq[0]["owner"] == owner and seq[-1]["edge"] == ""
                assert seq[-1]["owner"] in roots[k] and 0 < int(seq[-1]["root"]) <= 3
                assert not {"voidReceiver", "indexedBuffer"}.intersection(edges)
                if mode == "values":
                    assert not {"receiver", "unresolvedReceiver"}.intersection(edges)
                assert not repeats or rule in ("static", "instance")
            if rule == "shortest":
                assert r["transfers"] == " ".join(edges)
                for a in (
                    "argument",
                    "return",
                    "store",
                    "load",
                    "receiver",
                    "unresolvedReceiver",
                ):
                    assert int(r[a]) == edges.count(a)
                for kind in kinds:
                    declared = {p["id"] for p in seq if p["op"] == kind}
                    refs = {
                        p["decl"]
                        for p in seq
                        if p["kind"] == kind and p["op"] in ("read", "write")
                    }
                    assert int(r[kind]) == len(declared)
                    assert int(r["touch_" + kind]) == len(declared | refs)
                for kind in ("static", "instance"):
                    chosen = any(
                        p["op"] == kind
                        and i
                        and seq[i - 1]["edge"] == "store"
                        and p["edge"] == "load"
                        for i, p in enumerate(seq)
                    )
                    assert int(r[kind + "_chosen"]) == int(chosen)
                continue
            kind = rule.split("_")[0]
            col = "simple" if rule.endswith("_simple") else "walk"
            field = fields[key(r), kind]
            assert (
                field[col] == str(distance)
                and field["method"] == r["method"]
                and field["chosen"] == r[kind + "_chosen"]
            )
            if col == "walk":
                assert repeats == set(field["cycle_ids"].split())
                assert bool(repeats) == bool(int(r[kind + "_cyclic"]))
            else:
                fields.pop((key(r), kind))
                if not field["cycle_ids"]:
                    assert field["simple"] == field["walk"]
            if seq:
                (i,) = [j for j, p in enumerate(seq) if p["state"] == "1"]
                a, b, c = seq[i - 1 : i + 2]
                assert (a["op"], b["op"], c["op"]) == ("write", kind, "read")
                assert a["decl"] == b["id"] == c["decl"] == field[col + "_decl"] != "0"
                assert (
                    a["id"] == field[col + "_write"] and c["id"] == field[col + "_read"]
                )
                assert edges[i - 1 : i + 1] == ["store", "load"]
                assert (b["file"], b["line"], b["name"]) == tuple(
                    field[col + "_" + v] for v in ("file", "line", "name")
                )
    assert not fields and not points and not wanted
    for s in read(folder / "summary.csv"):
        sample = [
            p
            for p in paths
            if p["mode"] == s["mode"]
            and p.get(s["group"], "1") == "1"
            and (
                s["scope"] == "all"
                or (p["role"] == "none") == (s["scope"] == "off_root")
            )
        ]
        reached = [p for p in sample if int(p["distance"]) > 0]

        def check(rows, prefix, s=s):
            assert int(s[prefix + "reports"]) == len({p["issue"] for p in rows})
            assert int(s[prefix + "edits"]) == len(rows)

        check(sample, "eligible_")
        check(reached, "reached_")
        m = s["metric"]
        if m in paths[0]:
            check([p for p in reached if int(p[m]) > 0], "")
    print(
        "verified",
        len(ids),
        "reports,",
        len(paths) // 2,
        "edits,",
        len(nodes),
        "distinct path nodes across versions",
    )


if __name__ == "__main__":
    assert __debug__
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "folder", nargs="?", type=Path, default=Path("whole/results/original-witness")
    )
    verify(parser.parse_args().folder)
