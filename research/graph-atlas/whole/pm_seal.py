"""Freeze all ranks and method credit receipts without accessing fixes."""
import json
import lzma
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from atlas import nineteenth_policy
from path_mass import CHANNELS, rank, worst
from routes_seal import RESULTS, read, sha, batches, LINE, OUT, keyed, WAVES, BASES, write, record

DEV=("seventeenth","eighteenth")
ARMS=("base",*CHANNELS,"data","agreement",*("max_"+c for c in (*CHANNELS,"data","agreement")),
      "same","repeated","different")
FILES=("inventory","channels","events","counts","scores")


def writers(events,n):
    lines=defaultdict(set)
    counts={c:np.zeros(n,dtype=np.int64) for c in ("same","different")}
    excluded=0
    for e in events:
        kind=e["kind"]
        if kind not in counts:
            continue
        key=tuple(e[x] for x in ("reader","read_line","read_getter","write_getter","writer"))
        if not all(key):
            assert kind=="different"
            excluded+=1
            continue
        assert (key[2]==key[3])==(kind=="same") and e["write_line"]>0
        lines[key].add(e["write_line"])
        j=key[-1]-1
        counts[kind][j]=max(counts[kind][j],len(lines[key]))
    counts["repeated"]=np.where(counts["same"]>=2,counts["same"],0)
    return counts,excluded


def independent_worst(v):
    _,index,counts=np.unique(-v,return_inverse=True,return_counts=True)
    return counts.cumsum()[index]


def encode(ranks):
    # Both matrices in original candidate order, one row per arm. Store
    # differences from base and take first differences in stable base order.
    base=ranks[0]
    ix=np.argsort(base,kind="stable")
    delta=np.diff((ranks[1:]-base)[:,ix],axis=1,prepend=0)
    return lzma.compress(np.vstack((base,delta)).astype("<i4").tobytes(),preset=4)


def decode(blob,n):
    a=np.frombuffer(lzma.decompress(blob),dtype="<i4").reshape(len(ARMS),n)
    ix=np.argsort(a[0],kind="stable")
    full=a.copy()
    full[1:,ix]=np.cumsum(a[1:],axis=1)+a[0,ix]
    assert full.min()>0 and full.max()<=n
    return full


