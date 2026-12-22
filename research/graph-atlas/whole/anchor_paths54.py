"""Replay each unique extra logger from the independent source scan in the unchanged graph."""

import csv
import json
import lzma
import os
import sys
from hashlib import file_digest, sha256
from pathlib import Path

from whole.cuts43 import PANEL, RESULTS, engine, read, save

OUT = RESULTS / "anchor_paths54"


def identify(issue, path):
    (chosen,) = (
        r
        for r in read(RESULTS / "anchors20/singletons.csv")
        if r["issue"] == issue and r["channel"] == "logs"
    )
    (row,) = (
        r
        for r in read(RESULTS / "anchors20/cases.csv")
        if r["issue"] == issue and r["channel"] == "logs" and r["same"] == "1"
    )
    assert row["single"] == row["new_any_root"] == "1"
    assert chosen["production"] == row["new_production_root"]
    (expected,) = (
        s.split()[0]
        for s in (PANEL / "export.sha256").read_text().splitlines()
        if s.endswith("/methods.tsv.xz")
    )
    with path.open("rb") as f:
        assert file_digest(f, "sha256").hexdigest() == expected
    found = []
    with lzma.open(path, "rt") as f:
        for i, r in enumerate(csv.reader(f, delimiter="\t")):
            if not i:
                assert r[:3] == ["issue", "id", "method"]
            elif (
                r[0] == issue
                and sha256((r[2] + "\n").encode()).hexdigest() == row["selected_sha"]
            ):
                assert r[3] == chosen["production"] and r[15] == "0"
                found.append((int(r[1]), r[2]))
    assert i == 1556961
    (selected,) = found
    return row, selected


def replay(issue, path):
    row, (idx, logger) = identify(issue, path)
    (g,) = (
        r
        for r in read(PANEL / "graphs.csv")
        if r["view"] == "all" and r["issue"] == issue
    )
    case = engine.by_key(engine.wave + "-census")[issue]
    assert (
        g["parent"] == case["parent"] and g["manifest"] == case["java_manifest_sha256"]
    )
    seeds = engine.observations(issue, "all")
    assert (
        sha256(json.dumps(seeds, sort_keys=True).encode()).hexdigest()
        == g["roots_sha256"]
    )
    assert not seeds["anchors"]
    seeds["anchors"] = [logger]
    cols = None
    roles = set()
    reached = {}

    def observe(line):
        nonlocal cols
        if line.startswith(b"R\t"):
            _, n, key, *fields = line.split(b"\t")
            if int(fields[6]) & 1:
                assert key.decode() == logger
                roles.add(int(n))
        elif line.startswith(b"Z\t"):
            _, n, *values = line.split()
            if n == b"0":
                assert cols is None
                cols = (values.index(b"deep_receiver"), values.index(b"deep_bothcall"))
            else:
                i = int(n)
                assert i not in reached
                reached[i] = tuple(int(values[p]) for p in cols)

    worker = engine.Worker(
        heap=int(os.environ.get("BIG_HEAP", "9200")), cpus=2, extra=True, log_info=True
    )
    try:
        stats = worker.run(
            engine.sources(case),
            seeds,
            engine.production_for(engine.wave, engine.prod),
            observe,
        )
    except BaseException:
        if worker.proc is not None and worker.proc.poll() is None:
            worker.proc.kill()
            worker.proc.wait()
        raise
    finally:
        worker.close()
    assert cols is not None and roles == {idx}
    for key in (
        "digest",
        "methods",
        "boundMethods",
        "nodes",
        "edges",
        "parsed",
        "diagnostics",
        "syntax",
        "frameCalls",
        "sourceInvocations",
    ):
        assert str(stats.get(key, 0)) == (g[key] or "0"), key
    summary = {
        "issue": issue,
        "graph": g["digest"],
        "logger": idx,
        "identity": row["selected_sha"],
        "production": row["new_production_root"],
        "messages": row["matched"],
        "files": g["parsed"],
        "methods": g["methods"],
        "logCalls": stats.get("logs", 0),
        "frames": stats.get("frameCalls", 0),
        "dataMethods": sum(d > 0 for d, _ in reached.values()),
        "callMethods": sum(c > 0 for _, c in reached.values()),
    }
    save(OUT / (issue + "-receipt.csv"), [summary])
    labels = [r for r in read(PANEL / "evaluation/edits.csv") if r["issue"] == issue]
    edits = []
    for e in labels:
        i = int(e["id"])
        old = [int(e[k]) for k in ("deep_receiver", "deep_bothcall")]
        now = reached.get(i, (-1, -1))
        assert i != idx and all(
            x < 0 or 0 < y <= x for x, y in zip(old, now, strict=True)
        )
        edits.append(
            {
                "issue": issue,
                "id": i,
                "registered": e["registered"],
                "dataBefore": old[0],
                "data": now[0],
                "callBefore": old[1],
                "call": now[1],
            }
        )
    save(OUT / (issue + "-edits.csv"), edits)


if __name__ == "__main__":
    assert __debug__ and engine.wave == "twentieth" and len(sys.argv) == 3
    replay(sys.argv[1], Path(sys.argv[2]))
