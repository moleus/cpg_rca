"""Reproject the same Java sources for each available message window."""

import gzip
import hashlib
import json
import os
import sys
import time
from pathlib import Path

from verify import read


def main():
    from atlas.ninth_graph import (
        Worker,
        by_key,
        dest,
        observations,
        prod,
        sources,
        wave,
    )

    cases = by_key(wave + "-census")
    base = Path(sys.argv[2]).resolve() / wave
    classes = Path(os.environ["WHOLE_CLASSES"])
    assert (classes / "Window.class").is_file()
    fingerprint = hashlib.sha256()
    for c in sorted(classes.glob("*.class")):
        fingerprint.update(hashlib.sha256(c.read_bytes()).digest())
    keys = [r["issue"] for r in read(dest / "eligibility.csv") if int(r["primary"])]
    assert len(keys) == (32 if wave == "ninth" else 41)
    keys.sort(
        key=lambda k: (k != "TWILL-120", cases[k]["repo"] == "brooklyn-server", k)
    )
    worker = Worker(heap=3072, cpus=1)
    out = base / "runs"
    out.mkdir(exist_ok=True)
    try:
        for i, k in enumerate(keys, 1):
            t = time.monotonic()
            r = cases[k]
            variants = json.loads((base / "variants" / (k + ".json")).read_bytes())
            assert set(variants) == {"template", "first", "error", "prefix", "uncut"}
            pre = observations(k, "prior")
            assert pre["anchors"] == variants["template"] and not pre["lines"]
            assert all(len(q) <= 6 for q in variants.values())
            seeds = {
                "anchors": sorted({v for values in variants.values() for v in values}),
                "lines": [
                    name + "|" + v for name, values in variants.items() for v in values
                ],
                "stack": pre["stack"],
            }
            identify = {
                "issue": k,
                "repo": r["repo"],
                "parent": r["parent"],
                "classes": fingerprint.hexdigest(),
                "roots_sha256": hashlib.sha256(
                    json.dumps(pre, sort_keys=True).encode()
                ).hexdigest(),
                "variants": hashlib.sha256(
                    json.dumps(seeds, sort_keys=True).encode()
                ).hexdigest(),
            }
            info = out / (k + ".json")
            target = out / (k + ".tsv.gz")
            if info.exists() and target.exists():
                old = json.loads(info.read_bytes())
                if (
                    identify.items() <= old.items()
                    and old["raw_sha256"]
                    == hashlib.sha256(gzip.decompress(target.read_bytes())).hexdigest()
                ):
                    continue
            files = sources(r)
            content = bytearray()

            def emit(line, buf=content):
                if line.startswith((b"W\t", b"V\t", b"D\t")):
                    buf.extend(line)

            stats = worker.run(files, seeds, prod, emit)
            assert stats["parsed"] == len(files) == int(r["regular_java"])
            assert content.count(b"W\t") == 11
            identify.update(
                {c: stats[c] for c in ("methods", "digest", "nodes", "edges", "parsed")}
            )
            identify.update(raw_sha256=hashlib.sha256(content).hexdigest())
            target.write_bytes(gzip.compress(content, mtime=0))
            info.write_text(json.dumps(identify, sort_keys=True))
            print(wave, i, k, len(files), round(time.monotonic() - t, 2), flush=True)
    finally:
        worker.close()


if __name__ == "__main__":
    main()