def seal(group,root,cache,dest):
    dev=group=="dev"
    waves=DEV if dev else WAVES[:-1]
    pool=keyed(RESULTS/"collection-origins/readers.csv" if dev else LINE/"sources.csv")
    known={(r["issue"],r["model"]):r["scores"] for r in read(OUT/"scores.csv") if r["arm"]=="base"}
    known.update({(r["issue"],r["model"]):r["scores"] for r in read(RESULTS/"eighteenth/predictions.csv")})
    data={name:[] for name in FILES}
    dest.mkdir(exist_ok=True,parents=True)
    with (dest/"ranks.xz").open("wb") as out:
        for w in waves:
            keys={k for k,r in pool.items() if r["wave"]==w}
            for k,rows in batches(w,keys):
                keys.remove(k)
                key=dict(wave=w,issue=k)
                node=root/"mass"/(k+".npz")
                meta,checks,counts,events,digest=json.loads(node.with_suffix(".json").read_bytes())
                n=len(rows)
                assert sha(node.read_bytes())==digest and meta["pool"]==n and meta["issue"]==k and meta["wave"]==w
                assert meta["order"]==sha("".join("\t".join(r[:3])+"\n" for r in rows).encode())
                eligible=np.array([r[1].isdigit() and r[3]=="1" and r[15]=="0" for r in rows])
                with np.load(node,allow_pickle=False) as f:
                    q={c:f[c] for c in CHANNELS}
                    mx={c:f["max_"+c] for c in CHANNELS}
                strongest={c:np.floor(v*1e10+0.5).astype("<i8") for c,v in mx.items()}
                for c in CHANNELS:
                    a=checks[c]
                    assert a["credit"]==sha(q[c].tobytes()) and a["strongest"]==sha(mx[c].tobytes())
                    assert np.all(q[c]+1>=strongest[c])
                    data["channels"].append(dict(**key,**a,eligible_reached=int(((mx[c]>0)&eligible).sum()),
                            eligible_positive=int(((q[c]>0)&eligible).sum()),max_positive=int(((strongest[c]>0)&eligible).sum())))
                wc,excluded=writers(events,n)
                for i,e in enumerate(events,1):
                    data["events"].append(dict(**key,ordinal=i,**e))
                data["counts"].append(dict(**key,**{x:counts.get(x,0) for x in
                    "reader writer readerUnresolved writerUnresolved same different unknown external".split()},excluded=excluded))
                for v in wc.values():
                    assert np.all(eligible[v>0])
                base_dir=root if w=="eighteenth" else cache/w
                with np.load(base_dir/(k+".npz"),allow_pickle=False) as f:
                    baseline={m:f[m] for m in BASES}
                assert np.array_equal(baseline["initialized"],[float(r[4] or 0.) for r in rows])
                for model,base in baseline.items():
                    assert sha(base.astype("<f8").tobytes())==known[k,model],(k,model)
                    scores=dict(base=base,**rank(base,eligible,q))
                    scores.update({"max_"+c:v for c,v in rank(base,eligible,strongest).items()})
                    scores.update({c:(n+1)*v-worst(base) for c,v in wc.items()})
                    if dev and model=="registered":
                        sparse={c:{int(i+1):int(q[c][i]) for i in np.flatnonzero(q[c])} for c in CHANNELS}
                        adapted=nineteenth_policy.apply([["",*r[1:]] for r in rows],base,sparse)
                        assert len(adapted)==5
                        for name,v in adapted.items():
                            ref=scores[name.removeprefix("mass_")]
                            assert np.array_equal(ref,v) and np.array_equal(worst(ref),independent_worst(v))
                    matrix=[]
                    for arm in ARMS:
                        v=scores[arm]
                        ranks=worst(v).astype("<i4")
                        assert np.array_equal(ranks,independent_worst(v))
                        matrix.append(ranks)
                        count=wc.get(arm)
                        num=int((count>0).sum()) if arm in wc else int((v>1/(10+worst(base))).sum()) if arm!="base" else 0
                        stamp=""
                        if dev and model=="initialized" and arm in ("base",*wc):
                            stamp=sha("".join(f"{r[1]}\t{0 if count is None else count[i]}\t{r[4] or '0'}\n"
                                              for i,r in enumerate(rows)).encode())
                        data["scores"].append(dict(**key,**record(model,arm,v,num),ranks=sha(ranks.tobytes()),
                            changed=int((ranks!=matrix[0]).sum()),top10=int((ranks<=10).sum()),writer_receipt=stamp,
                            maximum=int(count.max()) if count is not None else 0,
                            leaders=" ".join(map(str,np.flatnonzero(count==count.max())+1)) if count is not None and num else ""))
                    packed=encode(np.stack(matrix))
                    assert np.array_equal(decode(packed,n),matrix)
                    meta[model+"_offset"]=out.tell()
                    meta[model+"_bytes"]=len(packed)
                    meta[model+"_sha"]=sha(packed)
                    out.write(packed)
                data["inventory"].append(dict(**meta,eligible=int(eligible.sum()),adapter_arms=5 if dev else 0))
            assert not keys
            print(w,len(data["inventory"]),out.tell(),flush=True)
    assert len(data["inventory"])==(14 if dev else 228)
    for name,rows in data.items():
        write(dest/(name+".csv"),rows)


if __name__=="__main__":
    assert __debug__ and sys.argv[1] in ("dev","transfer")
    seal(sys.argv[1],Path(os.environ["PMROOT"]),Path(os.environ["OUTPUT"]),Path(sys.argv[2]))
