"""Verify every available full stream and explicitly inventory every missing one."""
import gzip
import hashlib
import json
from pathlib import Path
from atlas.ninth import dest, wave, write_csv
from atlas.ninth_graph import by_key, observations
from atlas.variable_census import reconcile

OUT=Path("whole/results/twentysecond")


def audit(pin,view):
    key=pin["issue"]
    row=dict(issue=key,repo=pin["repo"],view=view,parent=pin["parent"],
             paths=pin["regular_java"],manifest=pin["java_manifest_sha256"])
    folder=dest/("graphs-"+view)
    info=folder/(key+".all.json")
    path=folder/(key+".all.tsv.gz")
    columns="methods nodes edges boundMethods sourceInvocations siteSource siteOther siteUncertain unvisitedSites syntax diagnostics digest roots_sha256 sha256 version".split()
    if not info.exists():
        return dict(**row,complete=0,**{name:"" for name in columns})
    m=json.loads(info.read_bytes())
    assert all(m[k]==pin[k] for k in ("issue","repo","parent","tree"))
    assert m["manifest"]==row["manifest"] and m["parsed"]==int(row["paths"])
    obs=observations(key,view)
    assert m["roots_sha256"]==hashlib.sha256(json.dumps(obs,sort_keys=True).encode()).hexdigest()
    assert [len(obs[k]) for k in ("anchors","stack","lines")]==[m[k] for k in ("anchors","stack","lines")]
    assert m["edges"]==sum(v for k,v in m.items() if k.startswith("edge_"))
    assert m["sourceInvocations"]==sum(m.get(k,0) for k in ("siteSource","siteOther","siteUncertain","unvisitedSites"))
    reconcile(m)
    with path.open("rb") as f:
        assert hashlib.file_digest(f,"sha256").hexdigest()==m["sha256"]
    n=0
    with gzip.open(path,"rb") as f:
        for line in f:
            if line.startswith(b"R\t"):
                n+=1
                assert int(line.split(b"\t",2)[1])==n
        assert line==b"D\t"+m["digest"].encode()+b"\n" and n==m["methods"]
    return dict(**row,complete=1,**{name:m.get(name,0) for name in columns})


def checkpoint(name):
    assert __debug__ and wave=="twentysecond"
    pins=by_key(wave+"-census")
    rows=[]
    for pin in pins.values():
        a,b=[audit(pin,v) for v in ("prior","all")]
        if a["complete"] and b["complete"]:
            assert all(a[k]==b[k] for k in a if k not in ("view","sha256","roots_sha256")),pin["issue"]
        rows.extend((a,b))
    assert len(rows)==20
    write_csv(OUT/(name+".csv"),rows)
    full=[r for r in rows if r["complete"]]
    print("verified",len(full),"of",len(rows),sum(int(r["paths"]) for r in full),sum(r["methods"] for r in full))


if __name__=="__main__":
    import sys
    checkpoint(sys.argv[2])
