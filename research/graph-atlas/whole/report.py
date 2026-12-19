"""Generate a standalone Russian graph explorer from the checked release tables."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from verify import read, tsv

folder = Path("results")
new = folder / "ninth"


def index(rows):
    by = {r["issue"]: r for r in rows}
    assert len(by) == len(rows)
    return by


def detail(b):
    labels = (
        "parsed",
        "methods",
        "nodes",
        "edges",
        "syntax",
        "diagnostics",
        "siteSource",
        "siteOther",
        "siteUncertain",
        "sourceInvocations",
        "unvisitedSites",
        "logMethods",
        "frameMethods",
        "logs",
        "frameCalls",
    )
    d = {k: int(b[k]) for k in labels}
    assert (
        sum(
            d[k] for k in ("siteSource", "siteOther", "siteUncertain", "unvisitedSites")
        )
        == d["sourceInvocations"]
    )
    return {
        **d,
        "parent": b["parent"],
        "issue": b["issue"],
        "repo": b["repo"],
        "digest": b["digest"],
    }


def history(group):
    ranks = read(folder / (group + "-ranks.csv"))
    full = index([r for r in ranks if r["scope"] == "all"])
    trimmed = index([r for r in ranks if r["scope"] == "selected"])
    b = index([r for r in read(folder / (group + "-build.csv")) if r["scope"] == "all"])
    methods = defaultdict(list)
    for r in tsv(folder / (group + "-targets.tsv.gz")):
        methods[r["issue"]].append([r["method"]])
    paths = {}
    for r in tsv(folder / (group + "-paths.tsv.gz")):
        if r["scope"] == "all" and r["mode"] == "receiver":
            k = r["issue"]
            if k not in paths or int(r["edges"]) < len(paths[k]) - 1:
                paths[k] = json.loads(r["path"])
    result = []
    for k, r in full.items():
        assert int(r["gold"]) == len(methods[k])
        result.append(
            {
                **detail(b[k]),
                "group": group,
                "targets": methods[k],
                "pool": int(r["pool"]),
                "mapped": int(r["gold_mapped"]),
                "pre": int(r["baseline"]),
                "dist": int(r["receiver"]),
                "hard": int(r["hard"]),
                "reach": int(r["receiver_targets"]),
                "via": int(r["bothcall_targets"]),
                "selected": int(trimmed[k]["gold_mapped"]),
                "short": int(trimmed[k]["receiver_targets"]),
                "values": int(r["values_targets"]),
                "path": paths.get(k, []),
            }
        )
    assert len(result) == (28 if group == "new" else 313)
    return result


def prospective(wave):
    new = folder / wave
    later = wave == "tenth"
    g = index([r for r in read(new / "graphs.csv") if r["view"] == "prior"])
    e = index(read(new / "eligibility.csv"))
    b = index(read(new / "prior-audit.csv"))
    other = index(read(new / "all-audit.csv"))
    f = index(read(new / "alignment-frames.csv"))
    captured = index(read(new / "capture.csv"))
    chance = index(read(new / "chance.csv"))
    assert chance.keys() == e.keys() == captured.keys()

    windows = defaultdict(dict)
    if (new / "window-ranks.csv").exists():
        for q in read(new / "window-ranks.csv"):
            windows[q["issue"]][q["mode"] + q["stack"]] = [
                int(q[key]) for key in ("targets", "distance")
            ]
        assert set(windows) == {k for k, q in e.items() if int(q["primary"])}
        assert all(len(q) == 11 for q in windows.values())
    m = {} if later else index(read(new / "ninth-calibration.csv"))
    observed = defaultdict(dict)
    for r in [] if later else read(new / "observations-ranks.csv"):
        observed[r["issue"]][r["view"]] = [
            int(r[p]) for p in ("targets", "declared", "top_rank")
        ]
    edits = defaultdict(list)
    for r in read(new / "edit-sites.csv"):
        if r["view"] == "prior":
            edits[r["issue"]].append(
                [
                    r["method"],
                    r["old_lines"],
                    r["all_lines"],
                    int(r["distance"]),
                    int(r["all_overlap"]),
                    int(r["insert_only"]),
                ]
            )
    out = []
    for k, r in b.items():
        assert len(edits[k]) == int(e[k]["gold"])
        out.append(
            {
                **detail(g[k]),
                "group": wave,
                "targets": edits[k],
                "pool": int(r["pool"]),
                "primary": int(e[k]["primary"]),
                "scope": e[k]["scope"],
                "reach": int(r["receiver_targets"]),
                "via": int(r["bothcall_targets"]),
                "values": int(r["values_targets"]),
                "mapped": int(r["declared_targets"]),
                "pre": int(r["initialized"]),
                "dist": int(r["distance"]),
                "comb": int(r["combined"]),
                "hard": int(r["hard"]),
                "all": int(other[k]["distance" if later else "combined"]),
                "deep": int(r["deep_receiver_targets"]),
                "shape": None if later else int(m[k]["shape_fusion"]),
                "fusion": None if later else int(m[k]["fusion"]),
                "frames": int(f[k]["frames"]),
                "input": {
                    name: int(value)
                    for name, value in captured[k].items()
                    if name not in ("issue", "repo")
                },
                "window": windows.get(k, {}),
                "chance": {
                    c: float(chance[k][c])
                    for c in (
                        "random",
                        "same_budget",
                        "root_files",
                        "selected_files",
                        "direct",
                        "indirect",
                        "graph",
                        "direct_targets",
                    )
                },
                "shifted": int(f[k]["shifted"]),
                "overlap": sum(v[4] for v in edits[k]),
                "obs": observed[k],
            }
        )
    assert len(out) == (180 if later else 215)
    if not later:
        assert sum(r["primary"] for r in out) == 32
    return out


def render(destination, tenth=False):
    records = history("past") + history("new") + prospective("ninth")
    if tenth:
        records.extend(prospective("tenth"))
    assert len({r["issue"] for r in records}) == len(records)
    data = {
        "records": records,
        "coverage": read(folder / "capture-coverage.csv"),
        "factor": read(new / "factor-summary.csv"),
        "starts": read(new / "root-summary.csv"),
        "shuffles": read(new / "factor-shuffles.csv"),
    }
    template = Path("report.html.in").read_text()
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    assert template.count("@@DATA@@") == 1
    destination.write_text(template.replace("@@DATA@@", raw))
    print(len(records), destination, destination.stat().st_size)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("html", type=Path)
    p.add_argument("--tenth", action="store_true")
    opt = p.parse_args()
    render(opt.html, opt.tenth)
