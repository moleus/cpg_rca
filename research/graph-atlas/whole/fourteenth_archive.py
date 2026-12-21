"""Reconcile the archived 1,482 Java reports and the 30 service runs without executing archive code."""

import csv
import hashlib
import io
import json
import statistics
import sys
import zipfile
from collections import Counter
from pathlib import Path

from fourteenth_tables import save, sign


def rank(votes, label):
    totals = Counter()
    for channel in votes:
        for service, score in channel.items():
            if score > 0:
                position = 1 + sum(other > score for other in channel.values())
                totals[service] += 1 / (60 + position)
    size = len(totals)
    place = sum(x >= totals[label] for x in totals.values()) if label in totals else 0
    return place, size


def order_checks(pairs, sequences, reports):
    def ids(rows):
        keys = {r["issue"] for r in rows}
        assert len(keys) == len(rows)
        return keys

    assert len(pairs) == 359 and len(sequences) == 177
    assert ids(sequences) < ids(pairs) < ids(reports)
    assert all(3 <= int(r["n"]) <= 5 for r in sequences)
    assert all(int(r["limit"]) == 0 for r in pairs + sequences)
    assert Counter(r["typ"] for r in pairs) == {
        "thread": 140,
        "object": 9,
        "near": 177,
        "report": 33,
    }
    groups = []
    for label, rows, key, order, rev, text, graph in (
        ("pair", pairs, "typ", "ordered", "reverse", "text", "graph"),
        ("long", sequences, "kind", "order_found", "reverse_found", "matched", "full"),
    ):
        cuts = {"all": rows}
        for r in rows:
            cuts.setdefault(r[key], []).append(r)
            if label == "pair" and r["uuid"] == "True":
                cuts.setdefault("shared_uuid", []).append(r)
        for group, subset in cuts.items():
            fwd = [r for r in subset if int(r[order])]
            result = {
                "unit": label,
                "group": group,
                "reports": len(subset),
                "forward": len(fwd),
                "reverse": sum(int(r[rev]) for r in subset),
                "both": sum(int(r[rev]) for r in fwd),
                "shrunk_given_forward": sum(
                    int(r["bag_size"]) > int(r["order_size"]) for r in fwd
                ),
                "bag_given_forward": sum(int(r["bag_size"]) for r in fwd),
                "order_given_forward": sum(int(r["order_size"]) for r in fwd),
                "bag_hit": sum(int(r["bag_hit"]) for r in subset),
                "order_hit": sum(int(r["order_hit"]) for r in subset),
            }
            for signal, prefix in (("matched", text), ("graph", graph)):
                counts = Counter(
                    tuple(
                        1 <= int(r[prefix + "_" + direction]) <= 10
                        for direction in ("bag", "order")
                    )
                    for r in subset
                )
                result[signal + "_bag"] = counts[True, True] + counts[True, False]
                result[signal + "_order"] = counts[True, True] + counts[False, True]
                result[signal + "_gain"] = counts[False, True]
                result[signal + "_loss"] = counts[True, False]
            groups.append(result)
    save("archive-order", groups)


def main(path):
    assert (
        hashlib.sha256(path.read_bytes()).hexdigest()
        == "d7d94e20ce395055a528d9df5c28c69b02ddda679e448c994466187e82de0e2c"
    )
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        for line in archive.read("SHA256SUMS").decode().splitlines():
            h, n = line.split(maxsplit=1)
            assert h == hashlib.sha256(archive.read(n.removeprefix("./"))).hexdigest()

        def table(name):
            return list(
                csv.DictReader(io.StringIO(archive.read(name).decode("utf-8-sig")))
            )

        runs = {r["case"]: r for r in table("boutique.csv")}
        raw = list(map(json.loads, archive.read("ob.jsonl").splitlines()))
        reports = table("cases.csv")
        assert len({r["fix"] for r in reports}) == 1482
        order_checks(table("ordered.csv"), table("longer.csv"), reports)
    assert len(raw) == len(runs) == 30
    assert len({r["issue"] for r in reports}) == len(reports) == 1482
    assert set(runs) == {r["case"] for r in raw}
    assert sorted(Counter((r["label"], r["fault"]) for r in raw).values()) == [3] * 10
    rows = []
    for r in raw:
        k = r["case"]
        start = [
            r["logs"][n] for n in ("error_change", "stack_change", "volume_change")
        ]
        pools = {}
        for variant, extra in (
            ("logs", []),
            ("scoped", [r["scoped_rpc"]]),
            ("all", [r["all_rpc"]]),
        ):
            pos, n = rank(start + extra, r["label"])
            pools[variant] = {
                name for ch in start + extra for name, value in ch.items() if value > 0
            }
            assert n == len(pools[variant])
            assert pos == int(runs[k][variant])
            if variant == "logs":
                assert n == int(runs[k]["available"])
            assert pos > 0
            rows.append(
                {
                    "case": k,
                    "label": r["label"],
                    "fault": r["fault"],
                    "variant": variant,
                    "rank": pos,
                    "positive_candidates": n,
                    "names": "|".join(sorted(pools[variant])),
                    "random_top1": 1 / n,
                    "random_mrr": sum(1 / i for i in range(1, n + 1)) / n,
                }
            )
        assert pools["logs"] == pools["scoped"]
        assert pools["all"] == pools["logs"] | {"productcatalogservice"}
        assert "productcatalogservice" not in pools["logs"]
    save("archive-services", rows)
    for variant in ("logs", "scoped", "all"):
        data = [r for r in rows if r["variant"] == variant]
        print(
            variant,
            Counter(r["positive_candidates"] for r in data),
            *[
                round(statistics.mean(r[f] for r in data), 6)
                for f in ("random_top1", "random_mrr")
            ],
        )
    groups = {"all": reports}
    for r in reports:
        direct = r["stage"] != "replicate" and int(r["d"]) == 1
        for g in (
            "direct" if direct else "remaining",
            "stack" if int(r["stack_report"]) else "no_stack",
            "single" if int(r["n"]) == 1 else "multiple",
            "replicate" if r["stage"] == "replicate" else "base_transfer",
        ):
            groups.setdefault(g, []).append(r)
        if int(r["d"]) == 1:
            groups.setdefault("direct_all_stages", []).append(r)
    result = []
    for name, g in groups.items():
        by_project = Counter()
        hits = Counter()
        for r in g:
            a, b = (int(0 < int(r[c]) <= 10) for c in ("orig_simple", "orig_full"))
            hits[a, b] += 1
            by_project[r["p"]] += b - a
        result.append(
            {
                "group": name,
                "reports": len(g),
                "projects": len(by_project),
                "median_methods": statistics.median(int(r["methods"]) for r in g),
                "simple": hits[1, 0] + hits[1, 1],
                "graph": hits[0, 1] + hits[1, 1],
                "gain": hits[0, 1],
                "loss": hits[1, 0],
                "p_project": sign(by_project),
            }
        )
    save("archive-methods", result)


if __name__ == "__main__":
    assert __debug__
    main(Path(sys.argv[1]))
