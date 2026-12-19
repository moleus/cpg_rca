"""Generate relation experiments with no access to the labels or the ranking."""

import gzip
import hashlib
import json
import os
import sys
import time
from pathlib import Path


def main():
    from atlas.ninth_graph import Worker, by_key, dest, observations, prod, sources

    base = dest / "graphs-prior"
    root_test = os.getenv("WHOLE_PLACEBO") == "1"
    budget = os.getenv("ROOT_BUDGET") == "1"
    assert not (budget and root_test)
    out = dest / (
        "graphs-budget" if budget else "graphs-random" if root_test else "graphs-factor"
    )
    out.mkdir(exist_ok=True)
    records = by_key("ninth-census")
    classes = Path(os.environ["WHOLE_CLASSES"])
    fingerprint = hashlib.sha256()
    for c in sorted(classes.glob("*.class")):
        fingerprint.update(hashlib.sha256(c.read_bytes()).digest())
    assert (classes / "RootBudget.class").exists() == budget
    assert (classes / "Factor.class").exists() == (not root_test and not budget)
    keep = (b"Q\t", b"Y\t", b"D\t") if root_test else (b"U\t", b"I\t", b"J\t", b"D\t")
    if budget:
        keep = (b"B\t", b"H\t", b"D\t")
    worker = Worker(heap=3072, cpus=1)
    failures = []
    keys = list(dict.fromkeys(sys.argv[2:] + list(records)))
    if root_test or budget:
        start = int(os.getenv("ROOT_PART", "0"))
        step = int(os.getenv("ROOT_PARTS", "1"))
        assert 0 <= start < step
        keys = keys[start::step]
    try:
        for i, k in enumerate(keys, 1):
            t = time.monotonic()
            r = records[k]
            meta = json.loads((base / (k + ".all.json")).read_bytes())
            assert r["parent"] == meta["parent"]
            seeds = observations(k, "prior")
            identity = {
                "issue": k,
                "repo": r["repo"],
                "parent": r["parent"],
                "digest": meta["digest"],
                "classes": fingerprint.hexdigest(),
                "roots_sha256": hashlib.sha256(
                    json.dumps(seeds, sort_keys=True).encode()
                ).hexdigest(),
            }
            assert identity["roots_sha256"] == meta["roots_sha256"]
            if budget:
                seeds["lines"] = observations(k, "all")["lines"]
                identity["lines_sha256"] = hashlib.sha256(
                    json.dumps(seeds["lines"]).encode()
                ).hexdigest()
            target = out / (k + ".tsv.gz")
            info = out / (k + ".json")
            if target.exists() and info.exists():
                existing = json.loads(info.read_bytes())
                if (
                    identity.items() <= existing.items()
                    and hashlib.sha256(target.read_bytes()).hexdigest()
                    == existing["sha256"]
                ):
                    continue
            try:
                tmp = target.with_suffix(".writing")
                files = sources(r)
                with gzip.open(tmp, "wb", compresslevel=3) as f:

                    def emit(line):
                        if line.startswith(keep):
                            f.write(line)

                    stats = worker.run(files, seeds, prod, emit)
                for attr in (
                    "digest",
                    "methods",
                    "edges",
                    "nodes",
                    "parsed",
                    "logs",
                    "frameCalls",
                    "visited_receiver",
                    "visited_values",
                ):
                    assert stats[attr] == meta[attr], (k, attr, stats[attr], meta[attr])
                tmp.replace(target)
                data = identity | {
                    "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                    "methods": stats["methods"],
                }
                if root_test:
                    for col in ("forcedGlobal", "forcedLocal", "placeboSeed"):
                        data[col] = stats[col]
                stage = info.with_suffix(".writing")
                stage.write_text(json.dumps(data, sort_keys=True))
                stage.replace(info)
                print(
                    i,
                    k,
                    stats["parsed"],
                    stats["methods"],
                    target.stat().st_size,
                    round(time.monotonic() - t, 2),
                    flush=True,
                )
            except (OSError, ValueError, RuntimeError, AssertionError):
                import traceback

                traceback.print_exc()
                worker.close()
                failures.append(k)
    finally:
        worker.close()
    assert not failures, failures


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError
    main()
