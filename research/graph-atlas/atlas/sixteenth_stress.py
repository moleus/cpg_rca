"""Reproject changed method roots. Use a separate scratch directory for every view."""

import gzip
import hashlib
import json
import os
import sys
from pathlib import Path

from .ninth_graph import Worker, dest, observations, prod, production_for, sources, wave
from .report import by_key
from .sixteenth_excerpt import VIEWS


def digest(data):
    return hashlib.sha256(data).hexdigest()


def variants(k):
    original = observations(k, "all")
    seen = {"all": original}
    yield "all", "all", original
    for v in VIEWS:
        r = json.loads(gzip.decompress((dest / "excerpt" / v / (k + ".gz")).read_bytes()))
        assert r.keys() == original.keys() and r["lines"] == original["lines"]
        use = next((name for name, old in seen.items() if old == r), v)
        seen.setdefault(use, r)
        yield v, use, r


def project(worker, pin, scratch):
    files = None
    k = pin["issue"]
    for v, use, seeds in variants(k):
        if v == "all" or use != v:
            continue
        folder = scratch / v
        folder.mkdir(exist_ok=True, parents=True)
        path = folder / (k + ".all.tsv.gz")
        side = folder / (k + ".all.json")
        identity = dict(
            issue=k, view=v, manifest=pin["java_manifest_sha256"],
            parent=pin["parent"], roots=digest(json.dumps(seeds, sort_keys=True).encode()),
        )
        if side.exists():
            prior = json.loads(side.read_bytes())
            assert identity.items() <= prior.items() and digest(path.read_bytes()) == prior["sha256"]
            continue
        if files is None:
            files = sources(pin)
        tmp = path.with_suffix(".writing")
        with tmp.open("wb") as stream, gzip.GzipFile(
            filename="", fileobj=stream, mode="wb", mtime=0, compresslevel=2
        ) as out:
            stats = worker.run(files, seeds, production_for(wave, prod), out.write)
        assert stats["parsed"] == len(files) == int(pin["regular_java"])
        assert stats["edges"] == sum(n for name, n in stats.items() if name.startswith("edge_"))
        assert stats["sourceInvocations"] == sum(
            stats.get(c, 0) for c in ("siteSource", "siteOther", "siteUncertain", "unvisitedSites")
        )
        tmp.replace(path)
        meta = identity | stats | {"sha256": digest(path.read_bytes())}
        pending = side.with_suffix(".writing")
        pending.write_text(json.dumps(meta, sort_keys=True))
        pending.replace(side)
        print(k, v, stats["parsed"], stats["methods"], flush=True)


def main():
    assert __debug__ and wave == "sixteenth" and os.getenv("WHOLE_PLACEBO") != "1"
    scratch = Path(sys.argv[2]).resolve()
    assert scratch != dest and not scratch.is_relative_to(dest)
    pins = list(by_key(wave + "-census").values())
    assert len(pins) == 27
    lane, lanes = map(int, sys.argv[3:5])
    assert 0 <= lane < lanes
    worker = Worker(heap=3072, cpus=1, extra=True, log_info=True)
    try:
        for pin in pins[lane::lanes]:
            project(worker, pin, scratch)
    finally:
        worker.close()


if __name__ == "__main__":
    main()
