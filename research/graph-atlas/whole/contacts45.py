"""Replay file, method and line agreement after unblinding, preserving every prior key."""

import csv
import lzma
import sys
from collections import defaultdict
from hashlib import sha256
from itertools import groupby
from pathlib import Path

from end_aliases import KEY, reconcile
from fit_audit import ROOT, indexed, save, table


def digest(s):
    return sha256(s.encode()).hexdigest()


def match(paths, rows):
    index = defaultdict(list)
    for r in rows:
        path, lo, hi, name = KEY.fullmatch(r[2]).groups()
        index[path].append((r[1], int(lo), int(hi), name))
    lookup = {digest(path): entries for path, entries in index.items()}
    for h in paths:
        line = int(h["line"])
        method = h["method_sha256"]
        files, prior, names, spans, exact = (set() for _ in range(5))
        for i, lo, hi, name in lookup.get(h["path_sha256"], []):
            if i.startswith("u"):
                prior.add(i)
                continue
            files.add(i)
            if method and digest(name) == method:
                names.add(i)
            if line and lo <= line <= hi:
                spans.add(i)
            if i in names and i in spans:
                exact.add(i)
        assert exact == spans & names
        yield h, files, prior, names, spans, exact


def replay(wave, methods):
    src = ROOT / wave
    out = ROOT / "contacts45" / wave
    out.mkdir(parents=True, exist_ok=True)
    (checksum,) = (
        r.split()[0]
        for r in (src / "export.sha256").read_text().splitlines()
        if r.endswith("/methods.tsv.xz")
    )
    with methods.open("rb") as f:
        h = sha256()
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    assert h.hexdigest() == checksum
    root = Path("results")
    contacts = indexed(table(root / f"{wave}-contacts.csv"))
    cases = indexed(table(src / "evaluation/cases.csv"))
    body = indexed(table(src / "body.csv"))
    assert cases.keys() == contacts.keys() == body.keys()
    paths = defaultdict(list)
    for p in table(root / f"{wave}-contact-paths.csv"):
        paths[p["issue"]].append(p)
    targets = defaultdict(set)
    for edit in table(src / "evaluation/edits.csv"):
        targets[edit["issue"]].add(edit["id"])
    assert paths.keys() <= cases.keys() and targets.keys() <= cases.keys()
    reports, witnesses, missing = [], [], []
    with lzma.open(methods, "rt") as f:
        data = csv.reader(f, delimiter="\t")
        assert next(data)[:5] == ["issue", "id", "method", "production", "prior_score"]
        for k, part in groupby(data, lambda r: r[0]):
            rows = list(part)
            b = body.pop(k)
            c, a = cases[k], contacts[k]
            assert digest("".join("\t".join(r[:3]) + "\n" for r in rows)) == b["order"]
            assert len(rows) == int(b["rows"]) == int(c["pool"])
            ids = {r[1] for r in rows}
            gold = targets[k]
            assert (
                len(ids) == len(rows) and gold <= ids and len(gold) == int(c["mapped"])
            )
            aliases = list(reconcile(rows)) if int(b["without_declaration"]) else []
            assert (
                len(aliases)
                == int(b["without_declaration"])
                == sum(i.startswith("u") for i in ids)
            )
            for r, old, found, occupied, why in aliases:
                path, lo, hi, name = KEY.fullmatch(r[2]).groups()
                peers = [
                    KEY.fullmatch(p[2]).groups()
                    for p in rows
                    if p[1].isdigit() and p[2].rsplit(":", 1)[0] == path
                ]
                same = [(int(x), int(y)) for _, x, y, n in peers if n == name]
                missing.append(
                    {
                        "issue": k,
                        "id": r[1],
                        "path_sha256": digest(path),
                        "method_sha256": digest(name),
                        "start": lo,
                        "end": hi,
                        "declarations": len(peers),
                        "same_name": len(same),
                        "overlap": sum(x <= int(hi) and y >= int(lo) for x, y in same),
                        "same_span": sum(x == lo and y == hi for _, x, y, _ in peers),
                        "prior": len(old),
                        "numeric": len(found),
                        "occupied": occupied,
                        "reason": why,
                        "direct": int(r[1] in gold),
                    }
                )
            pools = {
                p: set()
                for p in (
                    "named",
                    "qualified",
                    "frame",
                    "method",
                    "line",
                    "exact",
                    "unique",
                )
            }
            for h, files, prior, names, spans, exact in match(paths.pop(k, []), rows):
                frame = h["source"].startswith("frame_")
                eligible = h["multiplicity"] == h["production"] == "1"
                if eligible:
                    pools["named"].update(files)
                    if frame or h["source"].endswith("_path"):
                        pools["qualified"].update(files)
                    if frame:
                        pools["frame"].update(files)
                        pools["method"].update(names)
                        pools["line"].update(spans)
                        pools["exact"].update(exact)
                        if len(exact) == 1:
                            pools["unique"].update(exact)
                witnesses.append(
                    dict(
                        **h,
                        declarations=len(files),
                        prior=len(prior),
                        names=len(names),
                        spans=len(spans),
                        exact=len(exact),
                        direct=len(files & gold),
                        direct_name=len(names & gold),
                        direct_span=len(spans & gold),
                        direct_exact=len(exact & gold),
                    )
                )
            report = {
                "issue": k,
                "repo": c["repo"],
                "audited": c["audited"],
                "panel": c["panel"],
                "no_root": int(a["logger"] == a["stack"] == "0"),
                "mapped": len(gold),
                "registered": c["registered_hit"],
            }
            for p, members in pools.items():
                report[p] = len(members)
                report[p + "_direct"] = len(members & gold)
            reports.append(report)
    assert not paths and not body
    assert len(missing) == {"twentieth": 0, "twentyfirst": 203}[wave]
    save(out / "paths.csv", witnesses)
    save(out / "reports.csv", reports)
    if missing:
        save(out / "unmatched.csv", missing)
    print(wave, len(reports), len(witnesses), len(missing))


if __name__ == "__main__":
    assert (
        __debug__ and len(sys.argv) == 3 and sys.argv[1] in ("twentieth", "twentyfirst")
    )
    replay(sys.argv[1], Path(sys.argv[2]))
