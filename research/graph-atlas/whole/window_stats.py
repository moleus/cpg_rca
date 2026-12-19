"""Recompute rank changes when the observed log window at graph entry changes."""

import argparse
import csv
import gzip
import hashlib
import json
import lzma
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

from inference import paired, save
from verify import read, tsv

modes = ("template", "first", "error", "prefix", "uncut", "empty")
treatments = [
    (mode, flag) for flag in (1, 0) for mode in modes if mode != "empty" or flag
]


def verify_case(rows, headers, targets, ref, batch):
    k = ref["issue"]
    counts = Counter(r[2] for r in rows)
    hit = {i for i, r in enumerate(rows, 1) if r[2] in targets and counts[r[2]] == 1}
    assert len(hit) == int(ref["mapped"]) and len(rows) == int(ref["pool"])
    base = [float(r[4] or 0) for r in rows]

    def rank(s):
        if not hit:
            return 0
        cutoff = max(s[i - 1] for i in hit)
        return sum(v >= cutoff for v in s)

    assert rank(base) == int(ref["initialized"])
    rows_out = []
    for mode, stack in treatments:
        seeds, distances = batch[mode, stack]
        if mode == "template" and stack:
            assert all(
                int(r[headers["prior_receiver"]]) == distances.get(i, -1)
                for i, r in enumerate(rows, 1)
            ), k
        scores = list(base)
        for i, d in distances.items():
            scores[i - 1] += 0.32 / (3 + d)
        rank10 = rank(scores)
        reached = len(hit.intersection(distances))
        if mode == "template" and stack:
            assert rank10 == int(ref["distance"]) and reached == int(
                ref["receiver_targets"]
            )
        if mode == "template" and not stack:
            assert reached == int(ref["log_targets"])
        if not seeds:
            assert not distances
        rows_out.append(
            {
                "issue": k,
                "repo": ref["repo"],
                "mode": mode,
                "stack": stack,
                "roots": seeds,
                "reached": len(distances),
                "targets": reached,
                "initialized": ref["initialized"],
                "distance": rank10,
                "top10": int(0 < rank10 <= 10),
            }
        )
    return rows_out


def decode(f, info):
    checksum = hashlib.sha256()
    batch = {}
    for line in f:
        checksum.update(line)
        r = line.decode().rstrip("\n").split("\t")
        if r[0] == "W":
            key = (r[1], int(r[2]))
            assert key not in batch
            distances = {}
            batch[key] = int(r[3]), distances
        elif r[0] == "V":
            i, d = map(int, r[1:])
            assert i not in distances and 0 < i <= int(info["methods"]) and 0 < d <= 24
            distances[i] = d
        elif r[0] == "D":
            assert r[1] == info["digest"]
            break
        else:
            raise ValueError(r[0])
    else:
        raise ValueError("truncation")
    assert checksum.hexdigest() == info["raw_sha256"] and batch.keys() == set(
        treatments
    )
    return batch


def run(folder, scratch=None):
    ref = {r["issue"]: r for r in read(folder / "prior-audit.csv") if int(r["primary"])}
    assert len(ref) == (41 if folder.name == "tenth" else 32)
    order = [r["issue"] for r in read(folder / "eligibility.csv") if int(r["primary"])]
    assert set(order) == ref.keys()
    if scratch:
        inputs = scratch / folder.name / "runs"
        stats = []
        with gzip.open(folder / "window-distances.tsv.gz", "wb") as stream:
            for k in order:
                row = json.loads((inputs / (k + ".json")).read_bytes())
                raw = gzip.decompress((inputs / (k + ".tsv.gz")).read_bytes())
                assert (
                    row["issue"] == k
                    and hashlib.sha256(raw).hexdigest() == row["raw_sha256"]
                )
                stats.append(row)
                stream.write(b"K\t" + k.encode() + b"\n" + raw)
        save(folder / "window-build.csv", stats)
    graphs = {
        r["issue"]: r for r in read(folder / "graphs.csv") if r["view"] == "prior"
    }
    stats = {r["issue"]: r for r in read(folder / "window-build.csv")}
    assert (
        stats.keys() == ref.keys() and len({r["classes"] for r in stats.values()}) == 1
    )
    gold = defaultdict(set)
    for r in tsv(folder / "targets.tsv.gz"):
        gold[r["issue"]].add(r["method"])
    out = []
    with (
        lzma.open(folder / "methods.tsv.xz", "rt") as f,
        gzip.open(folder / "window-distances.tsv.gz", "rb") as stream,
    ):
        reader = csv.reader(f, delimiter="\t")
        headers = {k: i for i, k in enumerate(next(reader))}
        for k, it in groupby(reader, lambda r: r[0]):
            if k not in ref:
                continue
            assert stream.readline() == b"K\t" + k.encode() + b"\n"
            assert all(
                graphs[k][c] == stats[k][c]
                for c in (
                    "methods",
                    "digest",
                    "nodes",
                    "edges",
                    "parsed",
                    "roots_sha256",
                    "parent",
                    "repo",
                )
            )
            batch = decode(stream, stats[k])
            out.extend(verify_case(list(it), headers, gold[k], ref[k], batch))
        assert not stream.readline() and len(out) == len(ref) * len(treatments)
    summary = []
    changes = []
    for mode, stack in treatments:
        now = {r["issue"]: r for r in out if r["mode"] == mode and r["stack"] == stack}
        assert now.keys() == ref.keys()
        s = {
            "mode": mode,
            "stack": stack,
            "n": len(now),
            "cases_rooted": sum(bool(r["roots"]) for r in now.values()),
            "cases_reached": sum(bool(r["targets"]) for r in now.values()),
            "cases_hit": sum(r["top10"] for r in now.values()),
            "methods": sum(r["reached"] for r in now.values()),
        }
        summary.append(s)
        for comparator in dict.fromkeys([("template", 1), ("template", stack)]):
            if comparator == (mode, stack):
                continue
            before = {
                r["issue"]: r for r in out if (r["mode"], r["stack"]) == comparator
            }
            for col in ("targets", "top10"):
                pairs = [
                    (r["repo"], int(before[k][col] > 0), int(r[col] > 0))
                    for k, r in now.items()
                ]
                changes.append(
                    dict(
                        reference_stack=comparator[1],
                        mode=mode,
                        stack=stack,
                        metric=col,
                        **paired(pairs),
                    )
                )
    save(folder / "window-ranks.csv", out)
    save(folder / "window-summary.csv", summary)
    save(folder / "window-diff.csv", changes)
    print(folder, "verified", len(out), "window ranks")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--scratch", type=Path)
    p.add_argument("--tenth", action="store_true")
    args = p.parse_args()
    run(Path("results") / ("tenth" if args.tenth else "ninth"), args.scratch)
