"""Reconcile ordinary and compatible searches with historical full and labeled subgraphs."""

import csv
import gzip
import lzma
import sys
from collections import defaultdict
from pathlib import Path

from . import alternative_run as ar
from .alternative_sites import RESULT, csvout, read, tsvout

base = Path("whole/results/original-witness")
fields = (
    "parsed",
    "sourceInvocations",
    "methods",
    "nodes",
    "edges",
    "logs",
    "frameCalls",
    "unvisitedSites",
    "selectorMissing",
    "startMissing",
    "newCalls",
    "edge_argument",
    "edge_return",
    "checkedArguments",
    "checkedReturns",
    "siteMissing",
    "operandMismatch",
    "pairRoots",
    *(f"states{i}" for i in range(8)),
)


def receipt(w, d):
    s = d["stats"]
    assert s["checkedArguments"] == s.get("edge_argument", 0)
    assert s["checkedReturns"] == s.get("edge_return", 0)
    assert not (s["siteMissing"] or s["operandMismatch"])
    return {
        "wave": w,
        "issue": d["issue"],
        "manifest": d["manifest"],
        "digest": s["digest"],
        "input": d.get("input", d.get("roots")),
        "classes": d["classes"],
        "parser": d.get("parser", "stock"),
        "stamp": d["stamp"],
        "inventory_sha": d["inventory_sha"],
        "coord_sha": d["coord_sha"],
        "path_sha": d["path_sha"],
        **{k: s.get(k, 0) for k in fields},
    }


def search(d, folder):
    raw = lzma.decompress((folder / (d["issue"] + ".walks.xz")).read_bytes())
    assert ar.sha(raw) == d["path_sha"]
    ids = {}
    for line in raw.decode().splitlines():
        _, j, m, l, flags, v, *rest = line.split("\t")
        j, m, l, flags, v = map(int, (j, m, l, flags, v))
        assert (j, m) not in ids and l > 0 and v > 0
        if j >= 2:
            assert not flags & 4
        if rest:
            route = list(map(int, rest[0].split()))
            assert len(route) == l + 1 and route[0] == v
            assert bool(flags & 8) == (len(set(route)) != len(route))
        ids[j, m] = (l, flags, v, rest[0] if rest else "")
    return ids


def cap(n):
    return n if 0 < n <= 24 else -1


def compare(w, frozen, paths, partial):
    folder = ar.out / "original"
    results = []
    receipts = []
    for k, data in frozen.items():
        if partial and not (folder / (k + ".json")).exists():
            continue
        d = read(folder, k)
        assert (
            d["manifest"] == data["manifest"]
            and d["stats"]["digest"] == data["digest"]
            and d["input"] == data["full_stamp"]
        )
        receipts.append(receipt("original", d))
        ids = search(d, folder)
        for i, name, role in d["rows"]:
            for mode, j in (("values", 0), ("receiver", 1)):
                idx = (k, i, mode)
                old = paths[idx]
                root = old["status"] == "direct_root"
                assert root == bool(role) and name == old["method"]
                n, flags, v, route = ids.get((j, i), (-1, 0, 0, ""))
                a, af, _av, assigned = ids.get((j + 2, i), (-1, 0, 0, ""))
                p, pf, pv, _ = ids.get((j + 4, i), (-1, 0, 0, ""))
                assert (cap(n), n) == (int(old["distance"]), int(old["unlimited"]))
                assert cap(n) < 0 or v == int(old["start"])
                cross = int(bool(flags & 4))
                passed = int(n > 0 and not cross)
                if cap(n) > 0:
                    assert cross == int(int(old["different_site"]) > 0)
                sub = -1
                if not root:
                    r = w[idx]
                    sub = int(r["retained"])
                    assert int(r["baseline"]) == cap(n)
                    assert int(r["cross"]) == (cross if cap(n) > 0 else 0)
                    assert a < 0 or 0 < n <= a
                    if passed:
                        assert n == a
                    if sub > 0:
                        assert 0 < a <= sub, (idx, sub, a)
                results.append(
                    {
                        "issue": k,
                        "strict": int(data["strict"]),
                        "trace_free": int(data["trace_free"]),
                        "method_id": i,
                        "mode": mode,
                        "root": int(root),
                        "ordinary": n,
                        "ordinary24": cap(n),
                        "ordinary_flags": flags,
                        "cross": cross,
                        "first_passes": passed,
                        "subgraph24": "" if root else sub,
                        "walk": a,
                        "walk24": cap(a),
                        "walk_flags": af,
                        "repeat": int(bool(af & 8)),
                        "pair": p,
                        "pair_flags": pf,
                        "pair_start": pv,
                        "ordinary_route": route,
                        "walk_route": assigned,
                    }
                )
    return results, receipts


