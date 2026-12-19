"""Post-hoc comparison of all reached expression start lines to old-side edit ranges."""

import argparse
import gzip
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path

from inference import save
from verify import read, tsv

EXPR = {"read", "write", "op", "literal", "local", "call"}
KEY = re.compile(r"(.+):(\d+)-(\d+) (.+)")
POINT = re.compile(r"^\d+@(.+\.java):(\d+)/([^/]+)/")
HUNK = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@")


def offsets(changes, points, n):
    if not changes or not points:
        return 0
    return len({(b - a) % n for a in changes for b in points})


def hunks(raw):
    edits = set()
    inserts = set()
    for line in raw.split(b"\n"):
        m = HUNK.match(line)
        if not m:
            continue
        pos, count = int(m[1]), int(m[2] or 1)
        if count:
            edits.update(range(pos, pos + count))
        else:
            inserts.add(pos)
    return edits, inserts


def diff(repo, record, p):
    return hunks(
        subprocess.check_output(
            [
                "git",
                "-C",
                str(repo),
                "--literal-pathspecs",
                "diff",
                "--no-renames",
                "--no-ext-diff",
                "--no-textconv",
                "--no-color",
                "--unified=0",
                record["parent"],
                record["fix"],
                "--",
                p,
            ]
        )
    )


def owner(spans, line):
    inside = [x for x in spans if x[0] <= line <= x[1]]
    if not inside:
        return None
    size = min(hi - lo for lo, hi, _ in inside)
    matches = [k for lo, hi, k in inside if hi - lo == size]
    return matches[0] if len(matches) == 1 else None


def serialize(values):
    return " ".join(map(str, sorted(values)))


def graph(stream, targets):
    paths = {KEY.fullmatch(k)[1] for k in targets}
    names = defaultdict(list)
    spans = defaultdict(list)
    points = defaultdict(dict)
    tree = {}
    for line in stream:
        if line.startswith("P\t1\t"):
            _, _, i, prev, op, source = line.rstrip("\n").split("\t")
            tree[int(i)] = (int(prev), op, source)
            loc = POINT.match(source)
            if int(prev) and loc and loc[1] in paths and loc[3] in EXPR:
                points[loc[1]][int(i)] = int(loc[2])
        elif line.startswith("R\t"):
            row = line.rstrip("\n").split("\t")
            k = row[2]
            if k in targets:
                names[k].append((int(row[12]), int(row[13])))
            path = k.rsplit(":", 1)[0]
            if path in paths:
                m = KEY.fullmatch(k)
                spans[path].append((int(m[2]), int(m[3]), k))
    return names, spans, points, tree


def locate(evidence, method, changes, inserts):
    names, spans, points, tree = evidence
    p, low, high, _ = KEY.fullmatch(method).groups()
    low = int(low)
    high = int(high)
    n = high - low + 1
    edited = {line for line in changes if low <= line <= high}
    attached = {line for line in inserts if low - 1 <= line <= high}
    mapped = len(names[method]) == 1
    d, w = names[method][0] if mapped else (-1, 0)
    sites = set()
    ambiguous = set()
    nearest = 0
    via = set()
    if d > 0:
        assert w in points[p]
        assert low <= points[p][w] <= high
        owned = {line for line in points[p].values() if low <= line <= high}
        for line in owned:
            k = owner(spans[p], line)
            if k == method:
                sites.add(line)
            if k is None:
                ambiguous.add(line)
        nearest = points[p][w]
        # The R record establishes the exact owner of the witness even for a nested declaration.
        hops = 0
        while w:
            if w in points[p] and points[p][w] in sites:
                via.add(points[p][w])
            w = tree[w][0]
            if w:
                hops += 1
            assert hops <= 24
        assert hops == d
    return {
        "method": method,
        "mapped": int(mapped),
        "distance": d,
        "span": n,
        "old_lines": serialize(edited),
        "insertion_sites": serialize(attached),
        "nearest": nearest,
        "shortest_path_lines": serialize(via),
        "all_lines": serialize(sites),
        "skipped_ambiguous": serialize(ambiguous),
        "edits": len(edited),
        "insertions": len(attached),
        "reachable": int(d > 0),
        "any_edit": int(bool(edited)),
        "insert_only": int(bool(attached) and not edited),
        "reached_edit": int(bool(edited) and d > 0),
        "nearest_overlap": int(nearest in edited and nearest in sites),
        "shortest_overlap": int(bool(via & edited)),
        "all_overlap": int(bool(sites & edited)),
        "shifting_offsets": offsets(edited, sites, n),
    }


