"""Measure observation alignment without access to rankings or changed methods."""

import argparse
import csv
import gzip
import hashlib
import json
import re
import subprocess
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import tree_sitter as ts
import tree_sitter_java

from verify import read

parser = ts.Parser(ts.Language(tree_sitter_java.language()))


def sha(buf):
    return hashlib.sha256(buf).hexdigest()


def write(path, rows):
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=cols, lineterminator="\n", restval=0)
        w.writeheader()
        w.writerows(rows)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def index(repo, commit):
    files = {}
    stems = defaultdict(list)
    for entry in git(repo, "ls-tree", "-rz", "--full-tree", commit).split(b"\0"):
        if not entry.endswith(b".java"):
            continue
        header, path = entry.split(b"\t", 1)
        mode, kind, blob = header.split()
        if mode not in (b"100644", b"100755") or kind != b"blob":
            continue
        p = path.decode()
        files[p] = blob.decode()
        stems[Path(p).stem].append(p)
    return files, stems


@lru_cache(maxsize=256)
def parse(repo, h):
    data = git(repo, "cat-file", "blob", h)
    assert (
        hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == h
    )
    lines = data.split(b"\n")
    root = parser.parse(data).root_node
    fn = defaultdict(list)
    queue = [root]
    while queue:
        node = queue.pop()
        if node.type in (
            "method_declaration",
            "constructor_declaration",
            "compact_constructor_declaration",
        ):
            name = node.child_by_field_name("name")
            if name is not None:
                key = data[name.start_byte : name.end_byte].decode(errors="replace")
                fn[key].append(
                    (
                        node.start_point.row + 1,
                        node.end_point.row + 1,
                        sha(data[node.start_byte : node.end_byte]),
                        node.has_error,
                    )
                )
        queue.extend(node.named_children)
    return fn, lines


def candidates(repo, inventory, stem, name, line):
    files, stems = inventory
    result = []
    for p in stems.get(stem, ()):
        fn, lines = parse(repo, files[p])
        for lo, hi, digest, broken in fn.get(name, ()):
            if lo <= line <= hi and not broken:
                result.append(
                    (p, lo, hi, digest, sha(lines[line - 1].removesuffix(b"\r")))
                )
    return result


def reason(repo, inventory, stem, name, line, hits):
    if hits:
        return "unique" if len(hits) == 1 else "ambiguous"
    files, stems = inventory
    if stem not in stems:
        return "no_stem"
    methods = [m for p in stems[stem] for m in parse(repo, files[p])[0].get(name, ())]
    if not methods:
        return "no_method"
    if any(m[0] <= line <= m[1] for m in methods):
        return "parse_error"
    return "outside_span"


def relocated(repo, inventory, before, name, number):
    if len(before) != 1:
        return 0
    p, low, _, code, previous = before[0]
    if p not in inventory[0]:
        return 0
    functions, lines = parse(repo, inventory[0][p])
    other = [m for m in functions.get(name, ()) if not m[3] and m[2] == code]
    if len(other) != 1:
        return 0
    updated = number + other[0][0] - low
    if sha(lines[updated - 1].removesuffix(b"\r")) != previous:
        return 0
    return updated


def match_source(repo, before, after, method):
    hit = re.fullmatch(r"(.+):(\d+)-(\d+) (.+)", method)
    assert hit, method
    p, low, high, name = hit.groups()
    assert p in after, p
    rows, _ = parse(repo, after[p])
    span = int(low), int(high)
    current = [r for r in rows.get(name, ()) if r[:2] == span]
    if len(current) != 1 or current[0][3]:
        return "unsupported", 0
    if p not in before:
        return "missing_file", 0
    if before[p] == after[p]:
        return "same_file", int(low)
    old, _ = parse(repo, before[p])
    prior = [r for r in old.get(name, ()) if not r[3] and r[2] == current[0][2]]
    if not prior:
        return "not_identical", 0
    if len(prior) > 1:
        return "ambiguous", 0
    return ("same_span" if prior[0][:2] == span else "shifted"), prior[0][0]


