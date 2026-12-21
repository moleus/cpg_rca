"""Reconcile both full declaration inventories and inherited candidate sets before scoring."""

import csv
import gzip
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

from fourteenth_tables import BASE, ROOT, indexed, save


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_projection(folder, r, view, roots, recovery):
    k = r["issue"]
    path = folder / ("graphs-" + view) / (k + ".all.tsv.gz")
    info = path.with_suffix("").with_suffix(".json")
    data = json.loads(info.read_bytes())
    proof = json.loads((folder / "sites" / view / (k + ".json")).read_bytes())
    ref = json.loads(
        (folder / "sites" / ("reference-" + view) / (k + ".json")).read_bytes()
    )
    assert all(r[j] == data[j] for j in ("issue", "repo", "parent", "tree"))
    assert data["manifest"] == r["java_manifest_sha256"] and data["parsed"] == int(
        r["regular_java"]
    )
    assert data["sha256"] == proof["projection_sha256"] == sha(path)
    assert proof["metadata_sha256"] == sha(info)
    assert proof["tags_sha256"] == sha(folder / "sites" / view / (k + ".tsv.gz"))
    assert proof["stock_raw_sha256"] == ref["sha256"]
    assert ref["stats"].items() <= data.items()
    backend = ref["identity"]
    assert (
        proof["parser"] == backend["parser"]
        and (proof["parser"] != "stock") == recovery
    )
    assert proof["version"] == data["version"] and proof["stock"] == backend["version"]
    assert backend["issue"] == k and backend["manifest"] == data["manifest"]
    seeds = (
        roots
        if view == "all"
        else {
            "anchors": roots["anchors"][:6],
            "stack": roots["stack"][:10],
            "lines": [],
        }
    )
    assert (
        backend["roots"]
        == data["roots_sha256"]
        == hashlib.sha256(json.dumps(seeds, sort_keys=True).encode()).hexdigest()
    )
    assert data["sourceInvocations"] == sum(
        data.get(j, 0)
        for j in ("siteSource", "siteOther", "siteUncertain", "unvisitedSites")
    )
    assert data["edges"] == sum(n for j, n in data.items() if j.startswith("edge_"))
    names = []
    inventory = {}
    h = hashlib.sha256()
    with gzip.open(path) as f:
        for line in f:
            h.update(line)
            if line.startswith(b"F\t"):
                _, name, *counters = line.rstrip().split(b"\t")
                assert name not in inventory
                inventory[name] = tuple(map(int, counters))
            if line.startswith(b"R\t"):
                _, i, name, _ = line.split(b"\t", 3)
                assert int(i) == len(names) + 1
                names.append(name.decode())
    assert len(names) == data["methods"] == sum(x[0] for x in inventory.values())
    assert h.hexdigest() == ref["sha256"] and len(inventory) == data["parsed"]
    return data, names, inventory


def main(work):
    folder = work / "prospective-fourteenth"
    metadata = indexed(BASE / "eligibility.csv")
    parser = indexed(BASE / "parser.csv")
    inputs = indexed(ROOT / "results/fourteenth-census.csv")
    records = []
    for k, r in inputs.items():
        with gzip.open(folder / "roots" / (k + ".gz")) as f:
            roots = json.load(f)
        recovered = int(parser[k]["assertions"]) > 0
        a, b = [
            read_projection(folder, r, v, roots, recovered) for v in ("prior", "all")
        ]
        assert a[1:] == b[1:]
        data, names, _ = a
        for field in (
            "version",
            "digest",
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
        ):
            assert data.get(field) == b[0].get(field), (k, field)
        counts = Counter(names)
        prior = set()
        with gzip.open(folder / "prior" / (k + "-features.tsv.gz"), "rt") as f:
            for row in csv.DictReader(f, delimiter="\t"):
                score = float(row["initialized"])
                assert (
                    row["issue"] == k
                    and row["scope"] == "all"
                    and 0 <= score
                    and math.isfinite(score)
                )
                assert row["method"] not in prior
                prior.add(row["method"])
        assert len(prior) == int(metadata[k]["pool"])
        retained = len(prior - counts.keys())
        records.append(
            {
                "issue": k,
                "repo": r["repo"],
                "java": data["parsed"],
                "methods": len(names),
                "prior": len(prior),
                "added": sum(n for name, n in counts.items() if name not in prior),
                "unmatched": retained,
                "ambiguous": sum(n for n in counts.values() if n > 1),
                "pool": len(names) + retained,
                "names_sha256": hashlib.sha256("\n".join(names).encode()).hexdigest(),
            }
        )
    assert len(records) == 466 and sum(r["java"] for r in records) == 575415
    save("inventory", records)
    print(
        "checked pairs and expanded candidates",
        len(records),
        sum(r["pool"] for r in records),
    )


if __name__ == "__main__":
    assert __debug__
    main(Path(sys.argv[1]))
