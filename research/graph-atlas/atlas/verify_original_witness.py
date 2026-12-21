"""Offline cross-check of CSVs. No mirrors, project sources, or JVM required."""

import argparse
import csv
import gzip
import itertools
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


def audit_path(seq, v, check):
    assert len(seq) == 1 + int(check["steps"])
    touched = {}
    for p in seq:
        if p["op"] in kinds:
            touched[p["id"]] = (p["op"], p["file"], p["line"])
        if p["op"] in ("read", "write") and p["kind"] in kinds:
            touched[p["decl"]] = (
                p["kind"],
                p["declaration_file"],
                p["declaration_line"],
            )
    assert touched == {
        row["declaration"]: (row["kind"], row["file"], row["line"]) for row in v
    }
    for row in v:
        uid = row["declaration"]
        for col, op in [("reads", "read"), ("writes", "write")]:
            assert int(row[col]) == sum(p["op"] == op and p["decl"] == uid for p in seq)
        assert int(row["on_route"]) == sum(p["id"] == uid for p in seq)
        assert int(row["transfers"]) == sum(
            a["edge"] == "store" and b["edge"] == "load" and b["id"] == uid
            for a, b in itertools.pairwise(seq)
        )
    returns = []
    pairs = []
    ambiguous = bad = 0
    for i in reversed(range(len(seq) - 1)):
        p = seq[i]
        if p["edge"] in ("load", "store"):
            returns.clear()
        if p["edge"] == "return":
            returns.append((i, seq[i + 1]["id"]))
        if p["edge"] == "argument" and returns:
            offset, destination = returns.pop()
            pairs.append((offset, p["argument_site"] + "/" + destination))
            if int(p["parallels"]) > 1:
                ambiguous += 1
            elif destination != p["argument_site"]:
                bad += 1
    # Forward serialization follows return order even for nested calls.
    assert " ".join(pair for _, pair in sorted(pairs)) == check["site_pairs"]
    assert bad == int(check["different_site"]) and ambiguous == int(
        check["ambiguous_site"]
    )
    assert len(pairs) == bad + ambiguous + int(check["same_site"])
    unresolved = sum(p["edge"] == "unresolvedReceiver" for p in seq)
    unbound = sum(p["op"] in ("read", "write") and p["decl"] == "0" for p in seq)
    assert unresolved == int(check["unresolvedReceiver"]) and unbound == int(
        check["unbound"]
    )
    assert int(check["warning"]) == int(bool(bad + ambiguous + unresolved + unbound))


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
    seeds = defaultdict(dict)
    roots = defaultdict(dict)
    for r in read(folder / "roots.csv.gz"):
        k = r["issue"]
        assert k in ids and r["method_id"] not in roots[k] and r["role"] in roles[1:]
        assert r["input_role"] in roles[1:] and r["method"] not in seeds[k]
        seeds[k][r["method"]] = r["input_role"]
        roots[k][r["method_id"]] = (r["method"], r["role"])
    for r in inv:
        k = r["issue"]
        c = cases[k]
        assert all(r[a] == c[a] for a in c.keys() & r.keys())
        assert c["trace_strict"] == r["trace_free"]
        assert len(roots[k]) == int(c["methods"]) - int(c["pool"])
        for role, col in [("log", "anchors"), ("frame", "stack")]:
            assert sum(role in v for v in seeds[k].values()) == int(c[col])
        # Attribute each input key to every contained same-named method start.
        effective = dict.fromkeys(seeds[k], 0)
        for key, source in seeds[k].items():
            file, tail = key.rsplit(":", 1)
            span, name = tail.split(" ", 1)
            lo, hi = map(int, span.split("-"))
            for method in effective:
                path, rest = method.rsplit(":", 1)
                lines, fn = rest.split(" ", 1)
                if (
                    file == path
                    and lo <= int(lines.split("-")[0]) <= hi
                    and (name == fn or fn == "<init>" and name[0].isupper())
                ):
                    effective[method] |= roles.index(source)
        assert dict(roots[k].values()) == {
            key: roles[mask] for key, mask in effective.items()
        }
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
    variables = defaultdict(list)
    for r in read(folder / "variables.csv.gz"):
        variables[key(r), r["rule"]].append(r)
    checks = {}
    for r in read(folder / "checks.csv.gz"):
        assert (key(r), r["rule"]) not in checks
        checks[key(r), r["rule"]] = r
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
            audit_path(
                seq, variables.pop((key(r), rule), []), checks.pop((key(r), rule))
            )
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
    assert not fields and not points and not wanted and not variables and not checks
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
