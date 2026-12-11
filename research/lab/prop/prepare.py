"""Stream the public tarball once and convert the cases of one shard to the compact store.

usage: python prepare.py <shard> <shards> <out> [max_cases]
Raw files are written for one case at a time and deleted after conversion.
"""
import concurrent.futures as cf
import json
import os
import sys
import tarfile
import threading
import time
import traceback
import urllib.request
import zlib
from pathlib import Path

from convert import convert_case

URL = "https://zenodo.org/api/records/17105974/files/rcabench-absolute_anomaly.tar.gz/content"


def work(raw: Path, store: Path):
    try:
        label = convert_case(raw, store)
        return raw.name, label, None
    except Exception:
        return raw.name, None, traceback.format_exc()[-800:]
    finally:
        for path in raw.iterdir():
            path.unlink()
        raw.rmdir()


def main():
    shard, shards, out = int(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3])
    limit = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    raw_root, store = out / "raw", out / "store"
    raw_root.mkdir(parents=True, exist_ok=True)
    store.mkdir(parents=True, exist_ok=True)
    labels, errors = {}, {}
    slots = threading.Semaphore(6)
    started, done = time.time(), 0
    pool = cf.ProcessPoolExecutor(4)

    def finished(future):
        nonlocal done
        slots.release()
        name, label, error = future.result()
        if error:
            errors[name] = error
        else:
            labels[name] = label
        done += 1
        if done % 25 == 0:
            print(f"converted {done} cases, {time.time() - started:.0f}s", flush=True)

    def submit(case: str):
        slots.acquire()
        pool.submit(work, raw_root / case, store).add_done_callback(finished)

    submitted: set = set()

    def stream():
        """One pass over the tarball; cases already submitted are skipped (resume after a broken connection)."""
        nonlocal_state = {"seen": 0, "taken": 0}
        req = urllib.request.Request(URL, headers={"User-Agent": "research-prepare"})
        tar = tarfile.open(fileobj=urllib.request.urlopen(req, timeout=120), mode="r|gz")
        current, taken_current = None, False
        for member in tar:
            case = member.name.split("/")[0]
            if case != current:
                if current is not None and taken_current:
                    submitted.add(current)
                    submit(current)
                if limit and len(submitted) >= limit:
                    return nonlocal_state["seen"]
                current = case
                nonlocal_state["seen"] += 1
                taken_current = (zlib.crc32(case.encode()) % shards == shard) and case not in submitted
                if taken_current:
                    (raw_root / case).mkdir(exist_ok=True)
            if taken_current and member.isfile():
                (raw_root / member.name).write_bytes(tar.extractfile(member).read())
        if current is not None and taken_current:
            submitted.add(current)
            submit(current)
        return nonlocal_state["seen"]

    seen = 0
    for attempt in range(10):
        try:
            seen = stream()
            break
        except Exception as error:  # broken connection: resume, skipping what is done
            print(f"stream attempt {attempt} failed: {error!r}; submitted {len(submitted)}", flush=True)
            time.sleep(30 * (attempt + 1))
    pool.shutdown(wait=True)
    (out / "labels").mkdir(exist_ok=True)
    (out / "labels" / f"labels-{shard}.json").write_text(json.dumps(labels))
    (out / f"prepare-{shard}.json").write_text(json.dumps({"cases_seen": seen, "converted": len(labels),
                                                          "errors": errors, "seconds": round(time.time() - started)}))
    print("seen", seen, "converted", len(labels), "errors", len(errors), "seconds", round(time.time() - started))


if __name__ == "__main__":
    main()
