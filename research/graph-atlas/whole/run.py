"""Cloud stream. Checkpoint one complete graph projection at a time."""

import argparse
import csv
import gzip
import hashlib
import json
import os
import time
import traceback
from pathlib import Path

from source import cases, filehash, manifest, prod, sources, work
from worker import Worker, files_for, roots, scopes


def run(args):
    chosen = [
        r
        for r in cases()
        if r["cohort"] == args.cohort
        and (not args.projects or r["repo"] in args.projects)
        and (not args.issues or r["issue"] in args.issues)
    ]
    if not chosen:
        raise ValueError("empty selection")
    signatures = None
    if args.signatures:
        paths = []
        with Path("classpath.csv").open() as f:
            for dep in csv.DictReader(f):
                jar = work / "lib" / dep["filename"]
                assert hashlib.sha256(jar.read_bytes()).hexdigest() == dep["sha256"]
                paths.append(str(jar.resolve()))
        signatures = os.pathsep.join(paths)
    rescue = None
    if args.resolver or args.rescue:
        from dependencies import resolve
        from rescue import PINS

        if args.signatures or len(chosen) != 1:
            raise ValueError("use rescue on one pinned report at a time")
        target = chosen[0]["issue"]
        if args.resolver and target != "MNG-8469":
            raise ValueError("the resolver rescue is restricted to MNG-8469")
        field, coord, sha = PINS[target]
        (work / "lib").mkdir(exist_ok=True)
        artifact = resolve(coord)
        assert artifact["sha256"] == sha
        signatures = str(work / "lib" / artifact["filename"])
        rescue = (field, coord.rsplit(":", 1)[1])
    worker = Worker(args.heap, args.cpus, signatures, args.detail, args.extra)
    dest = work / args.out
    dest.mkdir(exist_ok=True, parents=True)
    for row in chosen:
        key = row["issue"]
        if all((dest / (key + "." + m + ".json")).is_file() for m in args.scopes):
            continue
        print("BEGIN", key, flush=True)
        try:
            files, attrs = sources(row)
            seeds = roots(key)
            ids = manifest(row)["files"]
        except Exception:  # noqa: BLE001 - record each failed snapshot and continue the census
            traceback.print_exc()
            print("FAILED", key, "input", flush=True)
            continue
        for scope in args.scopes:
            prefix = dest / (key + "." + scope)
            report = Path(str(prefix) + ".json")
            if report.exists():
                continue
            try:
                raw = files_for(files, scope, seeds["selected"], prod)
                before = time.monotonic()
                path = Path(str(prefix) + ".tsv.gz")
                tmp = Path(str(path) + ".writing")
                with (
                    tmp.open("wb") as stream,
                    gzip.GzipFile(
                        filename="", fileobj=stream, mode="wb", mtime=0, compresslevel=2
                    ) as compressed,
                ):
                    stats = worker.run(raw, seeds, prod, compressed.write, args.dump)
                assert (
                    stats.get("scannedSites", 0) + stats["unvisitedSites"]
                    == stats["sourceInvocations"]
                )
                assert stats["parsed"] == len(raw)
                if scope == "all":
                    assert len(raw) == attrs["java"]
                if scope == "production":
                    assert len(raw) == attrs["production"]
                tmp.replace(path)
                sec = round(time.monotonic() - before, 3)
                total = dict(
                    issue=key,
                    repo=row["repo"],
                    parent=row["parent"],
                    scope=scope,
                    cohort=row["cohort"],
                    **attrs,
                    **stats,
                    seconds=sec,
                    anchors=len(seeds["anchors"]),
                    stack=len(seeds["stack"]),
                    input_manifest=filehash({k: ids[k] for k in raw}),
                )
                if rescue:
                    total[rescue[0]] = rescue[1]
                stage = report.with_suffix(".json.writing")
                stage.write_text(json.dumps(total, sort_keys=True))
                stage.replace(report)
                print(
                    "OK",
                    key,
                    scope,
                    len(raw),
                    stats["methods"],
                    stats["nodes"],
                    stats["edges"],
                    stats["diagnostics"],
                    sec,
                    flush=True,
                )
            except Exception:  # noqa: BLE001 - record each failed snapshot and continue the census
                traceback.print_exc()
                print("FAILED", key, scope, flush=True)
                worker.close()
                worker = Worker(
                    args.heap, args.cpus, signatures, args.detail, args.extra
                )
        if args.restart:
            worker.close()
    worker.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cohort", choices=["past", "new"], default="new")
    p.add_argument("--projects", nargs="+")
    p.add_argument("--issues", nargs="+")
    p.add_argument("--scopes", nargs="+", choices=scopes, default=list(scopes))
    p.add_argument("--heap", type=int, default=5400)
    p.add_argument("--cpus", type=int, default=2)
    p.add_argument("--out", default="output")
    p.add_argument("--dump", action="store_true")
    p.add_argument("--extra", action="store_true")
    p.add_argument("--detail", action="store_true")
    p.add_argument("--signatures", action="store_true")
    p.add_argument("--restart", action="store_true")
    p.add_argument("--resolver", action="store_true")
    p.add_argument("--rescue", action="store_true")
    run(p.parse_args())
