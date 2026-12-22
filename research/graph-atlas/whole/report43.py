"""Assemble a standalone, read-only view of the public ledgers from 43–46."""
import json
from pathlib import Path
import sys

from collect43 import CUTS, PANELS, ROOT, index, read

D = ROOT / "whole/results"


def payload():
    windows = read(D / "service-cuts41/ranks.csv")
    service = read(D / "service-quality/loss43.csv")
    assert len(service) == 930 and len(windows) == 540
    assert all(r["scope"] == r["words"] for r in service + windows)
    for r in windows:
        if r["mode"] == "observed" and r["seconds"] != "300":
            service.append(dict(case=r["case"], scenario=r["scenario"], side=r["seconds"],
                                hidden="", target="0", **{c: r[c] for c in ("before", "after",
                                                         "logs", "all", "scope", "words")}))
    for r in service:
        assert set(r) == {"case", "scenario", "side", "hidden", "target", "before", "after",
                          "logs", "all", "scope", "words"}
    archive = read(ROOT / "results/quality43-archive.csv")
    context = []
    for r in read(ROOT / "results/quality43-load.csv"):
        if r["group"] == "all":
            context.append(r)
    assert len(context) == 11 and {r["n"] for r in context} == {"217"}
    pairs = read(ROOT / "results/paired44-46.csv")
    changes = [r for r in pairs if r["experiment"] == "44" and r["arm"] == "registered_archive"]
    operations = [r for r in pairs if r["experiment"] == "46" and r["group"] == "all_total"]
    assert len(changes) == 6 and len(operations) == 5
    graphs = []
    for wave, size in PANELS.items():
        p = D / "cuts43" / wave
        cases, totals = (index(read(p / f), "issue") for f in ("cases.csv", "graphs.csv"))
        assert len(cases) == size and cases.keys() == totals.keys()
        for (k,), row in sorted(cases.items()):
            graphs.append(dict(wave=wave, issue=k, repo=row["repo"], methods=int(totals[k,]["methods"]),
                               difficult=int(row["difficult"]), hit=int(row["hit"]), edits=int(row["edits"]),
                               full=int(row["reached"]), **{c: int(row["reached"])-int(row[c+"Lost"]) for c in CUTS}))
    assert len(graphs) == 287 and len(set(r["issue"] for r in graphs)) == 287
    assert sum(r["edits"] for r in graphs) == 801
    for r in read(ROOT / "results/cuts43-ablations.csv"):
        selected = [g for g in graphs if r["wave"] in ("all", g["wave"]) and (r["group"] == "all" or g["difficult"])]
        assert len(selected) == int(r["reports"])
        assert sum(g[r["cut"]] > 0 for g in selected) == int(r["with_path"])
        assert sum(g[r["cut"]] for g in selected) == int(r["retained"])
    return dict(graphs=graphs, service=service, archive=archive, context=context,
                changes=changes, operations=operations)


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) == 1
    source = Path(__file__).with_suffix(".html.in").read_text()
    assert source.count("@@DATA@@") == 1
    raw = json.dumps(payload(), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    print(source.replace("@@DATA@@", raw.replace("<", r"\u003c")), end="")
