"""Reproduce the two existing baselines and apply the fixed compiler marks."""

import csv
import hashlib
import json
import lzma
import sys
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from whole import choice, transfer
from whole.body_signal import row_hash
from . import failure_signals as old
from .diagnostic_collect import OUTPUT, fingerprint, inputs
from .diagnostic_rules import DETAIL, RULES, STATS, flag, screen, tiers, variants
from .ninth import wave
from .ninth_graph import by_key, sources
from .sixteenth_predict import expanded, predictions

ROOT = choice.ROOT / wave
DEV = wave == "sixteenth"
COUNTERS = (
    "dereferences fieldReads initialized delegated wrongType prefixes throwSites interfaces "
    "implementations sameNameArity incompatibleCall incompatibleReceiver chains ambiguousLocal "
    "unresolvedValue unresolvedProducer"
).split()


def digest(values):
    return hashlib.sha256(values.astype("<f8").tobytes()).hexdigest()


def inventory(rows):
    h = hashlib.sha256()
    n = 0
    for row in rows:
        if not row[1].startswith("u"):
            n += 1
            assert int(row[1]) == n
            h.update((row[1] + "\t" + row[2] + "\n").encode())
    return n, h.hexdigest()


def baselines(records, pins):
    if DEV:
        expected = choice.read(ROOT / "predictions.csv")
        receipts = []
        for key, rows, scores, _ in predictions():
            receipts.extend(transfer.receipt(key, rows, scores))
            yield key, rows, scores["initialized"], scores["registered"], "sealed"
        assert expected == [{c: str(v) for c, v in r.items()} for r in receipts]
        return

    receipts = {}
    if wave in ("fourteenth", "fifteenth"):
        folder = choice.ROOT / "transfer"
        table = folder / ("cutoffs.csv" if wave == "fourteenth" else "predictions.csv")
        receipts = {r["issue"]: r for r in choice.read(table) if r["model"] == "initialized"}
        assert receipts.keys() == records.keys()
    with lzma.open(ROOT / "methods.tsv.xz", "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        assert next(reader) == choice.HEADER
        for key, series in groupby(reader, lambda r: r[0]):
            if key not in records:
                continue
            rows = list(series)
            assert all(len(r) == len(choice.HEADER) for r in rows)
            initial = np.array([float(r[4] or 0) for r in rows])
            check = "archive"
            if key in receipts:
                r = receipts.pop(key)
                assert r.get("order", r.get("candidate_order")) == row_hash(rows)
                assert r["scores"] == digest(initial)
                check = "initialized_hash"
            views = expanded(records[key])
            files = sources(pins[key]) if any(views) else {}
            evidence, _ = old.matrices(rows, files, views)
            del files
            yield key, rows, initial, old.order(initial, evidence[1], rows, False), check
    assert not receipts


def apply(key, rows, base, check, obs, pin, graphs):
    data = json.loads((OUTPUT / wave / (key + ".json")).read_bytes())
    meta, marks, stats = data["meta"], data["marks"], data["inventory"]
    assert meta["observed"] == fingerprint(obs)
    assert meta["manifest"] == pin["java_manifest_sha256"] == graphs["manifest"]
    assert meta["expected"] == int(pin["regular_java"]) == int(graphs["parsed"])
    assert data["status"] in ("failed", "complete", "no_trigger")
    assert any(screen(obs)) == (data["status"] != "no_trigger")
    n, order = inventory(rows)
    assert n == int(graphs["methods"]) and len(rows) == len({r[1] for r in rows})
    if data["status"] == "complete":
        assert stats["paths"] == meta["expected"] and stats["methods"] == n
        assert stats["order"] == order, (key, order, stats["order"])
    else:
        assert not marks and not stats
    assert set(data["counts"]) <= set(COUNTERS)
    levels = tiers(rows, marks)
    summary = dict(
        wave=wave, issue=key, repo=pin["repo"], status=data["status"], error=data.get("error", ""),
        baseline="registered" if DEV else "recovered", verification=check, pool=len(rows),
        declarations=n, order=row_hash(rows), base_sha256=digest(base), **meta,
        **{"compiler_" + c: stats.get(c, "") for c in STATS},
        **{c: data["counts"].get(c, 0) for c in COUNTERS},
    )
    for k in RULES:
        m = [r for r in marks if flag(r) == k]
        summary[k + "_sites"] = len(m)
        summary[k + "_production"] = sum(r["production"] for r in m)
        summary[k + "_methods"] = int(np.count_nonzero(levels[k]))
        summary[k + "_preferred"] = int(np.count_nonzero(levels[k] == 2))
    return summary, levels, marks


def assess(rows, base, levels, labels):
    names = [r[2] for r in rows]
    y = choice.labels_for(names, labels)
    ranks = []
    for arm, level, vec in variants(base, levels):
        assert len(vec) == len(rows) and np.isfinite(vec).all()
        rank = choice.place(vec, y)
        if rank:
            best = vec[y].max()
            ahead, tied = int((vec > best).sum()), int((vec == best).sum())
            assert ahead + tied == rank
        else:
            ahead = tied = 0
        if not level.any():
            assert np.array_equal(base, vec)
        ranks.append(dict(arm=arm, pool=len(rows), tier1=int((level == 1).sum()),
                          tier2=int((level == 2).sum()), promoted_gold=int((level[y] > 0).sum()),
                          ahead=ahead, tied=tied, rank=rank, hit=int(0 < rank <= 10),
                          score_sha256=digest(vec)))
    return y, ranks


def run(folder):
    pins = by_key(wave + "-census")
    records = inputs()
    graphs = {r["issue"]: r for r in choice.read(ROOT / "graphs.csv") if r["view"] == "all"}
    audit = transfer.indexed(ROOT / "all-audit.csv")
    assert {k for k, r in audit.items() if r["primary"] == "1"} == records.keys()
    if DEV:
        previous = transfer.indexed(ROOT / "evaluation/cases.csv")
    else:
        previous = {r["issue"]: r for r in choice.read(Path("results/failed-cases.csv")) if r["wave"] == wave}
    assert previous.keys() == records.keys()
    targets = defaultdict(set)
    for r in choice.tsv(ROOT / "targets.tsv.gz"):
        if r["issue"] in records:
            targets[r["issue"]].add(r["method"])
    cases, rank_rows, links = [], [], []
    seen = set()
    for key, rows, initial, base, check in baselines(records, pins):
        assert key not in seen
        seen.add(key)
        info, levels, marks = apply(key, rows, base, check, records[key], pins[key], graphs[key])
        # Only the assessment consumes edits and the already published target ranks.
        y, ranks = assess(rows, base, levels, targets[key])
        ref = previous[key]
        first = choice.place(initial, y)
        assert len(rows) == int(ref["pool"]) == int(audit[key]["pool"])
        assert len(targets[key]) == int(audit[key]["gold"]) and y.sum() == int(audit[key]["mapped"])
        assert first == int(audit[key]["initialized"]) == int(ref["initialized" if DEV else "initial"])
        assert ranks[0]["rank"] == int(ref["registered" if DEV else "recovered_rank"])
        cases.append(info | dict(initial_rank=first, base_rank=ranks[0]["rank"], edits=len(targets[key])))
        rank_rows.extend(dict(wave=wave, issue=key, **r) for r in ranks)
        links.extend(dict(wave=wave, issue=key, **{c: m[c] for c in DETAIL}) for m in marks)
    assert seen == records.keys()
    folder.mkdir(exist_ok=True, parents=True)
    choice.save(folder / (wave + "-cases.csv"), cases)
    choice.save(folder / (wave + "-ranks.csv"), rank_rows)
    with (folder / (wave + "-marks.csv")).open("w") as out:
        writer = csv.DictWriter(out, ["wave", "issue", *DETAIL], lineterminator="\n")
        writer.writeheader()
        writer.writerows(links)
    print(wave, len(cases), sum(c["pool"] for c in cases), len(rank_rows), len(links), "verified")


if __name__ == "__main__":
    assert __debug__
    with threadpool_limits(limits=1):
        run(Path(sys.argv[2]))
