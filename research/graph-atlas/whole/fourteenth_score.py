"""Frozen ranking on all candidates. Read gold only in the evaluation stage."""

import csv
import gzip
import lzma
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
from fourteenth_paths import Check

BASE = Path(__file__).parent / "results" / "fourteenth"
VIEWS = ("prior", "all")
REFERENCES = ("initialized", "distance", "stored", "supplied", "hard")
KINDS = ("none", "supplied", "stored", "receiver")
NONE = Check(0, 0, 0, 0, 0)


def bonus(eligible, value, receiver, d, gated):
    if eligible:
        if not gated or value.accepted:
            if value.supplied:
                return 1, 0.25
            if value.stored:
                return 2, 0.10
        if d > 0 and (not gated or receiver.accepted):
            return 3, 0.32 / (3 + d)
    return 0, 0.0


def arrays(rows, view, paths):
    """No label arguments. Return all scores before consulting the audit."""
    offset = 5 if view == "prior" else 15
    values = np.zeros((len(rows), 2))
    why = np.zeros((len(rows), 2), dtype=np.int8)
    counts = Counter()
    for i, r in enumerate(rows):
        base = float(r[4] or 0)
        role, d, e = map(int, r[offset : offset + 3])
        origin = r[3] == "1" and not role
        checks = []
        for m, length in enumerate((d, e)):
            if length < 0:
                checks.append(NONE)
                continue
            distance, check = paths.pop((view, r[1], m))
            assert distance == length
            checks.append(check)
            channel = ("value", "receiver")[m]
            counts[channel + "_paths"] += 1
            counts[channel + "_conflict_paths"] += bool(check.conflicts)
            counts[channel + "_no_site_paths"] += bool(check.missing)
            counts[channel + "_conflicts"] += check.conflicts
            counts[channel + "_missing"] += check.missing
            counts[channel + "_matched"] += check.matched
            if origin and length > 0:
                counts[channel + "_eligible"] += 1
                counts[channel + "_rejected"] += not check.accepted
        v, x = checks
        assert (v.stored, v.supplied) == (int(r[offset + 7]), int(r[offset + 8]))
        for j in (0, 1):
            code, b = bonus(origin, v, x, e, j)
            values[i, j] = base + b
            why[i, j] = code
    assert np.isfinite(values).all() and (values[:, 0] >= values[:, 1]).all()
    return values, why, counts


def ranks(scores):
    """Rank one is best. A tie occupies its entire block."""
    return len(scores) - np.searchsorted(np.sort(scores), scores)


def evaluate(key, view, rows, output, targets, ref, writer):
    scores, why, counts = output
    freq = Counter(r[2] for r in rows)
    hit = np.array([r[2] in targets and freq[r[2]] == 1 for r in rows])
    assert len(rows) == int(ref["pool"]) and hit.sum() == int(ref["mapped"])
    assert len(targets) == int(ref["gold"])
    rec = {"issue": key, "view": view}
    for k in (
        "repo",
        "clean",
        "primary",
        "unique",
        "outside",
        "gold",
        "pool",
        "mapped",
        *REFERENCES,
    ):
        rec[k] = ref[k]
    for k in (
        "values",
        "receiver",
        "deep_values",
        "deep_receiver",
        "raw_exact",
        "raw_methods",
    ):
        rec[k + "_targets"] = ref[k + "_targets"]
    for k in ("value", "receiver"):
        for n in (
            "paths",
            "conflict_paths",
            "no_site_paths",
            "conflicts",
            "missing",
            "matched",
            "eligible",
            "rejected",
        ):
            rec[k + "_" + n] = counts[k + "_" + n]
    changed = scores[:, 0] != scores[:, 1]
    rec["discounted"] = int(changed.sum())
    rec["discounted_edits"] = int(changed[hit].sum())
    rec["fallback"] = int(((why[:, 0] != 3) & (why[:, 1] == 3)).sum())
    rr = []
    for j, name in enumerate(("unchecked", "checked")):
        rank = ranks(scores[:, j])
        rr.append(rank)
        rec[name] = int(rank[hit].min()) if hit.any() else 0
        for code, kind in enumerate(KINDS):
            mask = why[:, j] == code
            rec[name + "_" + kind] = int(mask.sum())
            rec[name + "_" + kind + "_edits"] = int(mask[hit].sum())
    # All labels, top tens including changed decisions, and all positive bonuses.
    for i in np.flatnonzero(hit | (rr[0] <= 10) | (rr[1] <= 10) | (why[:, 0] > 0)):
        writer.writerow(
            (
                key,
                view,
                rows[i][1],
                int(hit[i]),
                rows[i][4] or "0",
                KINDS[why[i, 0]],
                scores[i, 0],
                rr[0][i],
                KINDS[why[i, 1]],
                scores[i, 1],
                rr[1][i],
            )
        )
    return rec


def main():
    assert __debug__
    ref = {}
    for v in VIEWS:
        with (BASE / (v + "-audit.csv")).open() as f:
            for r in csv.DictReader(f):
                ref[r["issue"], v] = r
    targets = defaultdict(set)
    with gzip.open(BASE / "targets.tsv.gz", "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            targets[r["issue"]].add(r["method"])
    evidence = defaultdict(dict)
    with lzma.open(BASE / "starts.tsv.xz", "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        next(reader)
        for k, view, i, m, _, d, *bits in reader:
            name = (view, i, int(m))
            assert name not in evidence[k]
            evidence[k][name] = (int(d), Check(*map(int, bits)))
    results = []
    with (
        lzma.open(BASE / "methods.tsv.xz", "rt") as f,
        lzma.open(BASE / "decisions.tsv.xz", "wt", preset=3) as out,
    ):
        writer = csv.writer(out, delimiter="\t", lineterminator="\n")
        writer.writerow(
            [
                "issue",
                "view",
                "id",
                "edit",
                "initialized",
                "unchecked_kind",
                "unchecked_score",
                "unchecked_rank",
                "checked_kind",
                "checked_score",
                "checked_rank",
            ]
        )
        reader = csv.reader(f, delimiter="\t")
        header = next(reader)
        assert header[5] == "prior_role" and header[15] == "all_role"
        for key, group in groupby(reader, lambda r: r[0]):
            rows = list(group)
            paths = evidence.pop(key, {})
            outputs = [arrays(rows, v, paths) for v in VIEWS]
            assert not paths
            for v, outcome in zip(VIEWS, outputs, strict=True):
                results.append(
                    evaluate(
                        key, v, rows, outcome, targets[key], ref.pop((key, v)), writer
                    )
                )
    assert not evidence and not ref and len(results) == 932
    with (BASE / "site-cases.csv").open("w") as f:
        w = csv.DictWriter(f, results[0], lineterminator="\n")
        w.writeheader()
        w.writerows(results)
    print("verified score inventory", len(results))


if __name__ == "__main__":
    main()
