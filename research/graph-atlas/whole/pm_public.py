"""Public-only cross-checks, independent rank decoder and attrition counts."""
import csv
import hashlib
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE=Path(__file__).resolve().parent/"results"
ARMS="base exact wide call data agreement max_exact max_wide max_call max_data max_agreement same repeated different".split()
MODELS=("registered","initialized")


def read(path):
    with path.open(newline="") as src:
        return list(csv.DictReader(src))


def by(rows,*keys):
    out={tuple(r[k] for k in keys):r for r in rows}
    assert len(out)==len(rows)
    return out


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def source_ids(ref,needed):
    # Only the public method inventories. Stream rather than loading complete waves.
    groups=defaultdict(set)
    for (k,),r in ref.items():
        groups[r["wave"]].add(k)
    for wave,keys in groups.items():
        order={k:hashlib.sha256() for k in keys}
        counters=Counter()
        with lzma.open(HERE/wave/"methods.tsv.xz","rt") as f:
            next(f)
            for raw in f:
                k,i,method,_=raw.split("\t",3)
                if k not in keys:
                    continue
                order[k].update(f"{k}\t{i}\t{method}\n".encode())
                if (k,i) in needed:
                    assert needed[k,i] is None
                    needed[k,i]=counters[k]
                counters[k]+=1
        for k in keys:
            assert ref[k,]["order"]==order[k].hexdigest() and int(ref[k,]["pool"])==counters[k]
    assert all(v is not None for v in needed.values())


def unpack(payload,n):
    # Independent inverse in candidate order.
    decoder=lzma.LZMADecompressor()
    raw=decoder.decompress(payload)
    assert decoder.eof and not decoder.unused_data
    values=np.frombuffer(raw,dtype="<i4").reshape(len(ARMS),n)
    base=values[0]
    inverse=np.empty(n,dtype=int)
    inverse[np.lexsort((np.arange(n),base))]=np.arange(n)
    yield base
    for row in values[1:]:
        yield (row.cumsum()[inverse]+base).astype("<i4")


def verify(panel):
    folder=HERE/("pm-"+panel)
    ev=folder/"evaluation"
    inventory=by(read(folder/"inventory.csv"),"issue")
    assert len(inventory)==(14 if panel=="dev" else 228)
    tables=by(read(folder/"scores.csv"),"issue","model","arm")
    channel=by(read(folder/"channels.csv"),"issue","channel")
    raw=read(ev/"edits.csv")
    edits=by(raw,"issue","model","id")
    signals=by(read(ev/"signals.csv"),"issue","id")
    ids={key:None for key in signals}
    source_ids(inventory,ids)
    groups=defaultdict(list)
    for r in edits.values():
        groups[r["issue"],r["model"]].append(r)
    assert len(edits)==2*len(ids)
    count=0
    with (folder/"ranks.xz").open("rb") as f:
        for (k,),r in inventory.items():
            n=int(r["pool"])
            for c in ("exact","wide","call"):
                a=channel.pop((k,c))
                assert int(a["nonzero"])+int(a["zero"])==int(a["owners"])==int(a["max_owners"])
                assert a["reached"]==a["max_reached"]
                assert 0<=float(a["residual"])<=1e-10
                assert abs(sum(float(a[j]) for j in ("saved","stopped","residual"))-int(int(a["seeds"])>0))<1e-8
            for m in MODELS:
                assert int(r[m+"_offset"])==f.tell()
                payload=f.read(int(r[m+"_bytes"]))
                assert digest(payload)==r[m+"_sha"]
                for arm,v in zip(ARMS,unpack(payload,n),strict=True):
                    row=tables.pop((k,m,arm))
                    assert digest(v.tobytes())==row["ranks"]
                    # At every occupied rank the number ranked at least as well equals that rank.
                    freq=np.bincount(v,minlength=n+1)
                    occupied=np.flatnonzero(freq)
                    assert np.array_equal(freq.cumsum()[occupied],occupied)
                    ahead,ties=int(row["ahead"]),int(row["tied"])
                    assert ahead<10<=ahead+ties and freq[ahead+ties]==ties
                    assert int((v<=10).sum())==int(row["top10"])
                    assert groups[k,m]
                    for item in groups[k,m]:
                        assert v[ids[k,item["id"]]]==int(item[arm])
                    count+=n
        assert not f.read(1) and not tables and not channel
    cases=read(ev/"cases.csv")
    rows=defaultdict(list)
    for r in cases:
        k,m=r["issue"],r["model"]
        part=[e for e in groups[k,m] if r["view"]=="all" or e["role"]==r["view"]]
        assert int(r["keys"])==len(part)
        assert all(int(r[a])==min((int(e[a]) for e in part),default=0) for a in ARMS)
        for group in categories(r,panel):
            rows[group,m].append(r)
    for row in read(ev/"summary.csv"):
        part=rows[row["group"],row["model"]]
        n=len(part)
        assert n==int(row["n"])
        old=np.array([int(r[row["reference"]]) for r in part])
        new=np.array([int(r[row["arm"]]) for r in part])
        a,b=(old>0)&(old<=10),(new>0)&(new<=10)
        assert int(row["wins"])==sum(b&~a) and int(row["losses"])==sum(a&~b)
        assert int(row["top1"])==sum(new==1) and int(row["top10"])==sum(b)
        rr=sum(1/x for x in new if 1<=x<=30)/n
        assert abs(rr-float(row["mrr30"]))<=5.01e-10
    print(panel,len(inventory),"reports",count,"ranks",len(ids),"edits checked",flush=True)
    return rows,signals