def summary(rows):
    groups = defaultdict(list)
    for r in rows:
        for label in ("all", "strict", "trace_free"):
            if label != "all" and not r[label]:
                continue
            groups[label, r["mode"], r["root"]].append(r)
    out = []
    for (group, mode, root), records in sorted(groups.items()):
        for depth in ("24", "unbounded"):

            def seen(n, depth=depth):
                return n > 0 and (depth == "unbounded" or n <= 24)

            masks = defaultdict(set)
            for x in records:
                k, m = x["issue"], x["method_id"]
                ordinary = x["ordinary"]
                a = x["walk"]
                good = seen(a)
                sub = not root and x["subgraph24"] > 0
                flag = seen(ordinary) and bool(x["cross"])
                for key, val in {
                    "eligible": True,
                    "ordinary": seen(ordinary),
                    "conflict": flag,
                    "passed": seen(ordinary) and not flag,
                    "subgraph24": sub,
                    "walk": good,
                    "recovered": good and flag,
                    "tied": good and flag and a == ordinary,
                    "longer": good and flag and a > ordinary,
                    "lost": flag and not good,
                    "extra_vs_subgraph": good and not sub,
                    "shorter_than_subgraph": sub and 0 < a < x["subgraph24"],
                    "beyond24": good and a > 24,
                    "repeat": good and x["repeat"],
                    "pair": seen(x["pair"]),
                    "repeat_pair": seen(x["pair"]) and x["pair_flags"] & 8,
                }.items():
                    masks[key].update([(k, m)] if val else [])
            for unit in ("edits", "reports"):
                sets = {
                    key: val if unit == "edits" else {k for k, m in val}
                    for key, val in masks.items()
                }
                sets["new_over_first"] = sets["walk"] - sets["passed"]
                sets["new_over_subgraph"] = sets["walk"] - sets["subgraph24"]
                out.append(
                    {
                        "group": group,
                        "mode": mode,
                        "root": root,
                        "depth": depth,
                        "unit": unit,
                        **{
                            f: len(s) if not root or "subgraph" not in f else ""
                            for f, s in sets.items()
                        },
                    }
                )
    return out


def main(partial=False):
    def index(rows):
        return {(r["issue"], int(r["method_id"]), r["mode"]): r for r in rows}

    with (base / "cases.csv").open() as f:
        cases = {r["issue"]: r for r in csv.DictReader(f)}
    with gzip.open(base / "paths.csv.gz", "rt") as f:
        paths = index(csv.DictReader(f))
    with Path("results/recombined.csv").open() as f:
        sub = index(csv.DictReader(f))
    assert (len(cases), len(paths), len(sub)) == (271, 1944, 1700)
    rows, receipts = compare(sub, cases, paths, partial)
    if not partial:
        assert len(rows) == len(paths) and len(receipts) == len(cases)
        assert sum(not r["root"] for r in rows) == len(sub)
        assert len({(r["issue"], r["method_id"], r["mode"]) for r in rows}) == len(rows)
    dest = ar.out / "partial" if partial else RESULT
    dest.mkdir(exist_ok=True, parents=True)
    s = summary(rows)
    csvout(dest / "original.csv", receipts)
    csvout(dest / "original-groups.csv", s)
    tsvout(dest / "original-walks.tsv.gz", rows)
    print(
        "verified",
        len(receipts),
        "graphs",
        len(rows) // 2,
        "edits",
        sum(r["checkedArguments"] for r in receipts),
        "argument checks",
    )
    for r in s:
        if r["unit"] == "edits" and r["group"] == "all" and not r["root"]:
            print(
                *(
                    r[k]
                    for k in (
                        "mode",
                        "depth",
                        "eligible",
                        "ordinary",
                        "passed",
                        "subgraph24",
                        "walk",
                        "repeat",
                    )
                )
            )


