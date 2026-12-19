"""Reissue projections from the same ninth graphs with content-relocated observed lines."""

import gzip
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

from verify import read


def adjustments(folder):
    moves = defaultdict(dict)
    for r in read(folder / "alignment-records.csv"):
        before, after = r["prior_line"], r["matching_content_line"]
        if r["kind"] != "frame" or not int(after) or before == after:
            continue
        assert int(before) > 0 and r["ancestor_match"] == "unique"
        stem, name, number = r["projection"].split(" ")
        assert number == before
        change = moves[r["issue"]]
        key = f"{stem}\t{name}\t{number}"
        assert key not in change
        change[key] = f"{stem}\t{name}\t{after}"
    assert len(moves) == 35 and sum(map(len, moves.values())) == 74
    return moves


def update(old, change):
    assert set(change) <= set(old["lines"])
    return dict(old, lines=[change.get(k, k) for k in old["lines"]])


def main(folder):
    from atlas.ninth_graph import Worker, by_key, dest, observations, prod, sources

    source = dest / "graphs-all"
    output = dest / "graphs-moved"
    output.mkdir(exist_ok=True)
    records = by_key("ninth-census")
    moves = adjustments(folder)
    worker = Worker(heap=3072, cpus=1, extra=True)
    try:
        for k, change in sorted(moves.items()):
            record = records[k]
            raw = observations(k, "all")
            base = json.loads((source / (k + ".all.json")).read_bytes())
            assert base["parent"] == record["parent"]
            seeds = update(raw, change)
            target = output / (k + ".all.tsv.gz")
            info = output / (k + ".all.json")
            identity = {
                "issue": k,
                "repo": record["repo"],
                "parent": record["parent"],
                "adjustments": len(change),
                "roots_sha256": hashlib.sha256(
                    json.dumps(seeds, sort_keys=True).encode()
                ).hexdigest(),
            }
            if target.exists() and info.exists():
                existing = json.loads(info.read_bytes())
                if (
                    identity.items() <= existing.items()
                    and existing["digest"] == base["digest"]
                    and hashlib.sha256(target.read_bytes()).hexdigest()
                    == existing["sha256"]
                ):
                    continue
            tmp = target.with_suffix(".writing")
            files = sources(record)
            with gzip.open(tmp, "wb", compresslevel=2) as f:
                stats = worker.run(files, seeds, prod, f.write)
            for attr in (
                "digest",
                "methods",
                "edges",
                "nodes",
                "parsed",
                "logs",
                "frameCalls",
                "visited_receiver",
            ):
                assert stats[attr] == base[attr], (k, attr, stats[attr], base[attr])
            tmp.replace(target)
            data = (
                stats
                | identity
                | {"sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
            )
            stage = info.with_suffix(".writing")
            stage.write_text(json.dumps(data, sort_keys=True))
            stage.replace(info)
            print(k, len(change), stats["parsed"], stats["methods"], flush=True)
    finally:
        worker.close()


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) == 3
    main(Path(sys.argv[2]))
