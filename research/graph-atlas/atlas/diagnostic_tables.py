"""Combine complete intakes and audit the public tables without source, JVM or labels."""
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path("whole/results")
DEFAULT = ROOT / "diagnostic-rules"
GROUPS = {"development": ["sixteenth"],
          "transfer": "ninth tenth eleventh twelfth thirteenth fourteenth fifteenth".split()}
TABLES = ("cases", "ranks", "marks")
KINDS = ("field", "dispatch", "clause")
ARMS = ("base", *KINDS, "no_field", "no_dispatch", "no_clause", "union",
        "flat_dispatch", "flat_union", "dispatch_with_tests", "flat_with_tests")


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open("w") as f:
        out = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def expected(group):
    dev = group == "development"
    path = ROOT / "sixteenth/evaluation/cases.csv" if dev else Path("results/failed-cases.csv")
    raw = read(path)
    refs = {(r.get("wave", "sixteenth"), r["issue"]): r for r in raw}
    assert len(raw) == len(refs) == (3 if dev else 240)
    return refs


def levels(marks, arm):
    # Reconstruct promotions by numeric id independently of the array implementation.
    result = Counter()
    for m in marks:
        k = m["kind"] if m["kind"] in ("field", "dispatch") else "clause"
        if arm.endswith("_with_tests"):
            if k != "dispatch":
                continue
        elif m["production"] != "1":
            continue
        if arm == "base" or arm == "no_" + k or arm in KINDS and k != arm:
            continue
        if arm == "flat_dispatch" and k != "dispatch":
            continue
        level = 1 if k == "dispatch" and arm.startswith("flat_") else int(m["tier"])
        result[m["id"]] = max(result[m["id"]], level)
    return Counter(result.values())


def audit(group, cases, ranks, marks):
    refs = expected(group)
    key = lambda r: (r["wave"], r["issue"])
    assert len(cases) == len(refs) and set(map(key, cases)) == refs.keys()
    assert len(ranks) == len(cases) * len(ARMS)
    sites, scores = defaultdict(list), defaultdict(dict)
    for m in marks:
        assert key(m) in refs and m["kind"] in ("field", "dispatch", "producer", "assembly")
        assert m["tier"] in ("1", "2") and m["production"] in ("0", "1")
        sites[key(m)].append(m)
    for r in ranks:
        assert key(r) in refs and r["arm"] not in scores[key(r)]
        scores[key(r)][r["arm"]] = r
    for c in cases:
        k = key(c)
        ref, points, arms = refs[k], sites[k], scores[k]
        assert c["repo"] == ref["repo"] and set(arms) == set(ARMS)
        assert c["initial_rank"] == ref.get("initialized" if group == "development" else "initial")
        assert c["base_rank"] == ref.get("registered", ref.get("recovered_rank")) == arms["base"]["rank"]
        assert c["pool"] == ref["pool"] and int(c["declarations"]) <= int(c["pool"])
        assert c["status"] in ("complete", "failed", "no_trigger")
        assert (c["status"] != "no_trigger") == any(int(c[t + "_screen"]) for t in KINDS)
        if c["status"] == "complete":
            assert c["compiler_paths"] == c["expected"]
            assert c["compiler_visited"] == c["compiler_methods"] == c["declarations"]
        else:
            assert not points and not c["compiler_paths"]
        for m in points:
            assert 0 < int(m["id"]) <= int(c["declarations"])
        for arm, r in arms.items():
            n = levels(points, arm)
            assert (int(r["tier1"]), int(r["tier2"])) == (n[1], n[2])
            if arm in KINDS:
                assert int(c[arm + "_methods"]) == n[1] + n[2]
                assert int(c[arm + "_preferred"]) == n[2]
            assert r["pool"] == c["pool"]
            rank = int(r["rank"])
            assert 0 < rank == int(r["ahead"]) + int(r["tied"]) <= int(c["pool"])
            assert int(r["tied"]) >= 1 and int(r["hit"]) == (rank <= 10)
            assert 0 <= int(r["promoted_gold"]) <= n[1] + n[2]
            if not n:
                assert r["score_sha256"] == c["base_sha256"] and r["rank"] == c["base_rank"]
    return scores


def summarize(group, cases, ranks, marks):
    scores = audit(group, cases, ranks, marks)
    def row(arm, part):
        own = [scores[c["wave"], c["issue"]][arm] for c in part]
        pairs = [(int(c["base_rank"]), int(r["rank"])) for c, r in zip(part, own, strict=True)]
        return dict(arm=arm, n=len(part), repos=len({r["repo"] for r in part}),
                    pool=sum(int(r["pool"]) for r in own), pool_change=0,
                    active=sum(int(r["tier1"]) + int(r["tier2"]) > 0 for r in own),
                    better=sum(a > b for a,b in pairs), worse=sum(a < b for a,b in pairs),
                    top1=sum(b == 1 for a,b in pairs), top3=sum(b <= 3 for a,b in pairs),
                    top10=sum(b <= 10 for a,b in pairs), gains=sum(a > 10 >= b for a,b in pairs),
                    losses=sum(a <= 10 < b for a,b in pairs), ties=sum(int(r["tied"]) > 1 for r in own))
    summary = [row(arm, cases) for arm in ARMS]
    waves = []
    for wave in GROUPS[group]:
        part = [r for r in cases if r["wave"] == wave]
        tot = lambda field: sum(int(c[field] or 0) for c in part)
        stats = {t: sum(c["status"] == t for c in part) for t in ("no_trigger", "complete", "failed")}
        waves.append(dict(wave=wave, **stats, **{k: tot(k + "_screen") for k in KINDS},
                          paths=tot("compiler_paths"), visited=tot("compiler_visited"),
                          base10=row("base", part)["top10"], **row("union", part)))
    return {"summary": summary, "waves": waves}


def combine(group, folder, dest):
    dest.mkdir(exist_ok=True, parents=True)
    data = {}
    for table in TABLES:
        parts = [(folder / f"{w}-{table}.csv").read_bytes().splitlines(keepends=True)
                 for w in GROUPS[group]]
        assert len({p[0] for p in parts}) == 1
        output = dest / (table + ".csv")
        output.write_bytes(parts[0][0] + b"".join(line for p in parts for line in p[1:]))
        data[table] = read(output)
    for name, rows in summarize(group, **data).items():
        write(dest / (name + ".csv"), rows)


def verify(group, dest):
    tables = {t: read(dest / (t + ".csv")) for t in TABLES}
    for name, rows in summarize(group, **tables).items():
        assert read(dest / (name + ".csv")) == [{k: str(v) for k,v in r.items()} for r in rows]
    print(group, "verified", *(len(rows) for rows in tables.values()))


if __name__ == "__main__":
    assert __debug__
    for group in sys.argv[3:] or GROUPS:
        dest = (Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT) / group
        if len(sys.argv) > 1 and sys.argv[1] != "check":
            combine(group, Path(sys.argv[1]), dest)
        verify(group, dest)
