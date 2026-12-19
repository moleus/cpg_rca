"""Portable cross-checks of the headline counts from public inputs. No dependencies."""

import csv
from collections import Counter
import json
from pathlib import Path
from dependence import exact

ROOT = Path(__file__).parent


def read(name):
    with (ROOT / name).open() as f:
        return list(csv.DictReader(f))


def hits(rows, fields, expected, k=10):
    got = tuple(sum(0 < int(r[f]) <= k for r in rows) for f in fields.split())
    assert got == expected, (fields, got, expected)


def main():
    raw = (
        read("../apache/issues.csv")
        + read("../apache/validation/issues.csv")
        + read("fresh/issues.csv")
    )
    assert len(raw) == len({r["issue"] for r in raw}) == 77212
    logs = {r["issue"] for r in raw if int(r["log_lines"])}
    strict = read("../apache/cases.csv") + [
        r for r in read("fresh/links.csv") if r["strict"] == "1"
    ]
    keys = {r["issue"] for r in strict}
    assert len(strict) == len(keys) == 34683
    assert len(keys & logs) == 4185
    splits = read("sample.csv") + read("fresh/sample.csv")
    assert Counter(r["split"] for r in splits) == dict(dev=1296, test=946, fresh=1114)
    assert len({r["key"] for r in splits} & keys & logs) == 3356
    print("Apache 77212 fixed, 34683 strict, 4185 with ordinary logs, 3356 retained.")
    chrono = read("chronology.csv") + read("fresh/chronology.csv")
    verified = [r for r in chrono if r["status"] == "verified"]
    assert (len(verified), sum(r["original"] == "0" for r in verified)) == (3328, 207)
    test = read("files_test.csv")
    fresh = read("fresh/files_fresh.csv")
    hits(test, "bm25 flow nearest", (579, 576, 580))
    hits(fresh, "bm25 anchor caller flow nearest", (618, 626, 625, 605, 611))
    hits(read("fresh/asof.csv"), "bm25 caller anchor", (560, 569, 566))
    hits(
        read("audit/fresh_methods.csv"), "named flow_body nearest_body", (310, 311, 306)
    )
    away = [r for r in read("fresh/exact_methods.csv") if not int(r["direct"])]
    assert len(away) == 929
    hits(away, "named caller flow nearest", (158, 158, 158, 158))
    aligned = [r for r in read("fresh/payload.csv") if int(r["templates"])]
    assert len(aligned) == 692
    hits(aligned, "literal aligned", (311, 385))
    signals = read("learning.csv")
    hits(signals, "text location calls sources", (667, 683, 702, 691))
    names = read("audit/names.csv")
    hits(names, "location32 calls32", (684, 693))
    hits(names, "location32 calls32", (342, 332), 1)
    net = Counter()
    for r in names:
        net[r["repo"]] += int(0 < int(r["calls32"]) <= 10) - int(
            0 < int(r["location32"]) <= 10
        )
    assert (
        sum(net.values()) == net["hbase"] == 9 and exact(list(net.values())) == 0.609375
    )
    print("History, file, method, control and learning counts verified.")
    cases = read("rpc/all_cases.csv")
    assert (
        len({r["case"] for r in cases}) == len(cases) == 360
        and sum(int(r["has_logs"]) for r in cases) == 359
    )
    ob = [r for r in cases if r["dataset"] == "RE3-OB"]
    assert list(Counter(r["scenario"] for r in ob).values()) == [3] * 10
    for field, n, total in [("stack_before", 11, 11), ("stack_after", 20, 2695)]:
        assert (
            sum(int(r[field]) > 0 for r in ob) == n
            and sum(int(r[field]) for r in ob) == total
        )
    hits(
        ob,
        "error_count actual omit_stack first_line volume_change",
        (3, 18, 10, 5, 20),
        1,
    )
    original = [r for r in read("rpc/base.csv") if r["dataset"] == "RE3-OB"]
    assert all(r["scope"] == r["proto"] for r in original)
    hits(original, "logs all_rpc scope proto", (18, 24, 25, 25), 1)
    assert abs(sum(1 / int(r["scope"]) for r in original) / 30 - 0.9) < 1e-10
    tt = read("rpc/timing.csv")
    hits(tt, "raw time linked raw_avg mass linked_avg", (80, 96, 104, 106, 108, 110), 1)
    groups = Counter()
    for r in tt:
        groups[r["scenario"]] += int(r["linked"] == "1") - int(r["raw"] == "1")
    assert len(groups) == 38 and exact(list(groups.values())) == 0.0006275177001953125
    symptom = read("rpc/symptom.csv")
    assert sum(int(r["stacks"]) for r in symptom) == 1806
    assert all(int(r["target_stacks"]) == 0 for r in symptom)
    assert sum(int(r["n"]) for r in symptom if 30 <= int(r["offset"]) < 75) == 0
    early = read("rpc/gate.csv")
    hits(early, "mean linked_mean gate gate_linked", (78, 82, 99, 102), 1)
    print(
        "RCAEval 360 runs, 10 original groups, TT sign test and short windows verified."
    )
    html = (ROOT / "report.html").read_text()
    content = json.loads(
        html.split('<script id="data" type="application/json">')[1].split("</script>")[
            0
        ]
    )
    assert {r["k"] for r in content["a"]} == {r["key"] for r in splits}
    assert {r["k"] for r in content["r"]} == {r["case"] for r in cases}
    assert {r[0] for r in content["catalog"]} == {
        r["issue"] for r in read("catalog.csv")
    }
    print("Interactive report includes all public case keys.")


if __name__ == "__main__":
    main()
