"""Reconcile both locked cohorts against cached Git and issue metadata."""
import csv
import hashlib
import json
import os
import posixpath
import subprocess
from pathlib import Path
from atlas.ninth import descriptions, wave, cache, write_csv
from atlas.ninth_graph import by_key, sources
from atlas.sixteenth_sources import record

OUT=Path("whole/results/nineteenth")


def verify():
    assert wave=="nineteenth" and __debug__
    pins=by_key(wave+"-census")
    assert pins.keys()==descriptions().keys() and len(pins)==70
    names=json.loads(Path("nineteenth.json").read_text())
    registered={r["prefix"]:r for r in csv.DictReader(open("results/nineteenth-cohort.csv"))}
    get=Path(os.environ["N"])/"get"
    mirrors=[]
    for p in os.environ["PREF"].split():
        repo,head=names[p]
        assert (get/("pages-"+p)).read_text().strip()==",".join(registered[p].values())
        assert (get/("pin-"+p)).read_text().split()==[p,repo,head]
        q,r,t,c,n=(get/("history-"+p)).read_text().strip().split(",")
        assert (p,repo,head)==(q,r,t) and int(c)>0 and int(n)>0
        mirrors.append(dict(**registered[p],repo=repo,head=head,commits=c,trees=n))
    assert len(mirrors)==16
    write_csv(OUT/"mirrors.csv",mirrors)
    links={(r["issue"],r["path"]):r for r in csv.DictReader(open("results/nineteenth-linked.csv"))}
    rows,proof=[],[]
    for k,pin in pins.items():
        repo=cache/(pin["repo"]+".git")
        def git(*args):
            return subprocess.check_output(["git","-C",repo,*args])
        tree={}
        for item in git("ls-tree","-rz","--full-tree",pin["tree"]).split(b"\0"):
            if not item:continue
            h,path=item.decode().split("\t",1)
            assert path not in tree
            tree[path]=h.split()
        assert len(tree)==int(pin["entries"])
        assert sum(a[0]=="120000" for a in tree.values())==int(pin["links"])
        assert sum(a[0]=="160000" for a in tree.values())==int(pin["submodules"])
        assert sum(a[0]=="120000" and name.endswith(".java") for name,a in tree.items())==int(pin["nonregular_java"])
        for path,(mode,kind,oid) in tree.items():
            if mode not in ("120000","160000"):continue
            meta=links.pop((k,path))
            assert mode==meta["mode"] and oid==meta["object"]
            if mode=="160000":
                assert kind=="commit" and meta["regular_java"]=="0"
            if mode=="120000" and path.endswith(".java"):
                assert k.startswith("TRAFODION-") and path.endswith("/TrafConfiguration.java")
                # Git link blobs are metadata. Resolve the path lexically, without dereferencing it.
                data=git("cat-file","blob",oid)
                assert hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==oid
                target=posixpath.normpath(posixpath.join(posixpath.dirname(path),data.decode()))
                assert target==meta["target"] and tree[target][0] in ("100644","100755")
                assert tree[target][1:]==["blob",meta["target_id"]]
                proof.append(dict(issue=k,link_object=oid,target_id=meta["target_id"],target_mode=tree[target][0]))
        rows.append(record(pin,sources(pin)))
    assert not links and len(proof)==7
    assert sum(r["paths"] for r in rows[:65])==119201 and sum(r["paths"] for r in rows[65:])==21168
    assert all(r["issue"].startswith("CAUSEWAY-")==bool(i>=65) for i,r in enumerate(rows))
    write_csv(OUT/"source-content.csv",rows)
    write_csv(OUT/"link-proof.csv",proof)
    print("SOURCES_OK",len(rows),sum(r["paths"] for r in rows),sum(r["bytes"] for r in rows))


if __name__=="__main__":
    verify()
