"""Matched path control. Run once after run.sh using its same work directory."""
import json
from pathlib import Path
import sys
from build import build
from inputs import DATASETS, sources
from report import compare, read_graph


def main(work):
    base = json.loads((work / "builds.json").read_text())
    target = work / "staging-builds.json"
    if not target.exists():
        build(work, runs=("forward",), output=target.name)
    doc = json.loads(target.read_text())
    assert all(doc[k] == base[k] for k in ("java", "classpath_sha256", "python", "architecture"))
    doc["comparisons"] = {}
    for dataset in DATASETS:
        original = sources(dataset, work / "csv.jar")
        row = doc["runs"][dataset]["forward"]
        a, x, ba = read_graph(work, dataset, "forward", row, original)
        pairs = doc["comparisons"][dataset] = {}
        for run in ("base", "rank", "rank2"):
            other = base["runs"][dataset][run]
            assert row["source_sha256"] == other["source_sha256"]
            b, y, bb = read_graph(work, dataset, run, other, original)
            pairs[run] = r = compare(a, b, x, y, ba, bb)
            print(dataset, "forward to", run, r["same_call_id"], r["calls"], flush=True)
            assert r["untouched"]["strict"]["false"] == 0
            del b, bb
    (work / "staging.json").write_text(json.dumps(doc, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