def extract(work, folder, pairs, tenth=False):
    meta = read(folder / "eligibility.csv")
    pairs = {r["issue"]: r for r in read(pairs)}
    assert len(meta) == len(pairs) == (180 if tenth else 215)
    rows = []
    presence = []
    for r in meta:
        key = r["issue"]
        record = pairs[key]
        repo = work / ("tenth" if tenth else "ninth") / (r["repo"] + ".git")
        root = work / ("prospective-tenth" if tenth else "prospective")
        target = {t["method"] for t in tsv(root / "prior" / (key + "-targets.tsv.gz"))}
        assert len(target) == int(r["gold"])
        assert (
            subprocess.check_output(
                ["git", "-C", str(repo), "rev-parse", record["fix"] + "^1"], text=True
            ).strip()
            == record["parent"]
        )
        by = {p: diff(repo, record, p) for p in {KEY.fullmatch(k)[1] for k in target}}
        for policy in ("prior", "all"):
            base = root / ("graphs-" + policy)
            info = json.loads((base / (key + ".all.json")).read_text())
            assert info["parent"] == record["parent"]
            with gzip.open(base / (key + ".all.tsv.gz"), "rt") as f:
                evidence = graph(f, target)
            presence.append(
                {
                    "issue": key,
                    "view": policy,
                    "digest": info["digest"],
                    "targets": len(target),
                }
            )
            for method in sorted(target):
                p = KEY.fullmatch(method)[1]
                row = locate(evidence, method, *by[p])
                rows.append(dict(issue=key, repo=r["repo"], view=policy, **row))
    save(folder / "edit-sites.csv", rows)
    save(folder / "edit-index.csv", presence)


def validate(folder, tenth=False):
    meta = {r["issue"]: r for r in read(folder / "eligibility.csv")}
    data = read(folder / "edit-sites.csv")
    index = {(r["issue"], r["view"]): r for r in read(folder / "edit-index.csv")}
    assert len(index) == 2 * len(meta) and len(meta) == (180 if tenth else 215)

    def numbers(text):
        return {int(t) for t in text.split()}

    cases = defaultdict(dict)
    for r in data:
        k, v = r["issue"], r["view"]
        assert r["method"] not in cases[k, v]
        cases[k, v][r["method"]] = r
        changes = numbers(r["old_lines"])
        sites = numbers(r["all_lines"])
        short = numbers(r["shortest_path_lines"])
        assert short <= sites
        assert int(r["edits"]) == len(changes)
        assert int(r["reachable"]) == (int(r["distance"]) > 0)
        assert int(r["shortest_overlap"]) == bool(changes & short)
        assert int(r["all_overlap"]) == bool(changes & sites)
        assert int(r["nearest_overlap"]) <= int(r["shortest_overlap"])
        assert int(r["shifting_offsets"]) == offsets(changes, sites, int(r["span"]))
    for v in ("prior", "all"):
        reported = {r["issue"]: r for r in read(folder / (v + "-audit.csv"))}
        for k, r in meta.items():
            batch = cases[k, v]
            assert reported[k]["digest"] == index[k, v]["digest"]
            assert len(batch) == int(r["gold"]) == int(index[k, v]["targets"])
            assert set(batch) == set(cases[k, "prior"])
            assert sum(int(x["reachable"]) for x in batch.values()) == int(
                reported[k]["receiver_targets"]
            )
    summary = []
    for v in ("prior", "all"):
        for split in ("intake", "primary", "unique", "outside"):
            eligible = [
                k
                for k, r in meta.items()
                if split == "intake"
                or (int(r[split]) and (split != "outside" or int(r["primary"])))
            ]
            rr = [r for k in eligible for r in cases[k, v].values()]
            row = {
                "view": v,
                "group": split,
                "reports": len(eligible),
                "targets": len(rr),
            }
            for col in (
                "mapped",
                "any_edit",
                "insert_only",
                "reachable",
                "reached_edit",
                "nearest_overlap",
                "shortest_overlap",
                "all_overlap",
            ):
                row["methods_" + col] = sum(int(r[col]) for r in rr)
                row["cases_" + col] = len({r["issue"] for r in rr if int(r[col])})
            row["shifted_expected_methods"] = round(
                sum(int(r["shifting_offsets"]) / int(r["span"]) for r in rr), 6
            )
            summary.append(row)
    save(folder / "edit-summary.csv", summary)
    print("verified", len(data), "method-view pairs")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--folder", type=Path)
    p.add_argument("--work", type=Path)
    p.add_argument("--pairs", type=Path)
    p.add_argument("--tenth", action="store_true")
    a = p.parse_args()
    wave = "tenth" if a.tenth else "ninth"
    folder = a.folder or Path("results") / wave
    if a.work:
        extract(
            a.work, folder, a.pairs or Path(f"../results/{wave}-pairs.csv"), a.tenth
        )
    validate(folder, a.tenth)
