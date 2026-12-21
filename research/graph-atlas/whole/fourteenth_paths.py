"""Lossless sparse export of the selected value and receiver paths. No labels."""

import csv
import gzip
import hashlib
import itertools
import json
import lzma
import sys
from pathlib import Path
from typing import NamedTuple


class Step(NamedTuple):
    node: int
    parent: int
    relation: str
    edge: int
    site: int


class Check(NamedTuple):
    conflicts: int
    missing: int
    matched: int
    stored: int
    supplied: int

    @property
    def accepted(self):
        return not (self.conflicts or self.missing)


def check(steps):
    """Steps in edit-to-observation order. Each conflict consumes a pair."""
    stack = []
    missing = conflicts = matched = 0
    for step in reversed(steps):
        rel, site = step.relation, step.site
        if rel in ("load", "store"):
            stack.clear()
        if rel in ("return", "argument") and not site:
            missing += 1
        if rel == "return":
            stack.append(site)
        if rel == "argument" and stack:
            expected = stack.pop()
            if site and expected:
                if expected == site:
                    matched += 1
                else:
                    conflicts += 1
    stored = any(
        a.relation == "store" and b.relation == "load"
        for a, b in itertools.pairwise(steps)
    )
    return Check(
        conflicts,
        missing,
        matched,
        int(stored),
        int(stored and steps[0].relation == "argument"),
    )


def walk(tree, start, distance):
    assert start > 0 and 0 <= distance <= 24
    path = []
    node = start
    for _ in range(distance):
        step = tree[node]
        assert step.parent and step.relation != "null"
        path.append(step)
        node = step.parent
    assert tree[node].parent == 0 and tree[node].relation == "null"
    return path


def parse(tags, raw):
    transfers = {}
    seen = {}
    trees = [{}, {}]
    starts = []
    count = 0
    h = hashlib.sha256()
    for line in tags:
        flag, mode, node, parent, edge, rel, site = line.decode().strip().split("\t")
        key = (int(mode), int(node))
        step = Step(int(node), int(parent), rel, int(edge), int(site))
        assert flag == "I" and key[0] in (0, 1) and key not in transfers
        assert step.edge > 0 and step.site >= 0 and rel in ("argument", "return")
        assert rel != "return" or step.site in (0, step.parent)
        assert seen.setdefault(step.edge, step) == step
        transfers[key] = step
    n_tags = len(transfers)
    for line in raw:
        h.update(line)
        if line.startswith((b"P\t0\t", b"P\t1\t")):
            _, mode, node, parent, rel, _ = line.decode().split("\t", 5)
            m, n, p = int(mode), int(node), int(parent)
            assert n not in trees[m] and n > 0
            if rel in ("argument", "return"):
                step = transfers.pop((m, n))
                assert (step.parent, step.relation) == (p, rel)
            else:
                step = Step(n, p, rel, 0, 0)
            trees[m][n] = step
        elif line.startswith(b"R\t"):
            r = line.split(b"\t", 14)
            count += 1
            assert int(r[1]) == count
            for m, i in enumerate((10, 12)):
                d, n = int(r[i]), int(r[i + 1])
                assert (d == -1 and n == 0) or (0 <= d <= 24 and n > 0)
                if n:
                    starts.append((count, m, n, d))
    assert not transfers
    return trees, starts, count, h.hexdigest(), n_tags


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export(work, out):
    with open(out / "root-counts.csv") as f:
        keys = [r["issue"] for r in csv.DictReader(f)]
    assert len(set(keys)) == len(keys) == 466
    with (
        lzma.open(out / "starts.tsv.xz", "wt", preset=3) as a,
        lzma.open(out / "steps.tsv.xz", "wt", preset=3) as b,
        open(out / "stock.csv", "w") as c,
    ):
        starts_out = csv.writer(a, delimiter="\t", lineterminator="\n")
        edges_out = csv.writer(b, delimiter="\t", lineterminator="\n")
        starts_out.writerow(
            ("issue", "view", "id", "mode", "node", "distance", *Check._fields)
        )
        edges_out.writerow(("issue", "view", "mode", *Step._fields))
        proof_out = None
        for key in keys:
            for view in ("prior", "all"):
                folder = work / "sites" / view
                proof = json.loads((folder / (key + ".json")).read_bytes())
                raw = work / ("graphs-" + view) / (key + ".all.tsv.gz")
                meta = raw.with_suffix("").with_suffix(".json")
                tags = folder / (key + ".tsv.gz")
                data = json.loads(meta.read_bytes())
                assert proof["issue"] == data["issue"] == key and proof["view"] == view
                assert proof["metadata_sha256"] == sha(meta)
                assert proof["projection_sha256"] == data["sha256"] == sha(raw)
                assert proof["tags_sha256"] == sha(tags)
                assert (
                    proof["digest"] == data["digest"]
                    and proof["version"] == data["version"]
                )
                with gzip.open(tags) as t, gzip.open(raw) as f:
                    trees, starts, count, digest, n_tags = parse(t, f)
                assert digest == proof["stock_raw_sha256"] and count == data["methods"]
                used = set()
                for i, m, start, d in starts:
                    path = walk(trees[m], start, d)
                    starts_out.writerow((key, view, i, m, start, d, *check(path)))
                    used.add((m, start))
                    used.update((m, s.parent) for s in path)
                for m, node in sorted(used):
                    edges_out.writerow((key, view, m, *trees[m][node]))
                proof.update(
                    methods=count,
                    transfers=n_tags,
                    starts=len(starts),
                    used=len(used),
                    visited=sum(map(len, trees)),
                )
                if proof_out is None:
                    proof_out = csv.DictWriter(c, proof.keys(), lineterminator="\n")
                    proof_out.writeheader()
                proof_out.writerow(proof)
    print("verified stock and exported actual paths", len(keys) * 2)


if __name__ == "__main__":
    assert __debug__
    export(
        Path(sys.argv[1]) / "prospective-fourteenth",
        Path(__file__).parent / "results" / "fourteenth",
    )
