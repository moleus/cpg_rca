"""Reconcile unchanged roles and transfer paths across four capped root policies."""

import argparse
import csv
import gzip
import hashlib
import json
import lzma
import re
from collections import Counter, defaultdict
from itertools import groupby, pairwise
from pathlib import Path

from inference import save
from verify import read, tsv

views = ("prior", "logs", "stack", "exact")


def extract(work, folder):
    base = work / "prospective/graphs-budget"
    builds = []
    with gzip.open(folder / "budget-paths.tsv.gz", "wb", compresslevel=5) as f:
        for report in read(folder / "eligibility.csv"):
            k = report["issue"]
            info = json.loads((base / (k + ".json")).read_bytes())
            assert info["issue"] == k and info["repo"] == report["repo"]
            path = base / (k + ".tsv.gz")
            raw = path.read_bytes()
            assert info["sha256"] == hashlib.sha256(raw).hexdigest()
            content = gzip.decompress(raw)
            f.write(b"K\t" + k.encode() + b"\n" + content)
            builds.append({**info, "raw_sha256": hashlib.sha256(content).hexdigest()})
    save(folder / "budget-build.csv", builds)


def decode(f, info):
    checksum = hashlib.sha256()
    roots = []
    batch = []
    for line in f:
        checksum.update(line)
        row = line.decode().rstrip("\n").split("\t")
        if row[0] == "B":
            assert int(row[1]) == len(batch)
            roots.append(int(row[2]))
            batch.append({})
        elif row[0] == "H":
            i, d, e = map(int, row[1:4])
            assert i not in batch[-1] and 0 < i <= int(info["methods"]) and 0 < e <= 24
            if d < 0:
                assert len(row) == 4 and d == -1
                batch[-1][i] = (d, e, 0, 0, 0, 0, 0, 0, "")
                continue
            assert len(row) == 10 and 0 < e <= d <= 24
            flags, owner, ln = map(int, row[4:7])
            assert flags & (3, 1, 2, 5)[len(batch) - 1]
            assert 0 < owner <= int(info["methods"])
            kind, name, ops = row[7:]
            labels = ops.split(",")
            assert len(labels) == d
            store = int(("store", "load") in pairwise(labels))
            supply = int(store and labels[0] == "argument")
            constant = int(
                supply
                and bool(
                    kind == "literal"
                    or (kind == "read" and re.fullmatch("[A-Z][A-Z_0-9]*", name))
                )
            )
            batch[-1][i] = (d, e, store, supply, constant, flags, owner, ln, ops)
        elif row[0] == "D":
            assert row[1] == info["digest"]
            break
        else:
            raise ValueError(row[0])
    else:
        raise ValueError("truncation")
    assert len(batch) == 4 and checksum.hexdigest() == info["raw_sha256"]
    return list(zip(views, roots, batch, strict=True))


def run_case(rows, headers, gold, ref, blocks):
    names = Counter(r[2] for r in rows)
    hit = {i for i, r in enumerate(rows, 1) if r[2] in gold and names[r[2]] == 1}
    assert len(hit) == int(ref["mapped"]) and len(rows) == int(ref["pool"])
    out = []
    witnesses = []
    ix = [
        headers["prior_" + k]
        for k in ("values", "receiver", "store", "supply", "literal")
    ]
    for view, roots, data in blocks:
        scores = []
        canonical = []
        mislabeled = false_bonus = 0
        distances = []
        n = nr = nv = ns = 0
        for i, r in enumerate(rows, 1):
            d, e, s, a, c, flags, owner, ln, ops = data.get(
                i, (-1, -1, 0, 0, 0, 0, 0, 0, "")
            )
            # Reproduce the frozen regexp over the whole point string separately.
            legacy = int(c or (a and "/literal/" in r[2].rsplit(":", 1)[0]))
            mislabeled += legacy - c
            if view == "prior":
                assert [int(r[j]) for j in ix] == [d, e, s, a, legacy], (
                    ref["issue"],
                    i,
                )
            if int(r[headers["prior_role"]]) or not int(r[3]):
                s = a = c = legacy = 0
            false_bonus += legacy - c
            ns += s
            base = float(r[4] or 0)
            scores.append(base + 0.04 * s + 0.08 * a + 0.18 * legacy)
            canonical.append(base + 0.04 * s + 0.08 * a + 0.18 * c)
            distances.append(base + (0.32 / (3 + e) if e > 0 else 0))
            if i in hit:
                n += s
                nr += int(e > 0)
                nv += int(d > 0)
                if d > 0:
                    witnesses.append(
                        {
                            "issue": ref["issue"],
                            "view": view,
                            "method": r[2],
                            "origin_method": rows[owner - 1][2],
                            "origin_line": ln,
                            "logger": int(bool(flags & 1)),
                            "frame": int(bool(flags & 2)),
                            "exact": int(bool(flags & 4)),
                            "distance": d,
                            "store": s,
                            "supply": a,
                            "constant": c,
                            "operations": ops,
                        }
                    )

        def rank(v):
            if not hit:
                return 0
            cutoff = max(v[i - 1] for i in hit)
            return sum(x >= cutoff for x in v)

        combined = rank(scores)
        dist = rank(distances)
        if view == "prior":
            assert (combined, dist, ns, nr, nv) == tuple(
                int(ref[k])
                for k in (
                    "combined",
                    "distance",
                    "store",
                    "receiver_targets",
                    "values_targets",
                )
            )
        out.append(
            {
                "issue": ref["issue"],
                "repo": ref["repo"],
                "view": view,
                "roots": roots,
                "reached": len(data),
                "boosted": ns,
                "value_targets": nv,
                "receiver_targets": nr,
                "boosted_targets": n,
                "initialized": ref["initialized"],
                "combined": combined,
                "typed_combined": rank(canonical),
                "false_literal": mislabeled,
                "false_bonus": false_bonus,
                "distance": dist,
            }
        )
    return out, witnesses


