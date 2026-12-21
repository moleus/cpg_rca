"""Reconstruct all log matches and stack locations from each complete parent."""

import hashlib
import json
import os
import sqlite3
import zlib
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

from . import coverage_replay as coverage
from .data import queries, root
from .diagnose import anchors, lines, repo, sg
from .report import by_key
from .typed import prod

original = coverage.original
dest = root / "full-roots"


def position_index():
    result = defaultdict(lambda: defaultdict(set))
    with open("results/stack-original.tsv", encoding="utf-8") as f:
        assert next(f) == "issue\tstem\tmethod\tline\n"
        for row in f:
            q, stem, name, line = row.rstrip("\n").split("\t")
            result[q][stem, name].add(int(line))
    return result


def entries(raw, db):
    key = hashlib.sha256(raw).digest()
    row = db.execute("select data from catalog where key=?", (key,)).fetchone()
    if row:
        return json.loads(zlib.decompress(row[0]))
    parsed = sg.extract(raw)
    result = (
        int(parsed[-1]),
        [(a[0], a[1], a[4]) for a in parsed[1]],
    )
    db.execute(
        "insert into catalog values (?,?)",
        (key, zlib.compress(json.dumps(result, separators=(",", ":")).encode())),
    )
    return result


def expand(files, desc, positions, prior, linked, db):
    logs, legacy, frames = {}, {}, set()
    declarations = errors = duplicates = 0
    observed = list(lines(desc))
    for path, raw in files.items():
        error, methods = entries(raw, db)
        errors += error
        stem = Path(path).stem
        production = prod(path)
        keys = set()
        for label, owner, records in methods:
            declarations += 1
            key = path + ":" + label
            if key in keys:
                duplicates += 1
            keys.add(key)
            if (stem, label.split()[-1]) in positions:
                frames.add(key)
            if records:
                m = (None, owner, None, None, records)
                if key in logs:
                    logs[key] = (*m[:4], logs[key][4] + records)
                else:
                    logs[key] = m
                if production:
                    legacy[key] = logs[key]
    prod_logs = anchors(SimpleNamespace(mm=legacy), observed, None)
    all_logs = anchors(SimpleNamespace(mm=logs), observed, None)
    assert prod_logs[:10] == linked["anchors"], (linked["issue"], prod_logs[:10])
    assert prior["anchors"] == linked["anchors"][:6]
    assert set(prod_logs) <= set(all_logs)
    locations = {
        f"{stem}\t{name}\t{ln}"
        for (stem, name), numbers in positions.items()
        for ln in numbers
        if ln
    }
    merged = {
        "anchors": all_logs,
        "stack": sorted(frames.union(linked["stack"])),
        "lines": sorted(locations.union(prior["lines"])),
    }
    for k, expanded in merged.items():
        assert set(prior[k]) <= set(expanded)
    counts = {
        "parsed": len(files),
        "syntax": errors,
        "methods": declarations,
        "collisions": duplicates,
        "old_logs": len(prior["anchors"]),
        "archived_logs": len(linked["anchors"]),
        "prod_logs": len(prod_logs),
        "logs": len(all_logs),
        "old_stack": len(prior["stack"]),
        "raw_stack": len(frames),
        "stack": len(merged["stack"]),
        "old_lines": len(prior["lines"]),
        "lines": len(merged["lines"]),
    }
    return merged, counts


def main():
    assert __debug__ and repo in {"flink", "zookeeper"}
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    original.ninth_graph.cache = root
    fields = queries()
    proofs = by_key("wrapped")
    positions = position_index()
    old = original.observations()[1]
    linked = {r["issue"]: r for r in original.json_rows(repo + "-links")}
    dest.mkdir(exist_ok=True)
    tag = hashlib.sha256()
    for path in (
        Path(__file__),
        Path(sg.extract.__code__.co_filename),
        Path(anchors.__code__.co_filename),
        Path(lines.__code__.co_filename),
        Path(original.ninth_graph.__file__),
    ):
        tag.update(path.read_bytes())
    db = sqlite3.connect(dest / (tag.hexdigest() + ".sqlite"))
    db.execute("create table if not exists catalog(key blob primary key, data blob)")
    checks = []
    for r in coverage.read(coverage.base / "census.csv"):
        if r["repo"] != repo:
            continue
        q = r["issue"]
        desc = fields[q]["description"] or ""
        sha = hashlib.sha256(desc.encode()).hexdigest()
        assert proofs[q]["desc_sha256"] == sha
        files = original.ninth_graph.sources(r)
        with db:
            seeds, counts = expand(files, desc, positions[q], old[q], linked[q], db)
        data = {
            "issue": q,
            "parent": r["parent"],
            "sha": sha,
            "seeds": seeds,
            "counts": counts,
        }
        path = dest / (q + ".json")
        tmp = path.with_suffix(".writing")
        tmp.write_text(json.dumps(data, sort_keys=True))
        tmp.replace(path)
        checks.append(dict(issue=q, repo=repo, **counts))
        print(q, counts, flush=True)
        del files
    db.close()
    assert len(checks) == len(linked)
    original.save(dest / (repo + "-roots.csv"), checks)


if __name__ == "__main__":
    main()
