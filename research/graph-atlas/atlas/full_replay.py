"""Replay all 271 parents with the complete root projections."""

import hashlib
import json
import os
import sys
from pathlib import Path

from . import coverage_replay as coverage
from .data import root
from .report import by_key

original = coverage.original
base = Path("whole/results/coverage")
dest = root / "full-replay"
classes = dest / "classes"


def compare(previous, current, labels):
    for k in (
        "digest",
        "parsed",
        "methods",
        "nodes",
        "edges",
        "methodEdges",
        "sourceInvocations",
        "siteSource",
        "siteOther",
        "siteUncertain",
        "unvisitedSites",
        "syntax",
        "diagnostics",
        "boundMethods",
        "unique",
        "with_expr",
    ):
        assert previous[k] == str(current[k]), (
            current["issue"],
            k,
            previous[k],
            current[k],
        )
    for k in ("logs", "frameCalls", "exactFrameNodes", "anchors", "stack"):
        assert int(previous[k]) <= current[k], (current["issue"], k)
    assert int(previous["pool"]) >= current["pool"]
    current["off_root"] = sum(t["off_root"] for t in labels)
    current["root_targets"] = sum(t["role"] > 0 for t in labels)
    current["was_off_root"] = int(previous["off_root"])
    current["was_off_mapped"] = int(previous["off_mapped"])


def check_edits(previous, labels):
    assert set(previous) == {t["method"] for t in labels}
    for t in labels:
        old = previous[t["method"]]
        for k in ("in_tree", "matches", "expr", "prior"):
            assert old[k] == str(t[k]), (t["issue"], t["method"], k)
        assert int(old["role"]) & t["role"] == int(old["role"])
        assert int(old["off_root"]) >= t["off_root"]
        for mode in original.metrics:
            v = int(old[mode])
            if not t["role"] and v > 0:
                assert 0 < t[mode] <= v, (t["issue"], t["method"], mode, v, t[mode])


def run_one(row, case, seeds, labels, top, worker):
    files = original.ninth_graph.sources(row)
    collect = original.Collect(labels)
    stats = worker.run(files, seeds, original.ninth_graph.prod, collect)
    return collect.finish(case, seeds, files, stats, top)


def main():
    assert __debug__ and not os.getenv("WHOLE_PLACEBO")
    os.environ.update(
        GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1", WHOLE_CLASSES=str(classes)
    )
    original.ninth_graph.cache = root
    cases, old, labels = original.observations()
    input_set = set(sys.argv[2:])
    assert input_set <= cases.keys()
    census = coverage.read(coverage.base / "census.csv")
    assert [r["issue"] for r in census] == list(cases)
    prior = by_key("producer-study")
    reference = {r["issue"]: r for r in coverage.read(base / "cases.csv")}
    targets = {k: {} for k in cases}
    for row in coverage.read(base / "targets.csv"):
        targets[row["issue"]][row["method"]] = row
    assert sum(map(len, targets.values())) == 972
    proof = by_key("wrapped")
    coverage.build(classes)
    digest = hashlib.sha256()
    for path in [
        Path(__file__),
        Path(coverage.__file__),
        Path(original.__file__),
        Path(original.ninth_graph.__file__),
        Path("whole/worker.py"),
        Path("whole/source.py"),
        *sorted(classes.glob("*.class")),
    ]:
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    worker = coverage.Worker(
        heap=int(os.getenv("ORIGINAL_HEAP", "5500")), cpus=1, extra=True
    )
    records = {}
    try:
        for r in sorted(
            census, key=lambda a: (-int(cases[a["issue"]]["strict"]), a["issue"])
        ):
            k = r["issue"]
            if input_set and k not in input_set:
                continue
            case = cases[k]
            data = json.loads((root / "full-roots" / (k + ".json")).read_bytes())
            assert (
                r["repo"] == case["repo"]
                and r["parent"] == case["parent"] == data["parent"]
            )
            assert data["issue"] == k and data["sha"] == proof[k]["desc_sha256"]
            seeds = data["seeds"]
            assert all(set(v) <= set(seeds[key]) for key, v in old[k].items())
            top = json.loads(prior[k]["producers_top"])
            stamp = digest.copy()
            stamp.update(
                json.dumps([r, case, data, labels[k], top], sort_keys=True).encode()
            )
            path = dest / (k + ".json")
            record = json.loads(path.read_bytes()) if path.exists() else {}
            dirty = record.get("stamp") != stamp.hexdigest()
            if dirty:
                record = run_one(r, case, seeds, labels[k], top, worker)
                record["stamp"] = stamp.hexdigest()
            summary = record["summary"]
            compare(reference[k], summary, record["targets"])
            check_edits(targets[k], record["targets"])
            summary["trace_strict"] = int(
                int(case["strict"])
                and not (int(proof[k]["method"]) or int(proof[k]["fixed_method"]))
            )
            if dirty:
                tmp = path.with_suffix(".writing")
                tmp.write_text(json.dumps(record))
                tmp.replace(path)
            records[k] = record
            print(
                k,
                summary["anchors"],
                summary["stack"],
                summary["root_targets"],
                flush=True,
            )
    finally:
        worker.close()
    assert records.keys() == (input_set or cases.keys())
    ordered = [records[k] for k in cases if k in records]
    name = "pilot-" if input_set else ""
    original.save(dest / (name + "cases.csv"), [d["summary"] for d in ordered])
    original.save(
        dest / (name + "targets.csv"), [t for d in ordered for t in d["targets"]]
    )


if __name__ == "__main__":
    main()
