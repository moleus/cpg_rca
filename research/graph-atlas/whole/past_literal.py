"""Audit the archived point regex against operation and name fields, preserving legacy ranks."""

import argparse
import gzip
import hashlib
import re
from collections import Counter, defaultdict
from itertools import pairwise
from pathlib import Path

from inference import paired, save
from verify import read, tsv

root = Path("results")
legacy_re = re.compile(r"/(?:literal/|read/[A-Z][A-Z_0-9]*$)")
operation = re.compile(r"^\d+@.+\.java:-?\d+/([^/]+)/(.*)$")
constant_name = re.compile(r"[A-Z][A-Z_0-9]*")


def literal(point):
    m = operation.fullmatch(point)
    assert m, point
    kind, name = m.groups()
    old = bool(legacy_re.search(point))
    new = kind == "literal" or (kind == "read" and bool(constant_name.fullmatch(name)))
    if old != new:
        assert old and "/literal/" in point.split(".java:")[0], point
    return old, new


def parse(path, identity):
    trace = {}
    declarations = []
    checksum = hashlib.sha256()
    digest = None
    with gzip.open(path, "rb") as f:
        for line in f:
            checksum.update(line)
            if line.startswith(b"P\t0\t"):
                _, _, i, p, e, pt = line.decode().rstrip("\n").split("\t")
                trace[int(i)] = (int(p), e, pt)
            elif line.startswith(b"R\t"):
                x = line.split(b"\t", 13)
                assert int(x[1]) == len(declarations) + 1
                declarations.append(
                    (x[2].decode(), int(x[9]), int(x[10]), int(x[11]), int(x[12]))
                )
            elif line.startswith(b"D\t"):
                digest = line.decode().strip().split("\t")[1]
    assert checksum.hexdigest() == identity["sha256"]
    assert len(trace) == int(identity["values"]) and len(declarations) == int(
        identity["methods"]
    )
    assert digest == identity["graph"]
    return trace, declarations


def compute(folder, entry, prior, labels, disagreements):
    from source import prod

    key = entry["issue"]
    trace, decl = parse(folder / (key + ".all.tsv.gz"), entry)
    counts = Counter(r[0] for r in decl)
    added = sum(r[0] not in prior for r in decl)
    missing = prior.keys() - counts.keys()
    decl.extend((k, 0, -1, 0, -1) for k in sorted(missing))
    scores = []
    truth = []
    nstore = nsupply = nold = nnew = 0
    mismatches = 0
    for i, (name, role, d, w, rd) in enumerate(decl):
        if name in labels and counts[name] <= 1:
            truth.append(i)
        score = prior.get(name, 0.0)
        s = a = old = new = 0
        if d > 0:
            ops = []
            v = w
            while v:
                v, op, _ = trace[v]
                if v:
                    ops.append(op)
                assert len(ops) <= 24
            assert len(ops) == d
            s = int(("store", "load") in pairwise(ops))
            a = int(s and ops[0] == "argument")
            if a:
                old, new = map(int, literal(trace[w][2]))
            if s:
                eligible = int(not role and prod(name.rsplit(":", 1)[0]))
                if old != new:
                    mismatches += 1
                    disagreements.append(
                        {
                            "issue": key,
                            "id": i + 1,
                            "method": name,
                            "node": w,
                            "operation": operation.fullmatch(trace[w][2])[1],
                            "eligible": eligible,
                            "old": old,
                            "typed": new,
                        }
                    )
                if not eligible:
                    s = a = old = new = 0
        nstore += s
        nsupply += a
        nold += old
        nnew += new
        common = score + 0.04 * s + 0.08 * a
        scores.append(
            (
                score,
                score + (0.32 / (3 + rd) if rd > 0 else 0),
                score + 0.2 * s,
                score + 0.25 * a,
                score + 0.30 * old,
                common + 0.18 * old,
                score + 0.30 * new,
                common + 0.18 * new,
            )
        )
    result = {
        "issue": key,
        "repo": entry["repo"],
        "digest": entry["graph"],
        "methods": int(entry["methods"]),
        "prior": len(prior),
        "added": added,
        "unmatched": len(missing),
        "ambiguous": sum(n for n in counts.values() if n > 1),
        "pool": len(decl),
        "gold": len(labels),
        "mapped": len(truth),
        "store": nstore,
        "argument": nsupply,
        "literal": nold,
        "typed_literal": nnew,
        "false_literal": mismatches,
    }
    for j, key in enumerate(
        (
            "initialized",
            "distance",
            "stored",
            "supplied",
            "constant",
            "combined",
            "typed_constant",
            "typed_combined",
        )
    ):
        best = max((scores[i][j] for i in truth), default=None)
        result[key] = sum(x[j] >= best for x in scores) if best is not None else 0
    return result


def extract(folder, out):
    base = defaultdict(dict)
    targets = defaultdict(set)
    for r in tsv(root / "past-features.tsv.gz"):
        if r["scope"] == "all":
            base[r["issue"]][r["method"]] = float(r["initialized"])
    for r in tsv(root / "past-targets.tsv.gz"):
        targets[r["issue"]].add(r["method"])
    rows = []
    anomalies = []
    for r in read(root / "past-methods/inventory.csv"):
        k = r["issue"]
        rows.append(compute(folder, r, base[k], targets[k], anomalies))
        if len(rows) % 20 == 0:
            print("audited", len(rows), k, flush=True)
    save(out / "past-typed.csv", rows)
    if anomalies:
        save(out / "past-literal-disagreements.csv", anomalies)
    print("checked", len(rows), "mismatches", len(anomalies))


def check(out):
    base = read(out / "past-ranking.csv")
    typed = {r["issue"]: r for r in read(out / "past-typed.csv")}
    assert len(base) == len(typed) == len({r["issue"] for r in base}) == 313
    for r in base:
        other = typed[r["issue"]]
        for col in r:
            assert r[col] == other[col], (r["issue"], col, r[col], other[col])
    stats = []
    for model in (
        "distance",
        "stored",
        "supplied",
        "constant",
        "combined",
        "typed_constant",
        "typed_combined",
    ):
        for initial in (
            ["initialized", model[6:]]
            if model.startswith("typed_")
            else ["initialized"]
        ):
            points = [
                (
                    r["repo"],
                    int(0 < int(r[initial]) <= 10),
                    int(0 < int(r[model]) <= 10),
                )
                for r in typed.values()
            ]
            stats.append(dict(reference=initial, mode=model, **paired(points)))
    save(out / "past-ranking-summary.csv", stats)
    print("all historical fields match", len(base))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--methods", type=Path)
    p.add_argument("--out", type=Path, default=root)
    args = p.parse_args()
    if args.methods:
        extract(args.methods, args.out)
    else:
        check(args.out)
