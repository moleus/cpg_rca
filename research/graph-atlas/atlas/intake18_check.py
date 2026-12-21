"""Reconcile raw graph inputs, exclusion masks and scope counts before predicting."""
import csv
import gzip
import hashlib
import json
import sys
from pathlib import Path

from .eighteenth_policy import SEPARATE, RELATED, family
from .ninth import dest, pairs, wave, write_csv
from .ninth_graph import by_key, observations
from .ninth_score import read_inputs
from .variable_inputs import artifact

ROOT=Path("whole/results/eighteenth")


def indexed(path):
    with path.open() as f:
        rows=list(csv.DictReader(f))
    out={r["issue"]:r for r in rows}
    assert len(out)==len(rows)==35 and out.keys()==pairs.keys()
    return out


def graphs():
    pins=by_key(wave+"-census")
    checked=indexed(ROOT/"source-content.csv")
    streams=[]
    for key,pin in pins.items():
        ref=checked[key]
        assert pin["java_manifest_sha256"]==ref["manifest"]
        assert pin["regular_java"]==ref["paths"]
        both=[]
        for view in ("prior","all"):
            base=dest/("graphs-"+view)
            item=json.loads((base/(key+".all.json")).read_bytes())
            item["view"]=view
            assert item["parsed"]==int(ref["paths"])
            assert all(item[c]==ref[c] for c in ("issue","repo","parent","tree","manifest"))
            obs=observations(key,view)
            assert item["roots_sha256"]==hashlib.sha256(json.dumps(obs,sort_keys=True).encode()).hexdigest()
            path=base/(key+".all.tsv.gz")
            with path.open("rb") as f:
                assert hashlib.file_digest(f,"sha256").hexdigest()==item["sha256"]
            with gzip.open(path,"rb") as f:
                for last in f:
                    pass
                assert last==b"D\t"+item["digest"].encode()+b"\n"
            assert item["edges"]==sum(n for k,n in item.items() if k.startswith("edge_"))
            assert item["sourceInvocations"]==sum(item.get(c,0) for c in
                ("siteSource","siteOther","siteUncertain","unvisitedSites"))
            both.append(item)
            streams.append({k:item[k] for k in ("issue","repo","view","parent","manifest","parsed",
                "methods","nodes","edges","digest","sha256","roots_sha256","version")})
        a,b=both
        for c in ("methods","digest","nodes","edges","version","methodEdges","sourceInvocations",
                  "siteSource","siteOther","siteUncertain","unvisitedSites","parsed","diagnostics",
                  "boundMethods","boundAccess","unboundAccess"):
            assert a.get(c)==b.get(c),(key,c)
        assert all(a.get(c)==b.get(c) for c in a.keys()|b.keys() if c.startswith("var"))
    assert len(streams)==70 and sum(r["parsed"] for r in streams)==119416
    write_csv(dest/"streams.csv",streams)
    print("verified",len(streams),"streams",sum(r["methods"] for r in streams)//2,"declarations per view")


def eligibility():
    rows=indexed(dest/"eligibility.csv")
    roots=indexed(dest/"root-counts.csv")
    overlap=by_key(wave+"-overlap")
    flags=[]
    for k,r in rows.items():
        p=pairs[k]
        other=overlap[k]
        assert roots[k]["parent"]==p["parent"] and roots[k]["repo"]==p["repo"]==r["repo"]==other["repo"]
        data=artifact(p,"remote")
        carrier=artifact(p,"carriers")
        producer=artifact(p,"producer")
        obs=observations(k,"all")
        assert data["scope"]==r["scope"] and obs["anchors"]==data["all_logs"] and obs["stack"]==data["all_frames"]
        assert [len(obs[x]) for x in ("anchors","stack","lines")]==[int(roots[k][c]) for c in ("logger","stack","frames")]
        scores,targets=read_inputs(k,r)
        assert targets==set(data["gold"])
        best=max((scores[t] for t in targets if t in scores),default=None)
        assert int(r["initialized"])==(sum(v>=best for v in scores.values()) if best is not None else 0)
        strict=r["scope"]=="remote" and not any(producer["values"][t][0]>0 for t in targets & producer["values"].keys())
        frame=bool(targets.intersection(carrier["frames"]))
        hashes={hashlib.sha256(Path(t.rsplit(":",1)[0]).stem.encode()).hexdigest() for t in targets}
        known=carrier.get("stem_hashes") or [hashlib.sha256(x.encode()).hexdigest() for x in carrier.get("stems",[])]
        clean=not any(other[c] for c in ("raw","words","source"))
        within=any(other["within_"+c] for c in ("raw","words","source"))
        assert clean==(k!="TUSCANY-2498") and not within
        primary=clean and strict and not frame
        for name,value in dict(strict=strict,frame_gold=frame,strict6=strict and not frame,
                clean=clean,outside=not hashes.intersection(known),primary=primary,unique=primary and not within).items():
            assert int(r[name])==value,(k,name)
        flags.append(dict(issue=k,family=family(k),**{c:int(r[c]) for c in
            ("strict","frame_gold","strict6","clean","primary","unique","outside","gold","retrieved","initialized")}))
    write_csv(dest/"masks.csv",flags)
    projects=[]
    links={r["prefix"]:r for r in csv.DictReader(open("results/eighteenth-link.csv"))}
    assert links.keys()==SEPARATE|RELATED
    for prefix in sorted(links):
        subset=[r for r in flags if r["issue"].split("-")[0]==prefix]
        assert len(subset)==int(links[prefix]["production_change"])
        projects.append(dict(**links[prefix],family="separate" if prefix in SEPARATE else "related",
            **{name:sum(r[name] for r in subset) for name in ("strict","strict6","clean","primary","unique")},
            outside=sum(r["primary"]*r["outside"] for r in subset),
            prior_hits=sum(r["primary"]*(0<r["initialized"]<=10) for r in subset)))
    write_csv(dest/"families.csv",projects)
    print("verified",len(flags),"masks",sum(r["primary"] for r in flags),"eligible")


if __name__=="__main__":
    assert __debug__ and wave=="eighteenth"
    {"graphs":graphs,"eligibility":eligibility}[sys.argv[2]]()
