"""Audit only frozen metadata and ranks. No archive code, report text or source bodies."""
import csv
import gzip
import io
import sys
import zipfile
from collections import Counter
from hashlib import sha256
from pathlib import Path

from fit_audit import sign

ZIP = "d7d94e20ce395055a528d9df5c28c69b02ddda679e448c994466187e82de0e2c"
HARD = "749e5ab829a83235ffde6907c42d5fc268f95754c3d54589e1050220f48241ef"
QUALITY = "e60a9c129ddd7e41da05ffca324a6d9e1af97694658d94c199236cd80b95191a"


def read(raw, n):
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    index = {r["issue"]: r for r in rows}
    assert len(rows) == len(index) == n
    return index


def inputs(archive, peer):
    assert sha256(archive.read_bytes()).hexdigest() == ZIP
    with zipfile.ZipFile(archive) as z:
        checked = set()
        for line in z.read("SHA256SUMS").decode().splitlines():
            h, name = line.split("  ", 1)
            assert name not in checked and sha256(z.read(name)).hexdigest() == h
            checked.add(name)
        assert len(checked) == 696 and checked == set(z.namelist()) - {"SHA256SUMS"}
        cases = read(z.read("cases.csv"), 1482)
        screen = read(z.read("screen.csv"), 1482)
        assert len({r["fix"] for r in cases.values()}) == len(cases)
        assert all(r["n"] == screen[k]["messages"] for k, r in cases.items())
    raw = (peer / "hard/catalogue.csv.gz").read_bytes()
    assert sha256(raw).hexdigest() == HARD
    catalog = read(gzip.decompress(raw), 9066)
    raw = (peer / "quality/catalog.csv").read_bytes()
    assert sha256(raw).hexdigest() == QUALITY
    quality = read(raw, 5165)
    assert quality.keys() <= catalog.keys()
    for k, r in quality.items():
        assert all(r[f] == catalog[k][f] for f in ("repo", "parent", "fix", "fields_sha256"))
    overlap = set(cases) & set(catalog)
    aligned = {k for k in overlap if (cases[k]["p"], cases[k]["base"], cases[k]["fix"]) ==
               tuple(catalog[k][f] for f in ("repo", "parent", "fix"))}
    assert overlap - aligned == {"CASSANDRA-8013"} and len(aligned) == 601
    assert len(aligned & quality.keys()) == 554
    return cases, {k: catalog[k] for k in aligned}


def groups(cases, shared):
    yield "all", list(cases.values())
    for name in ("base", "transfer", "replicate"):
        yield name, [r for r in cases.values() if r["stage"] == name]
    for name, match in (("one", lambda r: r["n"] == "1"),
                        ("two", lambda r: r["n"] == "2"),
                        ("multi", lambda r: int(r["n"]) > 1),
                        ("three_plus", lambda r: int(r["n"]) >= 3),
                        ("stack_flag", lambda r: int(r["stack_report"])),
                        ("no_stack_flag", lambda r: not int(r["stack_report"])),
                        ("adjacent_posthoc", lambda r: r["stage"] != "replicate" and r["d"] == "1")):
        yield name, [r for r in cases.values() if match(r)]
    yield "aligned", [r for k, r in cases.items() if k in shared]
    for name, match in (("events_equal", lambda r, q: r["n"] == q["events"]),
                        ("events_more", lambda r, q: int(r["n"]) < int(q["events"])),
                        ("events_less", lambda r, q: int(r["n"]) > int(q["events"])),
                        ("extra_frames", lambda r, q: not int(r["stack_report"]) and int(q["frames"])),
                        ("timed_three", lambda r, q: int(q["timed"]) >= 3),
                        ("cut_hint", lambda r, q: int(q["cut_hint"]) > 0),
                        ("clipped", lambda r, q: int(q["clipped"]) > 0),
                        ("request_hint", lambda r, q: int(q["request_hint"]) > 0)):
        yield name, [r for k, r in cases.items() if k in shared and match(r, shared[k])]


def metric(name, rows):
    blocks = Counter()
    gains = losses = 0
    out = dict(group=name, n=len(rows), projects=len({r["p"] for r in rows}))
    for r in rows:
        a, b = [0 < int(r[k]) <= 10 for k in ("orig_simple", "orig_full")]
        gains += b and not a
        losses += a and not b
        blocks[r["p"]] += b - a
    for label, key in (("names", "orig_simple"), ("graph", "orig_full")):
        ranks = [int(r[key]) for r in rows]
        assert all(1 <= i <= 30 or i == 999 for i in ranks)
        for k in (1, 3, 10):
            out[label + str(k)] = sum(i <= k for i in ranks)
        out[label + "_mrr30"] = sum(1 / i for i in ranks if i <= 30) / len(rows) if rows else ""
    return dict(**out, gained=gains, lost=losses, p_project=sign(blocks) if rows else "")


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) == 3
    data = [metric(g, rows) for g, rows in groups(*inputs(*map(Path, sys.argv[1:])))]
    writer = csv.DictWriter(sys.stdout, fieldnames=data[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
