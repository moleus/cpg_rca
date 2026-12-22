"""Reconcile candidate dependency declarations. Never label an artifact as proven."""
from hashlib import sha256
from pathlib import Path
import csv
import os
import re
import sys
from import_candidates41 import inputs,active,dependencies,potential,load,record,snapshots

DEST=Path(os.environ["SITES41"]).parent/"type-origin41"


def save(name,rows):
    p=DEST/(name+".csv")
    if not p.exists():
        with p.open("x") as f:
            w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    with p.open() as f:
        assert list(csv.DictReader(f))==[{k:str(v) for k,v in row.items()} for row in rows]


def compare(g,data,site):
    k=g["issue"]
    q=site["qualified"]
    hit=potential(data,site)
    assert hit["descriptors"]>0
    evidence=[]
    def add(path,idx,kind,token):
        oid,raw=data[path]
        line=raw.splitlines()[idx-1]
        assert token.encode() in line
        evidence.append(dict(issue=k,path=path,line=idx,role=kind,match=token,
                             blob=oid,sha256=sha256(raw).hexdigest(),line_sha256=sha256(line).hexdigest()))
    if k=="AXIS-2033":
        assert q.startswith("org.apache.commons.httpclient.")
        assert Path(site["path"]).name=="CommonsHTTPSender.java"
        cond=data["build.xml"][1].splitlines()[142]
        assert all(w in cond for w in (b"exclude",b"unless",b"CommonsHTTPSender.java"))
        add("build.xml",143,"exclusion_guard","commons-httpclient.present")
        add("xmls/targets.xml",111,"flag","commons-httpclient.present")
        add("xmls/targets.xml",112,"reference_class","org.apache.commons.httpclient.HttpConnection")
        add("xmls/properties.xml",50,"artifact_name","commons-httpclient-3.0-rc2.jar")
        return "ant_conditional","commons-httpclient",hit,evidence
    available={(path,group,name,index) for path,(oid,raw) in data.items() if active(path,site)
               for group,name,index in dependencies(path,raw)}
    if k=="HAWQ-1215":
        assert q=="org.apache.hadoop.hive.serde.serdeConstants"
        descriptor,group,artifact,ln="pxf/build.gradle","org.apache.hive","hive-serde",357
        add(descriptor,347,"project","pxf-hive")
    elif k in ("MYRIAD-135","MYRIAD-170"):
        assert q in ("org.apache.mesos.Protos.Value","org.apache.mesos.Protos.Status")
        descriptor,group,artifact,ln="build.gradle","org.apache.mesos","mesos",60 if k=="MYRIAD-135" else 78
    elif k=="SUBMARINE-444":
        assert q=="javax.ws.rs.core.Response"
        descriptor,group,artifact,ln="submarine-server/server-core/pom.xml","javax.ws.rs","javax.ws.rs-api",241
    else:
        assert k=="MYRIAD-140" and q=="javax.ws.rs.core.Response"
        assert not any(re.search(r'javax[.-]ws[.-]rs|jsr311|jersey|jax[.-]?rs|resteasy',raw.decode(errors="replace"),re.I)
                       for name,(oid,raw) in data.items() if name.endswith((".gradle",".gradle.kts")) and active(name,site))
        return "undetermined","",hit,[]
    assert (descriptor,group,artifact,ln) in available
    if descriptor.endswith(".gradle"):
        assert data[descriptor][1].splitlines()[ln-1].lstrip().startswith(b"compile")
    add(descriptor,ln,"dependency",artifact)
    return "descriptor_candidate",group+":"+artifact,hit,evidence


def main():
    assert __debug__ and os.environ["ATLAS_INTAKE"]=="twentieth"
    DEST.mkdir(exist_ok=True,parents=True)
    records,files=[],[]
    proof={}
    for g in snapshots():
        data=load(g)
        files.append(record(g,data))
        for site in inputs(g):
            kind,artifact,hit,details=compare(g,data,site)
            assert not any(hit[c+"_possible"] for c in ("language","schema","config"))
            for entry in details:
                proof[site["issue"],entry["path"],entry["line"]]=entry
            records.append(dict(**site,status=kind,candidate=artifact,
                  descriptors=hit["descriptors"],other_language=hit["language_same_name"],
                  generator=hit["schema_same_name"],configuration=hit["config_same_name"],
                  namespace_matches=sum(hit[k+"_possible"] for k in ("language","schema","config"))))
    assert len(records)==14 and len({(r["issue"],r["path"],r["start"]) for r in records})==14
    save("inventory",files)
    save("sites",records)
    save("evidence",[proof[k] for k in sorted(proof)])
    print("verified",len(files),len(records),len(proof))


if __name__=="__main__":
    main()
