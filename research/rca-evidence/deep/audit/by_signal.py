"""From deep/ run python audit/by_signal.py. Optional --check-overlap uses Git."""

import csv
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
SHARED = {"ozone", "activemq", "accumulo", "storm"}
INVENTORY = "2c7ab06a2821be2101cbebb4914e3086f1947719:research/graph-atlas/results/external-overlap.csv"


def index(*paths):
    data = {}
    for path in paths:
        with path.open() as stream:
            for row in csv.DictReader(stream):
                assert row["issue"] not in data
                data[row["issue"]] = row
    return data


def prepare():
    names = index(HERE / "names.csv")
    files = index(BASE / "files_test.csv", BASE / "fresh/files_fresh.csv")
    exact = index(BASE / "exact_methods.csv", BASE / "fresh/exact_methods.csv")
    assert len(names) == 2060 and names.keys() == files.keys()
    shared = {k for k, r in names.items() if r["repo"] in SHARED}
    assert len(shared) == 653
    if "--check-overlap" in sys.argv:
        raw = subprocess.check_output(["git", "show", INVENTORY], cwd=BASE, text=True)
        assert (
            names.keys() & {r["issue"] for r in csv.DictReader(raw.splitlines())}
            == shared
        )
    for key, row in names.items():
        f, e = files[key], exact[key]
        assert row["repo"] == f["repo"] == e["repo"]
        site = bool(int(row["has_site"]))
        assert site == bool(int(f["sites"])) == bool(int(e["has_site"]))
        assert row["direct"] == f["method_direct"] == e["direct"]
        assert all(
            bool(int(row[t])) == bool(int(row["reachable"]))
            for t in ("location", "calls", "location32", "calls32")
        )
        assert int(row["direct"]) <= int(e["local"]) <= int(f["file_direct"]) <= site
        if not site:
            place = "no-site"
        elif not int(f["file_direct"]):
            place = "other"
        else:
            place = "direct" if int(row["direct"]) else "same"
        yield {
            **row,
            "shared": key in shared,
            "frames": bool(int(f["frames"])),
            "place": place,
            "away_method": site and not int(e["local"]),
            "bm25": f["bm25"],
            "caller": f["caller"],
        }


def pair(rows, before, after):
    def hits(tag):
        return {r["issue"] for r in rows if 0 < int(r[tag]) <= 10}

    a, b = hits(before), hits(after)
    return f"{len(a)}→{len(b)} (+{len(b - a)}/−{len(a - b)})"


def control(rows):
    from name_rank import batches, dot, rank, records

    weights = json.loads((HERE / "names_coefficients.json").read_text())["models"][
        "calls32"
    ]
    for fresh, root in ((False, BASE), (True, BASE / "fresh")):
        truth = {
            r["issue"]: {(f, b) for f, b, *_ in r["methods"]}
            for r in records(root, "answers")
        }
        for item, pool in batches(fresh, False):
            key = item["issue"]
            row = rows[key]
            methods = truth[key]
            full = {k: round(dot(weights, parts), 9) for k, parts in pool.items()}
            assert rank(full, methods) == int(row["calls32"])
            off = {
                k: round(dot(weights, (a, b, d)), 9) for k, (a, b, c, d) in pool.items()
            }
            row["off"] = rank(off, methods)
            assert bool(row["off"]) == bool(int(row["reachable"]))
            if not int(row["has_site"]):
                assert off == full
            hits = {
                0 < int(row[name]) <= 10 for name in ("location32", "off", "calls32")
            }
            if row["place"] == "other" and len(hits) > 1:
                calls = {
                    name
                    for k in methods & pool.keys()
                    for name in pool[k][2]
                    if not name.endswith("_strength")
                }
                row["signals"] = ", ".join(sorted(calls)) or "—"


def disagreements(rows):
    print("\n| Issue | location32 | off | calls32 | Calls on targets in pool |")
    print("|---|---:|---:|---:|---|")
    for r in rows:
        if "signals" in r:
            print(
                f"| {r['issue']} | {r['location32']} | {r['off']} | {r['calls32']} | {r['signals']} |"
            )


def main():
    data = list(prepare())
    control({r["issue"]: r for r in data})
    print(
        "| Group | Slice | n | reachable | BM25→caller (file) | location→calls | location32→calls32 | off→calls32 |"
    )
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    fresh = [r for r in data if r["split"] == "fresh"]
    groups = {
        "all": data,
        "test": [r for r in data if r["split"] == "test"],
        "fresh": fresh,
        "shared": [r for r in fresh if r["shared"]],
        "fresh-rest": [r for r in fresh if not r["shared"]],
    }
    for group, rows in groups.items():
        slices = {
            "all": rows,
            **{
                place: [r for r in rows if r["place"] == place]
                for place in ("direct", "same", "other", "no-site")
            },
            "away-method": [r for r in rows if r["away_method"]],
        }
        for place, cases in slices.items():
            for frames in (None, True, False) if place in ("all", "other") else (None,):
                sub = [r for r in cases if frames is None or r["frames"] == frames]
                label = place + {None: "", True: " +frames", False: " −frames"}[frames]
                top10 = [
                    pair(sub, a, b)
                    for a, b in (
                        ("bm25", "caller"),
                        ("location", "calls"),
                        ("location32", "calls32"),
                        ("off", "calls32"),
                    )
                ]
                reachable = sum(int(r["reachable"]) for r in sub)
                print(
                    f"| {group} | {label} | {len(sub)} | {reachable} |",
                    " | ".join(top10),
                    "|",
                )
    disagreements(data)


if __name__ == "__main__":
    main()
