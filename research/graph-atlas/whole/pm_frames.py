"""Public ID-only proof of frame unions and paired reach on complete old streams."""
import csv
import gzip
import json
import os
import sys
from collections import Counter,defaultdict
from pathlib import Path

import numpy as np

from routes_seal import RESULTS, read, sha, batches, write, keyed

WAVES = ("fifteenth","sixteenth","seventeenth","eighteenth")
BASE = "values receiver wide log exact calls backcall bothcall".split()
EXTRA = "deep_values deep_receiver deep_bothcall stack_only first_frame first_log first_both raw_exact raw_methods prod_walk".split()
FIELDS = ["log_method","stack_method","active","expression"]+BASE+EXTRA
DEST = RESULTS/"pm-frames"


def work(w):
    return Path(os.environ[{"seventeenth":"W17","eighteenth":"W18"}.get(w,"OLDW")])


def decode(blob,ref,rows,old):
    if old:
        assert sha(blob)==ref["sha256"]
    n=int(ref["methods"])
    arr=np.full((n,len(FIELDS)),-1,dtype=np.int32)
    stats={}
    i=0
    z=set()
    files=set()
    raw=gzip.decompress(blob)
    assert raw.endswith(b"D\t"+ref["digest"].encode()+b"\n")
    for line in raw.splitlines():
        if line.startswith(b"F\t"):
            files.add(line.split(b"\t",2)[1])
        if line.startswith(b"S\t"):
            _,k,v=line.decode().split("\t")
            stats[k]=int(v)
        if line.startswith(b"R\t"):
            p=line.decode().split("\t")
            i+=1
            r=rows[i-1]
            assert str(i)==r[1]==p[1] and p[2]==r[2]
            role=int(p[9])
            arr[i-1,:4]=[role&1, (role&2)>>1, int(role>0), int(int(p[4])>0)]
            arr[i-1,4:12]=p[10::2]
        if line.startswith(b"Z\t"):
            _,j,*rest=line.decode().split("\t")
            if j=="0":
                assert rest==EXTRA
            else:
                assert j not in z
                z.add(j)
                arr[int(j)-1,12:]=rest
    assert n==i==stats["methods"] and len(files)==int(ref["parsed"])
    assert np.all(arr[:,:4]>=0)
    if old:
        for j,r in enumerate(rows[:i]):
            assert list(map(int,r[15:22]))==[int(arr[j,0]+2*arr[j,1]),*arr[j,[4,5,12,13,19,20]].tolist()]
    for key in ("methods","nodes","edges","methodEdges","syntax","diagnostics","invocations","boundAccess","boundMethods","logs","logMethods"):
        assert stats.get(key,0)==int(ref[key] or 0)
    return arr,stats,sha(raw)


def collect(s):
    receipts,bindings,graph_deltas=[],[],[]
    for w in WAVES:
        folder=work(w)/("prospective-"+w)
        refs={r["issue"]:r for r in read(RESULTS/w/"graphs.csv") if r["view"]=="all"}
        counts=keyed(RESULTS/w/"root-counts.csv")
        sites=defaultdict(list)
        with (s/(w+".tsv")).open() as f:
            for r in csv.DictReader(f,delimiter="\t"):
                sites[r["issue"]].append(r)
        for k,rows in batches(w,refs):
            ref=refs.pop(k)
            assert counts[k]["parent"]==ref["parent"]
            old=json.loads(gzip.decompress((folder/"roots"/(k+".gz")).read_bytes()))
            new=json.loads(gzip.decompress((s/(w+"-union")/(k+".gz")).read_bytes()))
            h=lambda d:sha(json.dumps(d,sort_keys=True).encode())
            assert h(old)==ref["roots_sha256"]
            stack=old["stack"].copy()
            assert len(stack)==int(counts[k]["stack"]) and len(old["anchors"])==int(counts[k]["logger"])
            found={}
            records=sites.pop(k,[])
            for r in records:
                m=rows[int(r["id"])-1]
                assert r["id"]==m[1] and m[2]==r["method"] and m[3]=="1"
                a,b=map(int,m[2].rsplit(":",1)[1].split()[0].split("-"))
                assert a<=int(r["line"])<=b
                found.setdefault(m[2],"/".join(r[x] for x in ("id","ordinal","kind","line")))
                if m[2] not in stack:
                    stack.append(m[2])
                    bindings.append(dict(wave=w,issue=k,**{x:r[x] for x in ("id","ordinal","kind","line")}))
            assert new==dict(old,stack=stack)
            before=(folder/"graphs-all"/(k+".all.tsv.gz")).read_bytes()
            a,sa,ha=decode(before,ref,rows,True)
            del before
            changed=old!=new
            assert changed==(h(old)!=h(new))
            if changed:
                data=(s/"augmented"/(k+".gz")).read_bytes()
                b,sb,hb=decode(data,ref,rows,False)
                del data
                assert (a[:,0]==b[:,0]).all() and (a[:,1]<=b[:,1]).all()
                assert np.array_equal(a[:,[3,7,17,19,20]],b[:,[3,7,17,19,20]])
                for j,t in enumerate(rows[:len(a)]):
                    if t[2] in stack[len(old["stack"]):]:
                        assert b[j,1]
            else:
                b,sb,hb=a,sa,ha
            order=sha("".join("\t".join(r[:3])+"\n" for r in rows).encode())
            info=dict(wave=w,issue=k,old=h(old),union=h(new),manifest=ref["manifest"],digest=ref["digest"],
                      methods=len(a),pool=len(rows),unmatched=len(rows)-len(a),order=order,
                      paths=ref["parsed"],nodes=ref["nodes"],edges=ref["edges"],original_stream=ha,
                      union_stream=hb,logger=len(old["anchors"]),stack=len(old["stack"]),lines=len(old["lines"]),
                      strict=len(found),added=len(stack)-len(old["stack"]),changed=int(changed),
                      frame_before=sa["frameMethods"],frame_after=sb["frameMethods"],
                      calls_before=sa["frameCalls"],calls_after=sb["frameCalls"],
                      exact_before=sa["exactFrameNodes"],exact_after=sb["exactFrameNodes"],
                      ids=" ".join(found.values()),sites=len(records),
                      sites_sha=sha("".join("\t".join(r.values())+"\n" for r in records).encode()))
            receipts.append(info)
            for key in sorted(sa.keys()|sb.keys()):
                if sa.get(key,0)!=sb.get(key,0):
                    graph_deltas.append(dict(issue=k,stat=key,before=sa.get(key,0),after=sb.get(key,0)))
            np.savez_compressed(s/"paired"/(k+".npz"),before=a,after=b)
        assert not refs and not sites
        print(w,len(receipts),flush=True)
    assert len(receipts)==234
    for name,rows in (("graphs",receipts),("added",bindings),("counters",graph_deltas)):
        write(DEST/(name+".csv"),rows)


if __name__=="__main__":
    assert __debug__
    s=Path(sys.argv[1])
    (s/"paired").mkdir(exist_ok=True)
    collect(s)