def categories(r,panel):
    if panel=="dev":
        return [r["wave"] if r["view"]=="all" else "behavior"]
    return ["transfer",r["wave"],"overlap" if r["overlap"]=="1" else "no_archive"]


def levels(s):
    eligible=bool(int(s["declared"]) and int(s["production"]) and not int(s["root_role"]))
    out=dict(declared=bool(int(s["declared"])),eligible=eligible)
    for c in ("exact","wide","call"):
        reach=bool(int(s[c+"_reached"]))
        positive=int(s[c+"_q"])>0
        assert (not positive or reach) and (float(s[c+"_strongest"])>0)==reach
        assert (eligible and positive)==bool(int(s[c+"_usable"]))
        out[c+"_reach"]=reach
        out[c+"_positive"]=positive
        out[c+"_usable"]=eligible and positive
    for level in ("reach","positive","usable"):
        out["data_"+level]=out["exact_"+level] or out["wide_"+level]
        out["agreement_"+level]=out["data_"+level] and out["call_"+level]
    assert all(out[c+"_usable"]==bool(int(s[c+"_usable"])) for c in ("data","agreement"))
    return out


def coverage(rows,signals):
    names=tuple(levels(next(iter(signals.values()))))
    index=defaultdict(list)
    for (k,i),r in signals.items():
        index[k].append(r)
    for (group,model),cases in rows.items():
        if model!="registered":
            continue
        selected=[[levels(s) for s in index[r["issue"]] if group!="behavior" or s["role"]=="behavior"] for r in cases]
        for unit in ("reports","edits"):
            items=selected if unit=="reports" else [[x] for part in selected for x in part]
            yield dict(group=group,unit=unit,n=len(items),
                **{name:sum(any(x[name] for x in part) for part in items) for name in names})


if __name__=="__main__":
    assert __debug__ and sys.argv[1] in ("dev","transfer")
    group=sys.argv[1]
    result=list(coverage(*verify(group)))
    path=HERE/("pm-"+group)/"evaluation/coverage.csv"
    if sys.argv[2:]==["--write"]:
        with path.open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(result[0]),lineterminator="\n")
            w.writeheader()
            w.writerows(result)
    assert read(path)==[{k:str(v) for k,v in r.items()} for r in result]
