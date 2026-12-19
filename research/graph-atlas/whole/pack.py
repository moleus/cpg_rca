"""Lossless XZ bundles per project. No tar member paths or project code."""

import argparse
import csv
import gzip
import hashlib
import json
import lzma
import re
from collections import defaultdict
from pathlib import Path

from rescue import PINS
from verify import read


def safe_name(name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
        raise ValueError(name)
    return name + ".xz"


def unpack(path, expected=None, out=None):
    rows = []
    stream = None
    key = None
    with lzma.open(path, "rb") as f:
        try:
            for line in f:
                if line.startswith(b"K\t"):
                    assert key is None
                    _, raw, project, commit = line.rstrip(b"\n").decode().split("\t")
                    assert re.fullmatch(r"[A-Z0-9]+-\d+", raw)
                    assert safe_name(project) == path.name.removesuffix(".writing")
                    assert re.fullmatch(r"[0-9a-f]{40}", commit)
                    key = raw
                    nodes = methods = 0
                    declared = None
                    sha = hashlib.sha256()
                    if out is not None:
                        target = out / (key + ".all.tsv.gz")
                        if target.exists():
                            raise FileExistsError(target)
                        tmp = target.with_suffix(".writing")
                        stream = gzip.open(tmp, "xb", compresslevel=3)  # noqa: SIM115 - closed per case or in finally
                    continue
                assert key
                sha.update(line)
                if stream is not None:
                    stream.write(line)
                if line.startswith(b"P\t0\t"):
                    nodes += 1
                elif line.startswith(b"R\t"):
                    methods += 1
                    assert int(line.split(b"\t", 2)[1]) == methods
                elif line.startswith(b"S\tmethods\t"):
                    declared = int(line.split(b"\t")[2])
                elif line.startswith(b"D\t"):
                    graph = line.rstrip().split(b"\t")[1].decode()
                    assert re.fullmatch(r"[a-f0-9]{64}", graph)
                    assert declared == methods
                    record = {
                        "issue": key,
                        "repo": project,
                        "parent": commit,
                        "methods": str(methods),
                        "values": str(nodes),
                        "graph": graph,
                        "sha256": sha.hexdigest(),
                    }
                    if expected is not None:
                        assert record == expected[key]
                    if stream is not None:
                        stream.close()
                        tmp.replace(target)
                        stream = None
                    rows.append(record)
                    key = None
                else:
                    raise ValueError(line[:50])
        finally:
            if stream is not None:
                stream.close()
    assert key is None and rows
    return rows


def create(folder, repo, rows):
    from source import work

    path = folder / safe_name(repo)
    stage = path.with_suffix(".xz.writing")
    infos = []
    if not path.exists():
        options = [{"id": lzma.FILTER_LZMA2, "preset": 3, "dict_size": 32 << 20}]
        with lzma.open(stage, "wb", filters=options) as out:
            for r in rows:
                key = r["issue"]
                raw = work / ("repaired" if key in PINS else "main")
                info = json.loads((raw / (key + ".all.json")).read_text())
                assert info["parent"] == r["parent"] and info["scope"] == "all"
                out.write(f"K\t{key}\t{repo}\t{r['parent']}\n".encode())
                sha = hashlib.sha256()
                with gzip.open(raw / (key + ".all.tsv.gz"), "rb") as f:
                    for l in f:
                        if l.startswith((b"P\t0\t", b"R\t", b"S\tmethods\t", b"D\t")):
                            out.write(l)
                            sha.update(l)
                infos.append(
                    {
                        "issue": key,
                        "repo": repo,
                        "parent": r["parent"],
                        "methods": str(info["methods"]),
                        "values": str(info["visited_values"]),
                        "graph": info["digest"],
                        "sha256": sha.hexdigest(),
                    }
                )
        assert unpack(stage) == infos
        stage.replace(path)
    else:
        infos = unpack(path)
    assert [r["issue"] for r in rows] == [x["issue"] for x in infos]
    print(repo, len(infos), path.stat().st_size, flush=True)
    return infos


def build(folder, partial):
    from source import cases, work

    folder.mkdir(exist_ok=True, parents=True)
    projects = defaultdict(list)
    for r in cases():
        if r["cohort"] == "past":
            projects[r["repo"]].append(r)
    index = []
    for repo, rows in sorted(projects.items()):
        if partial and any(
            not (
                work
                / ("repaired" if r["issue"] in PINS else "main")
                / (r["issue"] + ".all.json")
            ).exists()
            for r in rows
        ):
            continue
        index.extend(create(folder, repo, rows))
    assert partial or len(index) == 313
    with (folder / "inventory.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=index[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(index)


def verify(folder, dest, projects):
    known = {r["issue"]: r for r in read(folder / "inventory.csv")}
    if dest is not None:
        dest.mkdir(exist_ok=True, parents=True)
    wanted = {k for k, r in known.items() if not projects or r["repo"] in projects}
    assert wanted
    recovered = []
    for repo in sorted({known[k]["repo"] for k in wanted}):
        rows = unpack(folder / safe_name(repo), known, dest)
        recovered.extend(r["issue"] for r in rows)
    assert sorted(recovered) == sorted(wanted)
    print(
        "verified",
        len(wanted),
        "projections",
        sum(int(known[k]["methods"]) for k in wanted),
        "methods",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--folder", type=Path, default=Path("results/past-methods"))
    p.add_argument("--unpack", type=Path)
    p.add_argument("--projects", nargs="+")
    p.add_argument("--build", action="store_true")
    p.add_argument("--partial", action="store_true")
    a = p.parse_args()
    if a.build:
        build(a.folder, a.partial)
    else:
        verify(a.folder, a.unpack, a.projects)
