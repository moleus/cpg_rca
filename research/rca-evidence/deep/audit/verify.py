"""Independent checks of the published CSVs. No third-party modules or raw data."""

import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEEP = HERE.parent


def read(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def key(r):
    return r["mode"], r["issue"]


def hits(rows, tag):
    return {key(r) for r in rows if 1 <= int(r[tag]) <= 10}


def check(group):
    base = DEEP / "fresh" if group == "fresh" else DEEP
    cases = (
        base / "cases.csv" if group == "fresh" else DEEP.parent / "apache" / "cases.csv"
    )
    gold = {r["issue"]: r for r in read(cases)}
    prefix = group + "_"
    ranks = read(HERE / (prefix + "ranks.csv"))
    expected = {
        ("parent", r["issue"]): r for r in read(base / ("files_" + group + ".csv"))
    }
    expected.update(
        {
            ("asof", r["issue"]): r
            for r in read(base / "asof.csv")
            if r["split"] == group
        }
    )
    assert len(ranks) == len(expected) and set(map(key, ranks)) == expected.keys()
    for r in ranks:
        assert all(
            r[t] == expected[key(r)][t] for t in ("repo", "bm25", "anchor", "caller")
        )
    for entry in read(HERE / (prefix + "totals.csv")):
        rows = [
            r
            for r in ranks
            if r["mode"] == entry["mode"] and entry["cohort"] in (group, r["repo"])
        ]
        bm, caller, method = [
            hits(rows, t) for t in ("bm25", "caller", entry["method"])
        ]
        counts = [
            len(rows),
            len(method),
            len(method - bm),
            len(bm - method),
            len(caller - method),
            len(method - caller),
            len((caller - bm) & method),
        ]
        assert counts == [
            int(entry[k])
            for k in (
                "n",
                "top10",
                "vs_bm25_win",
                "vs_bm25_loss",
                "caller_wins",
                "caller_losses",
                "shared_gains",
            )
        ]
    bm, caller, anchor = [hits(ranks, t) for t in ("bm25", "caller", "anchor")]
    differences = (bm ^ caller) | (anchor ^ caller)
    targets = read(HERE / (prefix + "targets.csv"))
    edges = read(HERE / (prefix + "edges.csv"))
    sites = read(HERE / (prefix + "sites.csv"))
    actual = {(key(r), r["target_file"]) for r in targets}
    assert len(actual) == len(targets)
    assert actual == {
        (k, p) for k in differences for p in json.loads(gold[k[1]]["paths"])
    }
    for r in targets:
        assert all(r[t] == gold[r["issue"]][t] for t in ("parent", "fix"))
        assert all(r[t] == expected[key(r)][t] for t in ("bm25", "anchor", "caller"))
    joined = {(key(r), r["file"], r["log_line"], r["caller_calls"]) for r in sites}
    for r in edges:
        assert (key(r), r["to_file"], r["log_line"], r["incoming"]) in joined
        assert int(r["same_file"]) == (r["from_file"] == r["to_file"])
        assert int(r["target"]) == ((key(r), r["from_file"]) in actual)
    selected = {(key(r), r["from_file"]) for r in edges if r["target"] == "1"}
    assert selected == {
        (key(r), r["target_file"]) for r in targets if r["promoted"] == "1"
    }
    assert (caller - bm) <= {k for k, _ in selected}
    print(
        group,
        len(ranks),
        "ranks,",
        len(differences),
        "disagreements,",
        len(edges),
        "witnesses",
    )


if __name__ == "__main__":
    check("fresh")
    check("test")
