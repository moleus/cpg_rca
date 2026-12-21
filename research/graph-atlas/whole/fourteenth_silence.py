"""Exploratory audit of upstream log availability. No Atlas rankings are used.

Inputs from research/rca-evidence/quality/rpc at 61aee5224dc357846c9017a79742b81e2ff782aa.
"""

import csv
import hashlib
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

HASHES = {
    "service": "e71f036b79972e926ddeeaeae2be09a0e3ed3fc019c73a7d46f2c0a17795de7e",
    "raw": "ac9324bf5b1575b635e4ad9434f59f944fb627784d42115fe31186c7e1f32235",
    "loss": "2ae93928c4f13a17e525d57e567e77fef4d5df6baba8c9b34169b0a585eb22dd",
}


def table(path, name):
    f = path / (name + ".csv")
    assert hashlib.sha256(f.read_bytes()).hexdigest() == HASHES[name]
    with f.open() as stream:
        return list(csv.DictReader(stream))


def save(path, rows):
    with path.open("w") as f:
        out = csv.DictWriter(f, rows[0], lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def pairs(x):
    return sum(n * (n - 1) // 2 for n in x)


def conditional(rows, rule):
    """Shuffle whole affected scenarios among services within each fault type."""
    services = sorted({r["service"] for r in rows})
    blocks = defaultdict(list)
    totals = Counter()
    for r in rows:
        unit = services.index(r["service"])
        bad = int(rule(r))
        blocks[r["fault"]].append((unit, bad))
        totals[unit] += bad
    assert len(services) == 5 and len(blocks) == 6
    distribution = Counter({(0,) * 5: 1})
    for units in blocks.values():
        affected = sum(v for _, v in units)
        choices = list(combinations([i for i, _ in units], affected))
        nxt = Counter()
        for state, n in distribution.items():
            for subset in choices:
                nxt[tuple(x + int(i in subset) for i, x in enumerate(state))] += n
        distribution = nxt
    stat = pairs(totals.values())
    tail = sum(n for x, n in distribution.items() if pairs(x) >= stat)
    denom = sum(distribution.values())
    return {
        "scenarios": len(rows),
        "affected": sum(totals.values()),
        "same_service_pairs": stat,
        "tail": tail,
        "assignments": denom,
        "p_upper": tail / denom,
    }


def main(root, out):
    out.mkdir(exist_ok=True, parents=True)
    primary = table(root, "raw")
    service = table(root, "service")
    loss = table(root, "loss")
    targets = {r["case"]: r for r in service if int(r["target"])}
    assert len(targets) == len(loss) == len(primary) == 360
    assert targets.keys() == {r["case"] for r in loss} == {r["case"] for r in primary}
    assert all(
        int(r["rows"]) == int(r["index_rows"])
        and int(r["parquet_nulls"]) == int(r["message_diff"]) == int(r["empty_to_null"])
        and not any(int(r[k]) for k in ("unpaired", "time_diff", "service_diff"))
        for r in primary
    )
    assert sum(int(r["rows"]) for r in primary) == 49652771
    assert sum(int(r["empty_to_null"]) for r in primary) == 139290
    groups = defaultdict(list)
    services = defaultdict(Counter)
    for r in loss:
        t = targets[r["case"]]
        assert (r["dataset"], r["service"]) == (t["dataset"], t["service"])
        a = services[r["dataset"], r["service"]]
        a["runs"] += 1
        present = int(t["has_file"])
        both = min(int(t["spans_pre"]), int(t["spans_post"])) > 0
        silent = int(t["total"]) == 0
        assert int(t["total"]) == int(t["pre"]) + int(t["post"])
        a["no_file"] += 1 - present
        a["no_target"] += silent
        a["no_pre_with_file"] += present and not int(t["pre"])
        a["no_post_with_file"] += present and not int(t["post"])
        a["paired"] += present and int(t["with_trace"])
        a["active_both"] += present and both
        a["active_silent"] += present and both and silent
        a["hits_available"] += int(r["actual"]) == 1
        a["hits_first_line"] += int(r["single"]) == 1
        if r["dataset"].startswith("RE2-"):
            groups[r["dataset"], r["service"], r["scenario"].rsplit("_", 1)[1]].append(
                t
            )
    coverage = [
        {"dataset": k, "service": s, **a} for (k, s), a in sorted(services.items())
    ]
    for k in (
        "runs",
        "no_file",
        "no_target",
        "no_pre_with_file",
        "no_post_with_file",
        "paired",
        "active_both",
        "active_silent",
        "hits_available",
        "hits_first_line",
    ):
        print(k, sum(r[k] for r in coverage))
    save(out / "silence-services.csv", coverage)
    scenarios = []
    for (dataset, service_name, fault), reps in sorted(groups.items()):
        assert len(reps) == 3
        used = [r for r in reps if int(r["has_file"])]
        scenarios.append(
            {
                "dataset": dataset,
                "service": service_name,
                "fault": fault,
                "files": len(used),
                "missing": sum(not int(r["total"]) for r in used),
                "pre_missing": sum(not int(r["pre"]) for r in used),
                "post_missing": sum(not int(r["post"]) for r in used),
            }
        )
    assert len(scenarios) == 90
    save(out / "silence-scenarios.csv", scenarios)
    results = []
    for ds in sorted({r["dataset"] for r in scenarios}):
        rows = [r for r in scenarios if r["dataset"] == ds and r["files"] == 3]
        for rule, fn in [
            ("any", lambda r: r["missing"] > 0),
            ("majority", lambda r: r["missing"] >= 2),
            ("all", lambda r: r["missing"] == 3),
            ("before", lambda r: r["pre_missing"] > 0),
            ("after", lambda r: r["post_missing"] > 0),
        ]:
            results.append({"dataset": ds, "rule": rule, **conditional(rows, fn)})
    save(out / "silence-tests.csv", results)


if __name__ == "__main__":
    assert __debug__
    main(Path(sys.argv[1]), Path(sys.argv[2]))
