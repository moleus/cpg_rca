"""Reconcile sources, cohort flags and full graph identity, separate from prediction."""

import csv
import gzip
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

INPUT = Path("results")
FOLDER = Path("whole/results/seventeenth")


def table(path, name="issue", n=81):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    out = {r[name]: r for r in rows}
    assert len(out) == len(rows) == n, path
    return out


def sources():
    pins = table(INPUT/"seventeenth-census.csv")
    pairs = table(INPUT/"seventeenth-pairs.csv")
    hashes = table(FOLDER/"source-content.csv")
    batches = table(FOLDER/"blobs.csv", "repo", 4)
    assert pins.keys() == pairs.keys() == hashes.keys()
    for col in ("parent", "tree"):
        assert len({r[col] for r in pins.values()}) == 81
    counts, paths = Counter(), Counter()
    for key,pin in pins.items():
        obs, pair = hashes[key], pairs[key]
        assert pin["parent"] == obs["parent"] == pair["parent"]
        assert pin["tree"] == obs["tree"]
        assert pin["java_manifest_sha256"] == obs["manifest"]
        assert int(obs["bytes"]) > 0 and len(bytes.fromhex(obs["path_content_sha256"])) == 32
        assert obs["paths"] == pin["regular_java"]
        assert pin["repo"] == obs["repo"] == pair["repo"]
        assert all(pin[t] == "0" for t in ("links","submodules","nonregular_java"))
        counts[pin["repo"]] += 1
        paths[pin["repo"]] += int(obs["paths"])
    assert sum(paths.values()) == 74413 and counts.keys() == batches.keys()
    for project,row in batches.items():
        assert counts[project] == int(row["reports"])
        assert paths[project] == int(row["java_occurrences"])
        assert int(row["parent_blobs"]) <= int(row["distinct_blobs"]) <= (
            int(row["parent_blobs"]) + int(row["modified_production_after"]))
    print("verified source receipts", len(pins), sum(paths.values()))
    return pins


def eligibility():
    from .ninth import dest, wave
    from .ninth_score import read_inputs
    from .variable_inputs import artifact

    assert wave == "seventeenth"
    pins = sources()
    pairs = table(INPUT/"seventeenth-pairs.csv")
    rows = table(dest/"eligibility.csv")
    roots = table(dest/"root-counts.csv")
    overlap = table(INPUT/"seventeenth-overlap.csv")
    excluded, duplicates = set(), set()
    for key,pair in pairs.items():
        r, z = rows[key], overlap[key]
        with gzip.open(dest/"roots"/(key+".gz")) as f:
            obs = json.load(f)
        original = artifact(pair, "remote")
        assert obs["anchors"] == original["all_logs"] and obs["stack"] == original["all_frames"]
        assert [len(obs[x]) for x in ("anchors","stack","lines")] == [
            int(roots[key][c]) for c in ("logger","stack","frames")]
        assert pair["parent"] == roots[key]["parent"] == pins[key]["parent"]
        assert pair["repo"] == roots[key]["repo"] == r["repo"] == z["repo"]
        assert r["scope"] == original["scope"]
        clean = not any(z[n] for n in ("raw","words","source"))
        duplicate = any(z["within_"+n] for n in ("raw","words","source"))
        if not clean:
            excluded.add(key)
        if clean and duplicate:
            duplicates.add(key)
        selected = clean and r["scope"] == "remote" and bool(int(r["strict"])) and not int(r["frame_gold"])
        assert int(r["clean"]) == clean and int(r["primary"]) == selected
        assert int(r["unique"]) == (selected and not duplicate)
        scores, gold = read_inputs(key,r)
        assert gold == set(original["gold"])
        best = max((scores[n] for n in gold.intersection(scores)), default=None)
        assert int(r["initialized"]) == (sum(v>=best for v in scores.values()) if best is not None else 0)
    assert len(excluded) == 1 and len(duplicates) == 5
    print("verified eligibility and initialization", len(rows), "primary", sum(int(r["primary"]) for r in rows.values()))


def graphs(work):
    folder = work/"prospective-seventeenth"
    pins = sources()
    count = 0
    for key,pin in pins.items():
        with gzip.open(folder/"roots"/(key+".gz")) as f:
            roots = json.load(f)
        earlier = dict(anchors=roots["anchors"][:6], stack=roots["stack"][:10], lines=[])
        views = []
        for view,seeds in (("prior",earlier),("all",roots)):
            path = folder/("graphs-"+view)/(key+".all.json")
            r = json.loads(path.read_bytes())
            assert all(r[k]==pin[k] for k in ("parent","tree","issue","repo"))
            assert r["manifest"] == pin["java_manifest_sha256"] and r["parsed"] == int(pin["regular_java"])
            assert r["roots_sha256"] == hashlib.sha256(json.dumps(seeds,sort_keys=True).encode()).hexdigest()
            assert r["sha256"] == hashlib.sha256(path.with_suffix(".tsv.gz").read_bytes()).hexdigest()
            assert r["sourceInvocations"] == sum(r.get(k,0) for k in (
                "siteSource","siteOther","siteUncertain","unvisitedSites"))
            assert r["edges"] == sum(v for k,v in r.items() if k.startswith("edge_"))
            views.append(r)
        a,b = views
        for c in ("methods","digest","nodes","edges","version","methodEdges","sourceInvocations",
                  "siteSource","siteOther","siteUncertain","unvisitedSites","parsed","diagnostics"):
            assert a.get(c) == b.get(c), (key,c)
        count += a["methods"]
    print("verified full graph pairs",len(pins),"methods per view",count)


if __name__ == "__main__":
    assert __debug__
    if sys.argv[1:] == ["sources"]:
        sources()
    elif sys.argv[2:] == ["eligibility"]:
        eligibility()
    elif sys.argv[2:] == ["graphs"]:
        graphs(Path(sys.argv[1]))
    else:
        raise ValueError("use sources, WORK eligibility or WORK graphs")
