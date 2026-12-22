"""Measure observability of direct labels after the registered comparison."""
from collections import defaultdict
import gzip
import hashlib
import json
import lzma
import struct
import sys
import numpy as np
from atlas.ninth import dest, write_csv
from whole.evaluate20 import paired, indexed, read
from whole.observation20 import DIR, OUT, check, NAMES

COMPARISONS=(("both","log"),("both","stack_only"),("both","error"),("both","error_stack"),
             ("log","error"),("log","first_line"),("log","last_line"),
             ("both","first_line_stack"),("both","last_line_stack"),
             ("log","bracket"),("both","bracket_stack"),("error","error_stack"))


def summarize(jobs):
    effects=[]
    groups={"all":jobs,"audited":[q for q in jobs if q["audited"]],"primary":[q for q in jobs if q["panel"]],
            "with_error":[q for q in jobs if q["errors"]],"multiple":[q for q in jobs if q["lines"]>1],
            "labeled":[q for q in jobs if q["gold"]],"without_netbeans":[q for q in jobs if q["repo"]!="netbeans"]}
    for group,rows in groups.items():
        for left,right in COMPARISONS:
            for endpoint in ("path","root"):
                effect=paired(rows,left+"_"+endpoint,right+"_"+endpoint)
                if endpoint=="root":
                    # Nested sets cannot support a symmetric null of gains and losses.
                    effect["p_project"]=""
                effects.append(dict(group=group,base_view=left,other_view=right,endpoint=endpoint,**effect))
    return effects


def reference(k,g):
    # The previously measured all-frame traversal is sparse in Z records.
    depth=np.full(int(g["methods"]),-1,dtype="i1")
    path=dest/"graphs-all"/(k+".all.tsv.gz")
    with path.open("rb") as f:
        assert hashlib.file_digest(f,"sha256").hexdigest()==g["sha256"]
    col=None
    last=0
    with gzip.open(path,"rb") as f:
        for line in f:
            if not line.startswith(b"Z\t"):
                continue
            data=line.rstrip(b"\n").split(b"\t")
            i=int(data[1])
            if i==0:
                assert col is None
                col=data.index(b"stack_only")
            else:
                assert last<i<=len(depth)
                last=i
                depth[i-1]=int(data[col])
    assert col and line==b"D\t"+g["digest"].encode()+b"\n"
    assert np.all((depth==-1)|((depth>0)&(depth<=24)))
    return int(g["extra_stack_only_roots"]),depth


def export():
    assert __debug__ and (dest/"replay.commit").read_text().strip()==sys.argv[2]
    cases=indexed(DIR/"evaluation/cases.csv")
    graph=indexed(DIR/"graphs.csv",("issue","view"))
    lines=indexed(DIR/"line-quality.csv")
    edits=defaultdict(list)
    for r in read(DIR/"evaluation/edits.csv"):
        edits[r["issue"]].append(r)
    jobs=[]
    direct=[]
    proof=[]
    parts=[]
    assert len(cases)==len(lines)==39
    for k,c in cases.items():
        g=graph[k,"all"]
        meta=json.loads((dest/"graphs-all"/(k+".all.json")).read_bytes())
        assert meta["sha256"]==g["sha256"] and meta["digest"]==g["digest"]
        raw=gzip.decompress((OUT/(k+".gz")).read_bytes())
        groups=check(k,raw,meta)
        seeds,stack=reference(k,g)
        groups["stack_only"]=(seeds,stack)
        raw+=struct.pack(">I",seeds)+stack.tobytes()
        parts.append(raw)
        q=dict(issue=k,repo=c["repo"],audited=int(c["audited"]),panel=int(c["panel"]),gold=int(c["gold"]),
               lines=int(lines[k]["lines"]),errors=int(lines[k]["errors"]))
        assert len(edits[k])==q["gold"]
        idx=np.array([int(t["id"])-1 for t in edits[k]],dtype=np.int64)
        assert np.all((idx>=0)&(idx<int(g["methods"])))
        for item,i in zip(edits[k],idx,strict=True):
            actual={name:int(groups[name][1][i]) for name in groups}
            assert actual["stack_only"]==int(item["stack_only"])
            d=int(item["deep_receiver"])
            assert actual["both"]==(d if d<=24 else -1)
            direct.append(dict(issue=k,id=i+1,**actual))
        for name,(seeds,depth) in groups.items():
            n=int((depth[idx]>0).sum())
            q.update({name+"_seeds":seeds,name+"_root":int(seeds>0),
                      name+"_reachable":int((depth>0).sum()),name+"_labels":n,name+"_path":int(n>0)})
        for name in ("path","root"):
            assert q["both_"+name]==int(c["full_"+name])
            assert q["stack_only_"+name]==int(c["stack_only_"+name])
        for a,b in (("log","both"),("log","bracket"),("both","bracket_stack"),("error","log"),
                    ("error_stack","both"),("first_line","log"),("last_line","log")):
            assert q[a+"_seeds"]<=q[b+"_seeds"]
        if not int(lines[k]["added_bracket"]):
            assert all(np.array_equal(groups[a][1],groups[b][1]) for a,b in (("log","bracket"),("both","bracket_stack")))
        if not q["errors"]:
            assert np.array_equal(groups["error_stack"][1],stack)
            assert not q["error_seeds"] and q["error_stack_path"]==int(c["stack_only_path"])
        if q["lines"]==1:
            assert np.array_equal(groups["first_line"][1],groups["log"][1])
            assert np.array_equal(groups["last_line"][1],groups["log"][1])
        jobs.append(q)
        proof.append(dict(issue=k,repo=c["repo"],paths=g["parsed"],methods=g["methods"],original=g["sha256"],
                          variants=len(groups),depths=hashlib.sha256(raw).hexdigest()))
    assert len(direct)==111
    folder=DIR/"context"
    folder.mkdir(exist_ok=True)
    for name,data in (("cases",jobs),("edits",direct),("effects",summarize(jobs)),("checks",proof)):
        write_csv(folder/(name+".csv"),data)
    with lzma.open(folder/"depths.xz","wb",preset=3) as out:
        for record,raw in zip(proof,parts,strict=True):
            assert hashlib.sha256(raw).hexdigest()==record["depths"]
            out.write(raw)
    print("verified",len(jobs),len(direct),len(NAMES),"and original stack")


if __name__=="__main__":
    export()
