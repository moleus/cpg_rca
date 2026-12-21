"""Attest the complete, path-sensitive pre-fix inputs. Never export code."""

import hashlib
import os
import sys
from pathlib import Path

from .ninth import descriptions, expected, wave, write_csv
from .ninth_graph import by_key, sources


def record(pin, files):
    assert len(files) == int(pin["regular_java"])
    h = hashlib.sha256()
    for path, data in sorted(files.items()):
        h.update(path.encode("utf-8") + b"\0" + hashlib.sha256(data).digest())
    return {
        "issue": pin["issue"], "repo": pin["repo"], "parent": pin["parent"],
        "tree": pin["tree"], "manifest": pin["java_manifest_sha256"],
        "paths": len(files), "bytes": sum(map(len, files.values())),
        "path_content_sha256": h.hexdigest(),
    }


def main():
    assert __debug__ and wave == "sixteenth"
    assert os.environ["GIT_NO_LAZY_FETCH"] == os.environ["GIT_NO_REPLACE_OBJECTS"] == "1"
    pins = by_key(wave + "-census")
    assert len(pins) == expected and pins.keys() == descriptions().keys()
    rows = [record(r, sources(r)) for r in pins.values()]
    assert len({r["parent"] for r in rows}) == expected
    assert sum(r["paths"] for r in rows) == 59796
    write_csv(Path(sys.argv[2]), rows)


if __name__ == "__main__":
    main()
