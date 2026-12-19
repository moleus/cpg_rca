"""Standard library checks for the released tables; independent of model fitting."""

from common_a import AD, read, cases, registry, indexed, by
from collections import Counter
import gzip, sys, json, subprocess
from math import isclose


def rank(r, k, n=10):
    return int(0 < int(r[k]) <= n)


def run():
    assert __debug__
    source = cases()
    cv = indexed(read("cv.csv"))
    rows = read("casebook.csv")
    keys = set(source)
    assert len(registry()) == 9066 and len(keys) == 3356 and len(by(rows, "repo")) == 10
    assert keys == set(cv) == set(indexed(rows)) == set(indexed(read("evidence.csv")))
    clean = [r for r in rows if int(r["hard_clean"])]
    strict = [r for r in rows if int(r["strict_clean"])]
    assert len(clean) == 1468 and len(strict) == 703
    for r in rows:
        k = r["issue"]
        assert (
            all(r[t] == x for t, x in cv[k].items()) and r["repo"] == source[k]["repo"]
        )
        assert int(r["can_gate"]) <= int(r["can_gate_flow"]) <= int(r["can_graph"])
        assert int(r["can_jvm"]) <= int(r["can_graph"])
        assert int(r["can_graph"]) == int(int(r["graph"]) > 0)
    for project in by(rows, "repo"):
        with gzip.open(AD / "forests" / (project + ".json.gz")) as f:
            m = json.load(f)
        assert set(m["train"]) == set(by(rows, "repo")) - {project}
        assert len(m["models"]) == 10 and all(
            len(entry["artifact"][1]) == 45 for entry in m["models"].values()
        )
    for name, pop in [("all", rows), ("strict", strict), ("clean", clean)]:
        for agg in read("scores.csv"):
            if agg["group"] != name:
                continue
            k = agg["m"]
            assert len(pop) == int(agg["n"])
            for n in (1, 3, 10, 30):
                assert sum(rank(r, k, n) for r in pop) == int(agg["k" + str(n)])
            mrr = sum(1 / int(r[k]) for r in pop if rank(r, k, 30)) / len(pop)
            assert isclose(mrr, float(agg["mrr30"]), abs_tol=5.1e-7)
        for t in read("contrasts.csv"):
            if t["group"] != name:
                continue
            d = Counter(rank(r, t["new"]) - rank(r, t["old"]) for r in pop)
            assert d[1] == int(t["wins"]) and d[-1] == int(t["losses"])
    assert [
        sum(rank(r, k) for r in clean)
        for k in [
            "text",
            "calls",
            "headers",
            "jvm",
            "graph",
            "history",
            "fusion",
            "gate",
            "gate_flow",
        ]
    ] == [306, 303, 347, 347, 340, 346, 357, 80, 88]
    assert sum(int(r["can_graph"]) for r in clean) == 893
    new = [r for r in clean if int(r["can_graph"]) > int(r["can_jvm"])]
    assert len(new) == 33 and min(int(r["graph"]) for r in new) == 16
    assert (
        sum(
            any(rank(r, t) for t in "text headers jvm graph history measures".split())
            for r in clean
        )
        == 441
    )
    candidates = read("candidates.csv")
    for r, loc in zip(candidates, read("locations.csv.gz"), strict=True):
        assert all(r[t] == loc[t] for t in ["issue", "file", "byte"])
        assert (
            1 <= int(r["rank"]) <= 10
            and int(r["hi"]) >= int(r["lo"]) > 0
            and loc["path"].endswith(".java")
        )
    grouped = by(candidates, "issue")
    assert set(grouped) == keys
    for k, g in grouped.items():
        assert len(g) <= 10 and rank(cv[k], "graph") == any(int(r["match"]) for r in g)
    headers = indexed(read("header_rows.csv"))
    assert (
        set(headers) == keys and sum(int(r["n"]) > 0 for r in headers.values()) == 2094
    )
    for k, r in headers.items():
        assert cv[k]["headers"] == r["actual"] == r["digits"] == r["ascii"]
        assert r["base"] == r["duplicate"]
        if r["donor_issue"]:
            assert (
                k != r["donor_issue"] and cv[k]["repo"] == cv[r["donor_issue"]]["repo"]
            )
    assert [
        sum(rank(headers[r["issue"]], key) for r in clean)
        for key in ["base", "actual", "types", "body", "donor"]
    ] == [306, 347, 317, 345, 292]
    audit = indexed(read("name_audit.csv"))
    robust = [
        headers[r["issue"]]
        for r in clean
        if int(r["unmodified"])
        and not int(audit[r["issue"]]["add_jvm_method"])
        and not int(audit[r["issue"]]["add_jvm_file"])
    ]
    assert len(robust) == 606 and [
        sum(rank(r, k) for r in robust)
        for k in ["base", "actual", "body", "types", "donor"]
    ] == [76, 92, 88, 82, 72]
    assert sum(float(r["days"]) >= 90 for r in rows) == 423
    assert sum(int(r["events"]) for r in rows) == 17225
    assert sum(int(r["anchored"]) for r in rows) == 9530
    assert sum(int(r["events"]) >= 10 for r in rows) == 383
    machines = read("machine_apache.csv")
    assert len(machines) == 797 and len(set(r["issue"] for r in machines)) == 556
    assert sum(int(r["valid"]) for r in machines) == 12416 and all(
        int(r["miss"]) == int(r["added"]) == 0 for r in machines
    )
    seq = [r for r in machines if int(r["events"]) >= 2]
    assert len(seq) == 263 and [
        sum(int(r[t]) for r in seq) for t in ["full", "fragment", "partial"]
    ] == [89, 100, 106]
    assert (
        len(machines)
        + len(read("machine_excluded.csv"))
        + len(json.loads((AD / "machine_cap.json").read_text()))
        == 5750
    )
    for m, rr in by(read("machine_folds.csv"), "model").items():
        assert len(rr) == 10 and sum(int(r["valid"]) for r in rr) == 64
        if m in ("fsm", "both"):
            assert all(
                r["valid"] == r["accepted"]
                and int(r["false_accept"]) == (192 if m == "fsm" else 0)
                for r in rr
            )
    for m in ["follow_rows.csv", "reserve_rows.csv", "name_audit.csv"]:
        assert set(indexed(read(m))) == keys
    assert len(read("meter_rows.csv")) == 3840 and len(read("meters.csv")) == 24
    matrix = [r for r in read("runtime/matrix.csv") if r["bin"] == "all"]
    assert len(matrix) == 4 and sum(int(r["n"]) for r in matrix) == 328288
    assert all(int(r["fail_after"]) == int(r["fail_intervention"]) == 0 for r in matrix)
    subprocess.run([sys.executable, "-S", "verify.py"], cwd=AD / "runtime", check=True)
    print(
        "OK 3356 cases, 10 folds, 100 models, 1468 hard, 703 strict, 606 stable without names,",
        len(candidates),
        "locations, 797 machines, 4 JVM cases",
    )


if __name__ == "__main__":
    run()
