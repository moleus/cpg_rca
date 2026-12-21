"""Descriptive post-evaluation label audit. No ranking or edits to the target catalog."""
import csv
import gzip
import lzma
import subprocess
import sys
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

from atlas.target_paths import production_for
from fifteenth_lines import HUNK, METHOD, change, measure
from fifteenth_verify import BASE, keyed, read, write
from sixteenth_followup import classify, overlaps
from source import prod

WAVE = "seventeenth"
ROOT = BASE / WAVE


def spans(work, pairs, targets):
    keep = production_for(WAVE,prod)
    with lzma.open(ROOT/"methods.tsv.xz","rt") as f:
        rows = csv.DictReader(f,delimiter="\t")
        for key,group in groupby(rows,lambda r:r["issue"]):
            pin = pairs[key]
            directory = work/WAVE/(pin["repo"]+".git")
            raw = subprocess.check_output([
                "git","-C",directory,"diff","--no-renames","--diff-filter=M",
                "--name-only","-z",pin["parent"],pin["fix"]])
            paths = [p for p in raw.decode().split("\0") if keep(p)]
            assert len(paths) == int(pin["files"])
            by_file = {p:[] for p in paths}
            for r in group:
                label = r["method"]
                path = label.rsplit(":",1)[0]
                if path in by_file and not r["id"].startswith("u"):
                    m = METHOD.fullmatch(label)
                    assert m
                    by_file[path].append((label,int(m[2]),int(m[3])))
            hits,empty,missing = set(),0,0
            totals = Counter()
            for path,methods in by_file.items():
                diff = change(directory,pin["parent"],pin["fix"],path)
                empty += int(not methods)
                for h in HUNK.finditer(diff):
                    totals["hunks"] += 1
                    insertion = h[2] == b"0"
                    totals["insertion_only"] += insertion
                    labels = {m for m,a,b in methods if overlaps(h,a,b)}
                    hits.update(labels)
                    totals["hunks_in_span"] += bool(labels)
                    totals["hunks_in_key"] += bool(labels & targets[key])
                    totals["uncovered_insertions"] += insertion and not labels
                missing += int(not any(m in targets[key] for m,_,_ in methods))
            unmatched = hits-targets[key]
            yield dict(issue=key,repo=pin["repo"],files=len(paths),files_without_methods=empty,
                       files_without_edit_key=missing,**totals,edit_keys=len(targets[key]),
                       touched_spans=len(hits),span_only=len(unmatched),
                       bodyless=classify(directory,pin["parent"],unmatched),key_only=len(targets[key]-hits))
            change.cache_clear()


def main(work, out):
    pairs = keyed(BASE.parents[1]/"results/seventeenth-pairs.csv")
    flags = keyed(ROOT/"eligibility.csv")
    tested = keyed(ROOT/"evaluation/cases.csv")
    assert set(tested) == {k for k,r in flags.items() if int(r["primary"])}
    targets = defaultdict(set)
    with gzip.open(ROOT/"targets.tsv.gz","rt") as f:
        for r in csv.DictReader(f,delimiter="\t"):
            targets[r["issue"]].add(r["method"])
    out.mkdir(exist_ok=True,parents=True)
    records = list(spans(work,pairs,targets))
    assert len(records) == len(pairs) == 81 and {r["issue"] for r in records} == pairs.keys()
    assert all(r["edit_keys"] == int(flags[r["issue"]]["gold"]) for r in records)
    write(out/"spans.csv",records)
    hits,counts = [],Counter()
    for r in read(ROOT/"variable-census/paths.csv"):
        key = r["issue"]
        assert r["method"] in targets[key]
        counts[key,r["method"],r["view"],r["mode"]] += 1
        pin = pairs[key]
        path = METHOD.fullmatch(r["method"])[1]
        diff = change(work/WAVE/(pin["repo"]+".git"),pin["parent"],pin["fix"],path)
        hits.append({k:"" if v is None else v for k,v in measure(r,diff).items()})
    assert counts == Counter((k,m,v,mode) for k in pairs for m in targets[k]
                             for v in ("prior","all") for mode in ("receiver","values"))
    write(out/"locations.csv",hits)
    print("verified changed spans",len(records),"and path contacts",len(hits))


if __name__ == "__main__":
    assert __debug__
    main(*map(Path,sys.argv[1:]))
