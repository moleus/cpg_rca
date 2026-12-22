"""ID-only depths. Reads original archived all streams, never starts a compiler."""
import sys
import io
from pathlib import Path
from collections import defaultdict
from routes_extract import WAVES, OUT, RESULTS, read, sha, load, keyed, write


def verify(lab,work17):
    targets=read(RESULTS.parents[1]/"results/consistent-targets.csv")
    wanted=defaultdict(dict)
    for r in targets:
        assert r["id"] not in wanted[r["issue"]]
        wanted[r["issue"]][r["id"]]=r
    inventory=keyed(OUT/"inventory.csv")
    assert inventory.keys()==wanted.keys() and len(wanted)==238 and len(targets)==1051
    found={}
    for w in WAVES:
        keys={k for k,r in inventory.items() if r["wave"]==w}
        for g,raw in load(lab,work17,w,keys.copy()):
            k=g["issue"]
            keys.remove(k)
            ref=inventory[k]
            assert g["view"]=="all" and ref["stream"]==sha(raw)
            assert g["sha256"]==ref["compressed"] and raw.endswith(b"D\t"+ref["graph"].encode()+b"\n")
            assert g["digest"]==ref["graph"] and g["methods"]==ref["methods"]
            index=None
            n=last=0
            for line in io.BytesIO(raw):
                if line.startswith(b"R\t"):
                    n+=1
                    assert int(line.split(b"\t",2)[1])==n
                if not line.startswith(b"Z\t"):
                    continue
                _,i,rest=line.rstrip(b"\n").split(b"\t",2)
                if i==b"0":
                    assert index is None and not last
                    header=rest.decode().split("\t")
                    index=[header.index(c) for c in ("deep_bothcall","deep_receiver")]
                    continue
                assert last<int(i)<=int(g["methods"]) and index is not None
                last=int(i)
                i=i.decode()
                if i not in wanted[k]:
                    continue
                r=wanted[k].pop(i)
                vals=rest.split(b"\t")
                calls,receiver=[int(vals[j]) for j in index]
                assert r["wave"]==w and int(r["original"])==receiver and calls!=0 and calls>=-1
                found[k,i]=dict(wave=w,issue=k,id=i,deep_bothcall=calls,deep_receiver=receiver)
            assert index is not None and n==int(g["methods"])
            # Extra emits Z rows only for methods reached by >=1 of its walks.
            for i,r in wanted[k].items():
                assert 1<=int(i)<=n and r["wave"]==w and int(r["original"])==-1
                found[k,i]=dict(wave=w,issue=k,id=i,deep_bothcall=-1,deep_receiver=-1)
            del raw
        assert not keys
        print(w,len(found),flush=True)
    assert len(found)==1051
    write(RESULTS/"pm-transfer/depth.csv",[found[r["issue"],r["id"]] for r in targets])


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==3
    verify(Path(sys.argv[1]),Path(sys.argv[2]))