def verify_exports():
    """Reconcile the published diagnostics without needing any source mirrors."""

    def index(rows):
        result = {(r["issue"], r["method_id"], r["mode"]): r for r in rows}
        assert len(result) == len(rows)
        return result

    with (base / "cases.csv").open() as f:
        parents = {r["issue"]: r for r in csv.DictReader(f)}
    with (RESULT / "original.csv").open() as f:
        graphs = list(csv.DictReader(f))
    assert len(graphs) == len(parents) == 271
    for g in graphs:
        parent = parents.pop(g["issue"])
        for attr in (
            "digest",
            "manifest",
            "parsed",
            "methods",
            "nodes",
            "edges",
            "logs",
            "frameCalls",
        ):
            assert g[attr] == parent[attr]
        assert g["input"] == parent["full_stamp"]
        assert g["operandMismatch"] == g["siteMissing"] == "0"
        assert g["checkedArguments"] == g["edge_argument"]
        assert g["checkedReturns"] == g["edge_return"]
    with gzip.open(base / "paths.csv.gz", "rt") as f:
        paths = index(list(csv.DictReader(f)))
    with Path("results/recombined.csv").open() as f:
        saved = index(list(csv.DictReader(f)))
    with gzip.open(RESULT / "original-walks.tsv.gz", "rt") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    assert len(rows) == len(paths) == 1944 and len(saved) == 1700
    typed = []
    for key, r in index(rows).items():
        old = paths.pop(key)
        for field in ("strict", "trace_free"):
            assert r[field] == old[field]
        root = old["status"] == "direct_root"
        assert int(r["root"]) == int(root)
        ordinary, walk = int(r["ordinary"]), int(r["walk"])
        assert ordinary == int(old["unlimited"])
        assert cap(ordinary) == int(old["distance"]) == int(r["ordinary24"])
        assert cap(walk) == int(r["walk24"])
        for name in ("ordinary", "walk"):
            path = list(map(int, r[name + "_route"].split()))
            assert len(path) == int(r[name]) + 1
            assert bool(int(r[name + "_flags"]) & 8) == (len(set(path)) < len(path))
        assert not int(r["walk_flags"]) & 4 and not int(r["pair_flags"]) & 4
        assert int(r["repeat"]) == bool(int(r["walk_flags"]) & 8)
        cross = int(r["cross"])
        assert bool(int(r["ordinary_flags"]) & 4) == bool(cross)
        assert int(r["first_passes"]) == int(ordinary > 0 and not cross)
        if cap(ordinary) > 0:
            assert r["ordinary_route"].split()[0] == old["start"]
            assert cross == int(int(old["different_site"]) > 0)
        if not root:
            sub = saved.pop(key)
            assert sub["baseline"] == r["ordinary24"]
            assert sub["retained"] == r["subgraph24"]
            assert int(sub["cross"]) == (cross if cap(ordinary) > 0 else 0)
            assert walk < 0 or 0 < ordinary <= walk
            if int(sub["retained"]) > 0:
                assert 0 < walk <= int(sub["retained"])
            if not cross and ordinary > 0:
                assert walk == ordinary
        typed.append(
            {
                k: int(v)
                if k not in ("issue", "mode", "ordinary_route", "walk_route") and v
                else v
                for k, v in r.items()
            }
        )
    assert not paths and not saved
    with (RESULT / "original-groups.csv").open() as f:
        assert list(csv.DictReader(f)) == [
            {k: str(v) for k, v in row.items()} for row in summary(typed)
        ]
    print(
        "verified 271 graph identities, 1944 ordinary and compatible walks, 1700 subgraph comparisons"
    )


if __name__ == "__main__":
    if "--verify" in sys.argv:
        verify_exports()
    else:
        main("--partial" in sys.argv)
