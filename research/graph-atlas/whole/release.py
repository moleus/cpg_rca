"""Lossless subset of the graph stream needed by atlas/project_rank.pl."""

import argparse
import csv
import gzip
import hashlib
from pathlib import Path

from rescue import PINS
from score import save
from source import work


def emit(root, label, dest, compiled):
    dest.mkdir(exist_ok=True, parents=True)
    records = []
    with (root / f"{label}-build.csv").open() as f:
        for r in csv.DictReader(f):
            if r["scope"] != "all":
                continue
            key = r["issue"]
            name = key + ".all.tsv.gz"
            path = dest / name
            methods = nodes = 0
            graph = None
            folder = compiled
            if key in PINS:
                folder = work / "repaired"
            with (
                gzip.open(folder / name, "rb") as src,
                path.open("wb") as stream,
                gzip.GzipFile(
                    filename="", fileobj=stream, mode="wb", mtime=0, compresslevel=7
                ) as dst,
            ):
                for line in src:
                    if line.startswith(b"R\t"):
                        methods += 1
                        assert int(line.split(b"\t", 2)[1]) == methods
                    elif line.startswith(b"P\t0\t"):
                        nodes += 1
                    elif line.startswith(b"S\tmethods\t"):
                        assert int(line.split(b"\t")[2]) == methods
                    elif line.startswith(b"D\t"):
                        graph = line.rstrip().split(b"\t")[1].decode()
                    else:
                        continue
                    dst.write(line)
            assert methods == int(r["methods"])
            assert nodes == int(r["visited_values"]) and graph == r["digest"]
            records.append(
                {
                    "issue": key,
                    "methods": methods,
                    "values": nodes,
                    "graph": graph,
                    "bytes": path.stat().st_size,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            )
    save(dest / "inventory.csv", records)
    print(
        len(records),
        sum(e["methods"] for e in records),
        sum(e["bytes"] for e in records),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("label", choices=["new", "past"])
    p.add_argument("--root", type=Path, default=Path("results"))
    p.add_argument("--dest", type=Path)
    p.add_argument("--compiled", type=Path, default=work / "main")
    opts = p.parse_args()
    emit(
        opts.root,
        opts.label,
        opts.dest or opts.root / (opts.label + "-methods"),
        opts.compiled,
    )