def verify(folder):
    builds = {r["issue"]: r for r in read(folder / "budget-build.csv")}
    original = {
        r["issue"]: r for r in read(folder / "graphs.csv") if r["view"] == "prior"
    }
    reference = {r["issue"]: r for r in read(folder / "prior-audit.csv")}
    assert len(builds) == len(original) == len(reference) == 215
    assert len({r["classes"] for r in builds.values()}) == 1
    gold = defaultdict(set)
    for r in tsv(folder / "targets.tsv.gz"):
        gold[r["issue"]].add(r["method"])
    out = []
    witnesses = []
    with (
        gzip.open(folder / "budget-paths.tsv.gz", "rb") as vectors,
        lzma.open(folder / "methods.tsv.xz", "rt") as f,
    ):
        reader = csv.reader(f, delimiter="\t")
        idx = {k: i for i, k in enumerate(next(reader))}
        for k, it in groupby(reader, lambda r: r[0]):
            assert vectors.readline() == b"K\t" + k.encode() + b"\n"
            record = builds[k]
            assert all(
                record[a] == original[k][a]
                for a in ("parent", "digest", "methods", "roots_sha256")
            )
            batch, proof = run_case(
                list(it), idx, gold[k], reference[k], decode(vectors, record)
            )
            out.extend(batch)
            witnesses.extend(proof)
        assert not vectors.readline() and len(out) == 860
    save(folder / "budget-ranks.csv", out)
    save(folder / "budget-witnesses.csv", witnesses)
    summary = []
    for group in ("primary", "intake"):
        keys = {
            k for k, q in reference.items() if group == "intake" or int(q["primary"])
        }
        for v in views:
            a = [r for r in out if r["view"] == v and r["issue"] in keys]
            w = [r for r in witnesses if r["view"] == v and r["issue"] in keys]
            row = {"group": group, "n": len(a), "view": v}
            for col in (
                "roots",
                "reached",
                "boosted",
                "value_targets",
                "receiver_targets",
                "boosted_targets",
                "false_literal",
                "false_bonus",
            ):
                row[col] = sum(r[col] for r in a)
                row["cases_" + col] = sum(r[col] > 0 for r in a)
            for col in ("logger", "frame", "exact"):
                row["origins_" + col] = sum(r[col] for r in w)
            row["unmatched_line"] = sum(not r["logger"] and not r["exact"] for r in w)
            for col in ("initialized", "combined", "typed_combined", "distance"):
                row[col] = sum(0 < int(r[col]) <= 10 for r in a)
            summary.append(row)
    save(folder / "budget-summary.csv", summary)
    print(
        "verified", len(out), "search policies and", len(witnesses), "target witnesses"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--folder", type=Path, default=Path("results/ninth"))
    p.add_argument("--work", type=Path)
    opt = p.parse_args()
    if opt.work:
        extract(opt.work, opt.folder)
    verify(opt.folder)
