"""Recompute the reported test-call ranks and controls from their sparse bonuses."""

import argparse
import csv
import lzma
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

from eleventh_check import BROKER, hit, keyed, publish
from inference import paired
from verify import read, tsv

MODES = ("test", "rotated", "lexical")


def rank(values, truth):
    best = max((values[i] for i in truth), default=None)
    return sum(v >= best for v in values) if best is not None else 0


def score(rows, labels, ledger, ref, ix):
    assert len(rows) == int(ref["pool"])
    names = [r[2] for r in rows]
    counts = Counter(names)
    truth = {j for j, k in enumerate(names) if k in labels and counts[k] == 1}
    assert len(truth) == int(ref["mapped"])
    prior = [float(r[4] or 0) for r in rows]
    dist = [int(r[ix]) for r in rows]
    combined = [
        s + (0.32 / (3 + d) if d > 0 else 0) for d, s in zip(dist, prior, strict=True)
    ]
    assert rank(prior, truth) == int(ref["initialized"])
    assert rank(combined, truth) == int(ref["distance"])
    for tag in MODES:
        links = ledger.get(tag, [])
        proposal = {q["method"]: float(q["strength"]) for q in links}
        assert len(proposal) == len(links) == int(ref[tag + "_count"]) <= 3
        assert int(ref[tag + "_reachable"]) >= len(links)
        positive = 0
        for q in links:
            k = q["method"]
            assert counts[k] == 1 and counts[q["source"]] >= 1
            assert 0 < proposal[k] <= 1
            assert int(q["target"]) == int(k in labels)
            if tag == "lexical":
                assert k == q["source"]
            positive += int(q["target"])
        assert positive == int(ref[tag + "_targets"])
        assert int(ref[tag + "_cap"]) == int(hit(ref["initialized"]) or positive > 0)
        if proposal:
            assert min(proposal.values()) > max(proposal.values()) / 2
        boosts = [proposal.get(name, 0) for name in names]
        priority = [
            (score > 0, score, base) for score, base in zip(boosts, prior, strict=True)
        ]
        assert rank(priority, truth) == int(ref[tag + "_first"])
        for suffix, base in (("", prior), ("_distance", combined)):
            v = [s + 0.20 * weight for s, weight in zip(base, boosts, strict=True)]
            assert rank(v, truth) == int(ref[tag + suffix]), (ref["issue"], tag, suffix)


def summarize(wave, rows):
    groups = {
        "primary": rows,
        "unique": [r for r in rows if int(r["unique"])],
        "outside": [r for r in rows if int(r["outside"])],
    }
    if wave == "eleventh":
        groups.update(
            without_qpid=[r for r in rows if r["repo"] != BROKER],
            qpid=[r for r in rows if r["repo"] == BROKER],
        )
    for label, subset in groups.items():
        if not subset:
            continue
        for model in [
            "initialized",
            "distance",
            *(tag + suffix for tag in MODES for suffix in ("", "_distance", "_first")),
        ]:
            tag = model.split("_")[0]
            key = tag if tag in MODES else None
            yield {
                "group": label,
                "model": model,
                "need": (4 * len(subset) + 4) // 5,
                "with_signal": sum(int(r[key + "_reachable"]) > 0 for r in subset)
                if key
                else "",
                "with_selection": sum(int(r[key + "_count"]) > 0 for r in subset)
                if key
                else "",
                "proposals": sum(int(r[key + "_count"]) for r in subset) if key else "",
                "with_target": sum(int(r[key + "_targets"]) > 0 for r in subset)
                if key
                else "",
                "oracle": sum(int(r[key + "_cap"]) for r in subset) if key else "",
                **paired(
                    [(r["repo"], hit(r["initialized"]), hit(r[model])) for r in subset]
                ),
            }


def check(wave, write):
    path = Path("results") / wave
    rows = read(path / "witness.csv")
    cases = keyed(rows)
    refs = keyed([r for r in read(path / "prior-audit.csv") if int(r["primary"])])
    graphs = keyed([r for r in read(path / "graphs.csv") if r["view"] == "prior"])
    assert refs.keys() == cases.keys()
    labels = defaultdict(set)
    for r in tsv(path / "targets.tsv.gz"):
        labels[r["issue"]].add(r["method"])
    ledger = defaultdict(lambda: defaultdict(list))
    for link in read(path / "witness-links.csv"):
        assert link["issue"] in refs and link["mode"] in MODES
        ledger[link["issue"]][link["mode"]].append(link)
    seen = set()
    with lzma.open(path / "methods.tsv.xz", "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        headers = next(reader)
        index = headers.index("prior_receiver")
        for k, it in groupby(reader, lambda row: row[0]):
            if k not in cases:
                continue
            assert k not in seen
            seen.add(k)
            r = cases[k]
            for field in (
                "repo",
                "primary",
                "unique",
                "outside",
                "digest",
                "parsed",
                "pool",
                "mapped",
                "initialized",
                "distance",
            ):
                assert r[field] == refs[k][field]
            assert r["digest"] == graphs[k]["digest"]
            assert r["source_calls"] == graphs[k]["methodEdges"]
            assert int(r["test_calls"]) <= int(r["source_calls"])
            assert int(r["test_files"]) <= int(r["test_methods"])
            score(list(it), labels[k], ledger[k], r, index)
    assert seen == cases.keys()
    publish(path / "witness-summary.csv", list(summarize(wave, rows)), write)
    print(
        wave,
        len(cases),
        "primary reports and",
        len(cases) * 11,
        "ranks checked",
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--wave", choices=("ninth", "tenth", "eleventh"))
    args = parser.parse_args()
    for name in [args.wave] if args.wave else ["ninth", "tenth", "eleventh"]:
        check(name, args.write)
