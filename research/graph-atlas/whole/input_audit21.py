"""Public cross-checks using only input manifest metadata."""
from collections import Counter
import csv
from pathlib import Path
import re

BASE=Path("whole/results/twentyfirst")


def read(p):
    with p.open() as f:
        return list(csv.DictReader(f))


def main():
    assert __debug__
    inputs=read(BASE/"source-content.csv")
    census={r["issue"]:r for r in read(Path("results/twentyfirst-census.csv"))}
    assert len(inputs)==len(census)==178
    assert {r["issue"] for r in inputs}==census.keys()
    totals=Counter()
    for r in inputs:
        pin=census[r["issue"]]
        for col in ("repo","parent","tree"):
            assert r[col]==pin[col]
        assert pin["regular_java"]==r["paths"] and r["manifest"]==pin["java_manifest_sha256"]
        assert re.fullmatch("[0-9a-f]{64}",r["path_content_sha256"])
        assert int(pin["links"])==int(pin["nonregular_java"])==0
        totals.update(entries=int(pin["entries"]),paths=int(r["paths"]),size=int(r["bytes"]),links=int(pin["submodules"]))
    mirrors=read(BASE/"mirrors.csv")
    cohort={r["prefix"]:r for r in read(Path("results/twentyfirst-cohort.csv"))}
    assert len({r["repo"] for r in inputs})==len(mirrors)==31
    assert {r["repo"] for r in inputs}=={r["repo"] for r in mirrors}
    assert {k.split("-")[0] for k in census}=={r["prefix"] for r in mirrors}
    for r in mirrors:
        assert all(r[k]==v for k,v in cohort[r["prefix"]].items())
    assert (totals["entries"],totals["paths"],totals["links"])==(203367,92450,2)
    child=read(BASE/"nested-blobs.csv")
    expected=read(Path("results/twentyfirst-modules.csv"))
    assert len(child)==len(expected)==2
    for r,p in zip(child,expected,strict=True):
        assert all(r[k]==p[k] for k in ("host","issue","path","parent"))
        assert r["occurrences"]==p["regular_java"]
        assert int(r["bytes"])>0 and re.fullmatch("[0-9a-f]{64}",r["sha256"])
    print("verified",len(inputs),len(mirrors),dict(totals),"nested Java",sum(int(r["occurrences"]) for r in child))


if __name__=="__main__":
    main()
