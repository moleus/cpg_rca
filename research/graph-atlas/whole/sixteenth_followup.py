"""Post-evaluation diagnostics of method spans, line contacts and start methods."""

import csv
import gzip
import lzma
import subprocess
import sys

import tree_sitter as ts
import tree_sitter_java
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import groupby
from pathlib import Path

from atlas.target_paths import production_for
from fifteenth_lines import HUNK, METHOD, change, measure
from fifteenth_verify import BASE, keyed, read, sha, write
from source import prod

WAVE = "sixteenth"
ROOT = BASE / WAVE


def overlaps(hunk, start, end):
    a, n = int(hunk[1]), int(hunk[2] or 1)
    if n == 0:
        return start <= a < end
    return start < a + n and end >= a


def classify(directory, parent, unmatched):
    """Distinguish bodyless declarations from other unmatched method spans."""
    language = ts.Language(tree_sitter_java.language())
    parser = ts.Parser(language)
    query = ts.Query(language, "(method_declaration) @method")
    paths = {METHOD.fullmatch(k)[1] for k in unmatched}
    empty = set()
    for path in paths:
        raw = subprocess.check_output(
            ["git", "-C", directory, "cat-file", "blob", parent + ":" + path]
        )
        tree = parser.parse(raw)
        for node in ts.QueryCursor(query).captures(tree.root_node).get("method", []):
            if node.child_by_field_name("body") is None:
                name = node.child_by_field_name("name").text.decode()
                lo, hi = node.start_point.row + 1, node.end_point.row + 1
                empty.add(f"{path}:{lo}-{hi} {name}")
    return len(unmatched & empty)


def patch_rows(work, pairs, targets, missing_rows):
    keep = production_for(WAVE, prod)
    with lzma.open(ROOT / "methods.tsv.xz", "rt") as f:
        rows = csv.DictReader(f, delimiter="\t")
        for key, group in groupby(rows, lambda r: r["issue"]):
            pin = pairs[key]
            directory = work / WAVE / (pin["repo"] + ".git")
            raw = subprocess.check_output([
                "git", "-C", directory, "diff", "--no-renames", "--diff-filter=M",
                "--name-only", "-z", pin["parent"], pin["fix"],
            ])
            paths = [p for p in raw.decode().split("\0") if keep(p)]
            assert len(paths) == int(pin["files"])
            by_file = {p: [] for p in paths}
            for row in group:
                label = row["method"]
                path = label.rsplit(":", 1)[0]
                if path in by_file and not row["id"].startswith("u"):
                    m = METHOD.fullmatch(label)
                    assert m
                    by_file[path].append((label, int(m[2]), int(m[3])))
            hits, empty, missing = set(), 0, 0
            total = insertions = covered = by_gold = 0
            for path, spans in by_file.items():
                diff = change(directory, pin["parent"], pin["fix"], path)
                empty += int(not spans)
                for h in HUNK.finditer(diff):
                    total += 1
                    insertions += int(h[2] == b"0")
                    labels = {k for k, a, b in spans if overlaps(h, a, b)}
                    hits.update(labels)
                    covered += bool(labels)
                    by_gold += bool(labels & targets[key])
                missing += int(not any(k in targets[key] for k, _, _ in spans))
            unmatched = hits - targets[key]
            missing_rows.append(dict(
                issue=key, outside_catalogue=len(unmatched),
                bodyless=classify(directory, pin["parent"], unmatched),
            ))
            yield dict(
                issue=key, repo=pin["repo"], files=len(paths), files_without_methods=empty,
                files_without_edit_key=missing, hunks=total, insertion_only=insertions,
                hunks_in_span=covered, hunks_in_key=by_gold, edit_keys=len(targets[key]),
                touched_spans=len(hits), span_only=len(hits - targets[key]),
                key_only=len(targets[key] - hits),
            )


def call_rows(work, scratch, targets):
    @lru_cache(maxsize=None)
    def distance(k, view, expected):
        path = (work / "prospective-sixteenth/graphs-all" if view == "all" else scratch / view)
        path = path / (k + ".all.tsv.gz")
        assert sha(path.read_bytes()) == expected
        result = {}
        with gzip.open(path, "rt") as f:
            for line in f:
                if not line.startswith("R\t"):
                    continue
                row = line.split("\t")
                if row[2] in targets[k]:
                    assert row[2] not in result
                    role, call = int(row[9]), int(row[24])
                    assert not (role and call > 0)
                    result[row[2]] = 0 if role else call
        assert set(result) == targets[k]
        return result

    baseline = {}
    for r in read(ROOT / "excerpt/cases.csv"):
        key, view = r["issue"], r["view"]
        d = distance(key, r["projection"], r["stream"])
        if view == "all":
            baseline[key] = d
        base = baseline[key]
        active = sum(v == 0 for v in d.values())
        positive = sum(v > 0 for v in d.values())
        assert positive == int(r["bothcall_targets"])
        yield dict(
            issue=key, view=view, starts=active, positive=positive, inclusive=active + positive,
            start_to_positive=sum(base[k] == 0 and v > 0 for k, v in d.items()),
            absent_to_positive=sum(base[k] < 0 and v > 0 for k, v in d.items()),
            lost=sum(base[k] >= 0 and v < 0 for k, v in d.items()),
        )


def main(work, scratch, out):
    pairs = keyed(BASE.parents[1] / "results/sixteenth-pairs.csv")
    targets = defaultdict(set)
    with gzip.open(ROOT / "targets.tsv.gz", "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            targets[r["issue"]].add(r["method"])
    out.mkdir(exist_ok=True, parents=True)
    missing_rows = []
    patches = list(patch_rows(work, pairs, targets, missing_rows))
    write(out / "missing.csv", missing_rows)
    assert len(patches) == len(pairs) == 27
    write(out / "spans.csv", patches)
    calls = list(call_rows(work, scratch, targets))
    assert len(calls) == 5 * len(pairs)
    write(out / "calls.csv", calls)
    hits = []
    counts = Counter()
    for r in read(ROOT / "variable-census/paths.csv"):
        key = r["issue"]
        assert r["method"] in targets[key]
        counts[key, r["method"], r["view"], r["mode"]] += 1
        pin = pairs[key]
        path = METHOD.fullmatch(r["method"])[1]
        diff = change(work / WAVE / (pin["repo"] + ".git"), pin["parent"], pin["fix"], path)
        hits.append({k: "" if v is None else v for k, v in measure(r, diff).items()})
    assert counts == Counter((k, name, v, m) for k in pairs for name in targets[k]
                             for v in ("prior", "all") for m in ("receiver", "values"))
    write(out / "locations.csv", hits)


if __name__ == "__main__":
    assert __debug__
    main(*map(Path, sys.argv[1:]))
