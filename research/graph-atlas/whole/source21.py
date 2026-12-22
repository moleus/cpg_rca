"""Attest the 178 complete snapshots and the reports, independent of changed methods."""
import csv
import json
import os
import subprocess
from pathlib import Path
from atlas.ninth import descriptions, wave, cache, write_csv
from atlas.ninth_graph import by_key, sources
from atlas.sixteenth_sources import record

OUT=Path("whole/results/twentyfirst")


def verify():
    assert wave=="twentyfirst" and __debug__
    assert os.environ["GIT_NO_LAZY_FETCH"]==os.environ["GIT_NO_REPLACE_OBJECTS"]=="1"
    pins=by_key(wave+"-census")
    inv=by_key(wave+"-inventory")
    assert pins.keys()==descriptions().keys()==inv.keys() and len(pins)==178
    names=json.loads(Path("twentyfirst.json").read_text())
    registered={r["prefix"]:r for r in csv.DictReader(open("results/twentyfirst-cohort.csv"))}
    get=Path(os.environ["U"])
    mirrors=[]
    for p in sorted({k.split("-")[0] for k in pins}):
        repo,head=names[p]
        assert (get/"pages"/p).read_text().strip()==",".join(registered[p].values())
        assert (get/"pins"/p).read_text().split()==[p,repo,head]
        cmd=["git","-C",cache/(repo+".git")]
        assert subprocess.check_output(cmd+["rev-parse","--is-shallow-repository"]).strip()==b"false"
        subprocess.run(cmd+["cat-file","-e",head+"^{commit}"],check=True)
        for k,r in pins.items():
            if k.startswith(p+"-"):
                assert r["repo"]==repo
                subprocess.run(cmd+["merge-base","--is-ancestor",r["parent"],head],check=True)
        mirrors.append(dict(**registered[p],repo=repo,head=head))
    assert len(mirrors)==31
    write_csv(OUT/"mirrors.csv",mirrors)
    rows=[]
    for k,pin in pins.items():
        i=inv[k]
        assert all(i[c]==pin[c] for c in ("parent","repo","links","submodules","entries"))
        assert i["manifest"]==pin["java_manifest_sha256"] and i["java"]==pin["regular_java"]
        assert pin["nonregular_java"]=="0" and int(pin["submodules"])==2*(k=="MBUILDCACHE-15")
        rows.append(record(pin,sources(pin)))
    assert sum(r["paths"] for r in rows)==92450
    assert sum(int(r["entries"]) for r in pins.values())==203367
    assert sum(int(r["links"]) for r in pins.values())==0
    write_csv(OUT/"source-content.csv",rows)
    print("SOURCES_OK",len(rows),sum(r["paths"] for r in rows),sum(r["bytes"] for r in rows))


if __name__=="__main__":
    verify()