def row_for(work, versions, r, detail, wave="ninth"):
    key, repo = r["issue"], r["repo"]
    checkout = work / wave / (repo + ".git")
    record = versions[key]
    parent = r["parent"]
    ancestor = record["report_ancestor"]
    assert record["repo"] == repo
    clock = int(record["report_epoch"])
    expected = (
        git(checkout, "rev-list", "--first-parent", "-1", f"--before=@{clock}", parent)
        .decode()
        .strip()
    )
    assert ancestor == expected and re.fullmatch(r"[a-f0-9]{40}", ancestor)
    ahead = index(checkout, parent)
    earlier = ahead if ancestor == parent else index(checkout, ancestor)
    assert len(ahead[0]) == int(r["regular_java"])
    with gzip.open(
        work
        / ("prospective-tenth" if wave == "tenth" else "prospective")
        / "roots"
        / (key + ".gz")
    ) as f:
        raw = json.load(f)
    base = {"issue": key, "repo": repo, "ancestor": ancestor, "parent": parent}
    counts = Counter()
    for role, field in [("logger", "anchors"), ("stack", "stack")]:
        seen = set(raw[field])
        counts[role] = len(seen)
        for k in sorted(seen):
            status, old = match_source(checkout, earlier[0], ahead[0], k)
            p = k.rsplit(":", 1)[0]
            counts[role + "_" + status] += 1
            if earlier[0].get(p) != ahead[0][p]:
                counts[role + "_file_diff"] += 1
            detail.append(
                {
                    "issue": key,
                    "kind": role,
                    "projection": k,
                    "status": status,
                    "prior_line": old,
                    "current_path": p,
                    "prior_path": p if p in earlier[0] else "",
                }
            )
    counts["frames"] = len(set(raw["lines"]))
    for s in sorted(set(raw["lines"])):
        stem, name, number = s.split("\t")
        a, b = [
            candidates(checkout, t, stem, name, int(number)) for t in (earlier, ahead)
        ]
        why_a = reason(checkout, earlier, stem, name, int(number), a)
        why_b = reason(checkout, ahead, stem, name, int(number), b)
        adjusted = relocated(checkout, ahead, a, name, int(number))
        if adjusted and adjusted != int(number):
            counts["relocated"] += 1
        counts["ancestor_unique"] += int(len(a) == 1)
        counts["parent_unique"] += int(len(b) == 1)
        counts["ancestor_ambiguous"] += int(len(a) > 1)
        counts["parent_ambiguous"] += int(len(b) > 1)
        if len(a) == 1 and len(b) == 1:
            if a[0][0] != b[0][0]:
                status = "different_path"
            elif a[0][4] != b[0][4]:
                status = "different_line"
            elif a[0][3] != b[0][3]:
                status = "same_line_changed_method"
            else:
                status = "same_line_and_method"
            counts["both_unique"] += 1
        elif len(a) == 1:
            status = "earlier_only"
        elif len(b) == 1:
            status = "parent_only"
        else:
            status = "neither_unique"
        counts["frame_" + status] += 1
        detail.append(
            {
                "issue": key,
                "kind": "frame",
                "ancestor_match": why_a,
                "parent_match": why_b,
                "matching_content_line": adjusted,
                "projection": s.replace("\t", " "),
                "status": status,
                "prior_line": int(number) if len(a) == 1 else 0,
                "current_path": b[0][0] if len(b) == 1 else "",
                "prior_path": a[0][0] if len(a) == 1 else "",
            }
        )
    return base | dict(counts)


def run(work, history, census, dest, wave="ninth"):
    versions = {r["issue"]: r for r in read(history) if r["dataset"] == wave}
    intake = read(census)
    assert len(versions) == len(intake) == {"tenth": 180, "ninth": 215}[wave]
    rows = []
    detail = []
    for i, r in enumerate(intake):
        rows.append(row_for(work, versions, r, detail, wave))
        if i % 20 == 0:
            print("audited", i + 1, flush=True)
    dest.mkdir(exist_ok=True, parents=True)
    write(dest / "alignment.csv", rows)
    write(dest / "alignment-records.csv", detail)
    print("checked", len(rows), len(detail))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--history", type=Path)
    p.add_argument("--census", type=Path)
    p.add_argument("--dest", type=Path)
    p.add_argument("--tenth", action="store_true")
    a = p.parse_args()
    wave = "tenth" if a.tenth else "ninth"
    h = "tenth-versions" if a.tenth else "project-versions"
    run(
        a.work,
        a.history or Path(f"../results/{h}.csv"),
        a.census or Path(f"../results/{wave}-census.csv"),
        a.dest or Path("results") / wave,
        wave,
    )
