"""Lossless file-level dictionary of invocation coordinates in javac syntax order."""

import csv
import json
import lzma
import os
import struct
import sys
from pathlib import Path

from . import alternative_run as ar
from .alternative_sites import RESULT, csvout, layout, read
from .alternative_syntax import decode, manifest, split

word = struct.Struct(">I")


def unzig(n):
    return (n >> 1) ^ -(n & 1)


def positions(raw):
    pos = start = 0
    while True:
        delta, pos = decode(raw, pos)
        if not delta:
            break
        other, pos = decode(raw, pos)
        start += unzig(delta - 1)
        yield start, start + unzig(other >> 1), other & 1
    _n, pos = decode(raw, pos)
    assert pos == len(raw)


def entries(wave, repo, k):
    path = Path(
        "whole/results/original/census.csv"
        if wave == "original"
        else "results/" + wave + "-census.csv"
    )
    if path not in catalogs:
        with path.open() as f:
            catalogs[path] = {r["issue"]: r for r in csv.DictReader(f)}
    row = catalogs[path][k]
    parent = (
        Path(os.environ["O"]) if wave == "original" else Path(os.environ["W"]) / wave
    )
    git = ["git", "-C", parent / (repo + ".git")]

    def digest(paths):
        return ar.sha("".join(f"{h}  {p}\n" for p, h in sorted(paths.items())).encode())

    assert repo == row["repo"]
    return row, manifest(git, row, digest)


catalogs = {}


def encode(which):
    dest = RESULT / ("coordinates-" + which)
    idx = {}
    stats = []
    covered = 0
    with lzma.open(dest.with_suffix(".xz"), "wb", preset=3) as f:
        f.write(b"ALT1")
        for wave, repo, k, _, graph in layout():
            if (wave == "original") != (which == "original"):
                continue
            base = ar.out / wave if wave == "original" else ar.out / "syntax" / wave
            receipt = read(base, k)
            info = receipt["stats"]
            raw = lzma.decompress((base / (k + ".coords.xz")).read_bytes())
            assert ar.sha(raw) == receipt["coord_sha"]
            row, files = entries(wave, repo, k)
            assert (
                receipt["manifest"] == row["java_manifest_sha256"]
                and len(files) == info["parsed"]
            )
            calls = {r[0]: (r[3], r[4]) for r in receipt["calls"]}
            seen = units = 0
            counts = []
            missing_start = missing_selector = constructors = 0
            units_data = iter(split(raw))
            for path, _ in files:
                if path.split("/")[-1] == "module-info.java":
                    counts.append((path, 0))
                    continue
                count, part = next(units_data)
                units += 1
                counts.append((path, count))
                if part not in idx:
                    values = list(positions(part))
                    assert len(values) == count
                    idx[part] = (
                        len(idx) + 1,
                        sum(a <= 0 for a, b, c in values),
                        sum(b <= 0 for a, b, c in values),
                        sum(c for a, b, c in values),
                    )
                    f.write(word.pack(0) + word.pack(len(part)) + part)
                else:
                    f.write(word.pack(idx[part][0]))
                _, ns, ne, nc = idx[part]
                missing_start += ns
                missing_selector += ne
                constructors += nc
                if calls and any(seen < q <= seen + count for q in calls):
                    for q, (a, b, _) in enumerate(positions(part), seen + 1):
                        if q in calls:
                            assert calls.pop(q) == (a, b)
                seen += count
            assert (
                next(units_data, None) is None
                and not calls
                and seen == info["sourceInvocations"]
            )
            countsha = ar.sha(json.dumps(counts).encode())
            if wave == "original":
                assert countsha == receipt["counts_sha"] and units == receipt["units"]
                assert all(
                    n == info.get(field, 0)
                    for n, field in (
                        (missing_selector, "selectorMissing"),
                        (missing_start, "startMissing"),
                        (constructors, "newCalls"),
                    )
                )
            stats.append(
                {
                    "wave": wave,
                    "issue": k,
                    "repo": repo,
                    "parent": row["parent"],
                    "manifest": receipt["manifest"],
                    "files": len(files),
                    "units": units,
                    "invocations": seen,
                    "missing_start": missing_start,
                    "missing_selector": missing_selector,
                    "new": constructors,
                    "counts_sha": countsha,
                    "sha256": receipt["coord_sha"],
                }
            )
            covered += seen
            if len(stats) % 100 == 0:
                print(which, len(stats), covered, len(idx), flush=True)
    csvout(dest.with_suffix(".csv"), stats)
    print("packed", len(stats), covered, len(idx), flush=True)


def verify(which, issue=None):
    dest = RESULT / ("coordinates-" + which)
    dictionary = [None]
    found = reports = 0
    with (
        lzma.open(dest.with_suffix(".xz"), "rb") as f,
        dest.with_suffix(".csv").open() as meta,
    ):
        assert f.read(4) == b"ALT1"
        for row in csv.DictReader(meta):
            reports += 1
            buf = bytearray()
            export = row["issue"] == issue
            if export:
                print("file\tordinal\tstart\tselector\tnew")
                _, files = entries(row["wave"], row["repo"], issue)
                units = iter(
                    p for p, h in files if p.split("/")[-1] != "module-info.java"
                )
                ordinal = 0
            for _ in range(int(row["units"])):
                (number,) = word.unpack(f.read(4))
                if number == 0:
                    (length,) = word.unpack(f.read(4))
                    part = f.read(length)
                    assert len(part) == length
                    dictionary.append(part)
                else:
                    part = dictionary[number]
                buf.extend(part)
                if export:
                    name = next(units)
                    for a, b, c in positions(part):
                        ordinal += 1
                        print(name, ordinal, a, b, c, sep="\t")
            assert ar.sha(buf) == row["sha256"]
            if export:
                assert ordinal == int(row["invocations"]) and next(units, None) is None
                found += 1
        assert not f.read(1)
    assert reports == (271 if which == "original" else 1443)
    if issue:
        assert found == 1
    else:
        print(
            "verified",
            which,
            reports,
            "parent hashes",
            len(dictionary) - 1,
            "distinct file streams",
        )


if __name__ == "__main__":
    action, which = sys.argv[1:3]
    assert which in ("original", "intakes") and action in ("pack", "verify", "extract")
    if action == "pack":
        encode(which)
    verify(which, sys.argv[3] if action == "extract" else None)
