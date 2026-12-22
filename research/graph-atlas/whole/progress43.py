"""Cross-check a completed prefix in scratch or replay its receipt offline."""
import csv
import hashlib
import sys
from pathlib import Path

from collect43 import ROOT, PANELS, verify, check_edit, index, read


def checkpoint(wave, count, work=None):
    results = ROOT / "whole/results"
    p = results / wave
    pairs = read(ROOT / f"results/{wave}-pairs.csv")
    if wave == "nineteenth":
        pairs += read(ROOT / "results/nineteenth-legacy-pairs.csv")
    assert len(pairs) == PANELS[wave] and 0 < count <= len(pairs)
    keys = [r["issue"] for r in pairs[:count]]
    graphs = index([g for g in read(p / "graphs.csv") if g["view"] == "all"], "issue")
    cases = index(read(p / "evaluation/cases.csv"), "issue")
    targets = index(read(p / "evaluation/edits.csv"), "issue", "id")
    assert set(graphs) == set(cases) == {(r["issue"],) for r in pairs}
    data = {}
    for part in ("graphs", "scope", "unbound", "edits", "conflicts"):
        data[part] = {k: [] for k in keys}
        if work is not None:
            for k in keys:
                directory = work / wave
                assert (directory / "verified" / k).read_text().strip() == k
                f = directory / part / (k + ".csv")
                if f.is_file():
                    data[part][k] = read(f)
        else:
            for r in read(results / "cuts43" / wave / (part + ".csv")):
                if r["issue"] in data[part]:
                    data[part][r["issue"]].append(r)
    h = hashlib.sha256()
    out = dict(wave=wave, snapshots=count, methods=0, reached=0, edits=0, unbound=0, scope=0)
    for k in keys:
        for part in data.values():
            assert all(r["issue"] == k for r in part[k])
        g, = data["graphs"][k]
        edits, missing, scope, conflicts = (data[x][k] for x in ("edits", "unbound", "scope", "conflicts"))
        verify(graphs[k,], g, missing, scope)
        assert len({r["path"] for r in conflicts}) == int(g["cut_duplicate_files"])
        assert len(edits) == int(cases[k,]["mapped"])
        for e in edits:
            check_edit(e, targets.pop((k, e["id"])), {r["id"] for r in missing})
        assert not any(i == k for i, _ in targets)
        h.update(f"{k},{g['graph']},{g['signature']}\n".encode())
        for field in ("methods", "reached"):
            out[field] += int(g[field])
        for field in ("unbound", "scope", "edits"):
            out[field] += len(data[field][k])
    return dict(**out, graphs_and_distances=h.hexdigest())


if __name__ == "__main__":
    assert __debug__ and 3 <= len(sys.argv) <= 4
    row = checkpoint(sys.argv[1], int(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) == 4 else None)
    writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
    writer.writeheader()
    writer.writerow(row)
