"""Download only the public files named in a pinned RCAEval manifest.

Every file is checked by byte count and SHA-256, including existing cache files.
No credentials, Hugging Face account, or full dataset clone are required.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import time
import urllib.request


def sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def destination(root: Path, relative: str) -> Path:
    target = (root / relative).resolve()
    if not target.is_relative_to(root.resolve()) or target == root.resolve():
        raise ValueError(f"Unsafe manifest path: {relative}")
    return target


def verify(payload: bytes, entry: dict) -> None:
    if len(payload) != entry["bytes"] or sha256(payload) != entry["sha256"]:
        raise ValueError(f"Size or SHA-256 mismatch: {entry['path']}")


def download(manifest_path: Path, output: Path, workers: int = 6, offline: bool = False) -> dict:
    manifest = json.loads(manifest_path.read_text())
    if manifest["dataset"] != "phamquiluan/RCAEval":
        raise ValueError("Unexpected dataset")
    revision = manifest["revision"]
    if len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        raise ValueError("Revision must be a full lowercase commit SHA")
    base = f"https://huggingface.co/datasets/phamquiluan/RCAEval/resolve/{revision}/"
    entries = manifest["files"]
    if workers < 1 or len({entry["path"] for entry in entries}) != len(entries):
        raise ValueError("Invalid worker count or repeated file path")
    for entry in entries:
        destination(output, entry["path"])
        if entry["url"] != base + entry["path"]:
            raise ValueError("Unexpected source URL")

    def one(entry):
        target = destination(output, entry["path"])
        if target.exists():
            verify(target.read_bytes(), entry)
            return {"path": entry["path"], "status": "verified_cache", "bytes": entry["bytes"]}
        if offline:
            raise FileNotFoundError(target)
        for attempt in range(3):
            try:
                with urllib.request.urlopen(entry["url"], timeout=90) as stream:
                    payload = stream.read()
                verify(payload, entry)
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(2)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + ".part")
        temporary.write_bytes(payload)
        temporary.replace(target)
        return {"path": entry["path"], "status": "downloaded", "bytes": entry["bytes"]}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(one, entries))
    return {"dataset": manifest["dataset"], "revision": revision,
            "files": len(results), "bytes": sum(x["bytes"] for x in results),
            "downloaded": sum(x["status"] == "downloaded" for x in results)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args(argv)
    print(json.dumps(download(args.manifest, args.output, args.workers, args.offline)))


if __name__ == "__main__":
    main()
