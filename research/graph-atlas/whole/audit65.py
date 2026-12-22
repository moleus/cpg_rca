"""Reconcile both views against the complete #60 orders. Publish numeric paths only."""
from collections import defaultdict
import base64
import gzip
import json
import os
from pathlib import Path
import sys
import numpy as np

from whole import anchors60 as a
from whole.witness65 import BASE, CASES, LAB, sha
from whole.fit_audit import indexed, table, save

KINDS=("local","parameter","instance","static")
COLUMNS=("production","role","values","ordinary","line","method")
ALIAS=dict(production="production",role="role",values="deep_values",ordinary="deep_receiver",
           line="raw_exact",method="raw_methods")


def ranks():
    for wave,src in (("twentyfirst",Path(os.environ["M21"])),("twentieth",Path(os.environ["M20"])),("ninth",LAB)):
        if wave=="ninth":
            from atlas import state_replay as st
            inv={r["issue"]:r for r in table(st.SRC/"inventory.csv") if r["issue"] in CASES and r["wave"]==wave}
            stream=st.history(LAB,wave,inv)
        else:
            stream=a.stream(wave,src)
        for k,rows,order,d,base in stream:
            if k not in CASES:
                continue
            assert CASES[k]==wave
            proof=indexed(table(BASE/(wave+"-proofs.csv")))[k]
            attrs=a.extract(rows,d)
            assert a.prev.digest(d)==proof["depths"] and a.prev.digest(attrs)==proof["attributes"]
            assert order==proof["order"] and len(rows)==int(proof["pool"])
            orders,masks=a.predict(base["distant"],d,attrs)
            assert all(a.prev.digest(v)==proof[key] for key,v in orders.items())
            expected=indexed(table(BASE/(wave+"-reports.csv")))[k]
            assert all(int(v.sum())==int(expected[key+"N"]) for key,v in masks.items())
            edits={int(r["id"]):r for r in table(BASE/(wave+"-edits.csv")) if r["issue"]==k}
            assert len(edits)==int(expected["labels"])
            for i,r in edits.items():
                assert all(int(v[i-1])==int(r[key]) for key,v in orders.items())
                assert int(r["selected"])==int(masks["bridge"][i-1])
            yield k,rows,d,attrs,orders,masks,edits


def reconcile(issue,view,rows,data):
    n=int(data["graph"][0]["methods"])
    assert len(data["depth"])==n
    for j,key in enumerate(COLUMNS):
        field=ALIAS[key]
        col=a.HEADER.index(field if not j else view+"_"+field)
        for i,r in enumerate(data["depth"]):
            assert int(r["id"])==i+1
            v=int(r[key])
            if key in ("line","method") and v>24:
                v=-1
            assert v==int(rows[i][col]),(issue,view,key,i+1,v,rows[i][col])
    for r in data["coord"]:
        if int(r["matches"])!=1:
            continue
        m=r["method"]
        same=[v for v in data["seed"] if v["method"]==m]
        r["exact"]=sum(v["exact"]=="1" and v["line"]==r["line"] for v in same)
        r["broad"]=sum(v["broad"]=="1" for v in same)
    for r in data["coord"]:
        r.setdefault("exact","")
        r.setdefault("broad","")
    for r in data["seed"]:
        r["production"]=data["depth"][int(r["method"])-1]["production"]


def witnesses(data):
    seeds={r["node"]:r for r in data["seed"]}
    grouped=defaultdict(list)
    for r in data["edge"]:
        grouped[r["mode"],r["target"]].append({k:v for k,v in r.items() if k not in ("target","mode")})
    paths={}
    routes={}
    for r in data["route"]:
        mode,target=r["mode"],r["target"]
        key=mode,target
        assert key not in routes
        rows=grouped.pop(key,[])
        length=int(r["distance"])
        assert (not rows and length==-1) or (length>0 and length+1==len(rows))
        if not rows:
            routes[key]={**r,"path":""}
            continue
        start=rows[0]
        seed=seeds[start["node"]]
        assert rows[-1]["method"]==target and start["rel"]=="root"
        if mode.endswith("_filtered"):
            assert not int(r["flags"])&4
        if "_values_" in mode:
            assert all(x["rel"] not in ("receiver","unresolvedReceiver") for x in rows)
        if "Prod" in mode:
            assert start["production"]=="1"
        if "ProdWalk" in mode:
            assert all(x["production"]=="1" for x in rows)
        if mode.startswith("line"):
            assert seed["log"]=="1" or seed["exact"]=="1"
        if mode.startswith("method"):
            assert seed["log"]=="1" or seed["broad"]=="1"
        cross=0
        active=None
        for j,x in enumerate(rows):
            assert int(x["step"])==j
            x["return_site"]=""
            if x["rel"]=="return":
                active=x["site"]
                assert active==rows[j-1]["node"]
            if x["rel"]=="argument" and active is not None:
                x["return_site"]=active
                assert active!=x["site"] and int(x["site"])>0
                cross+=1
                active=None
            if x["rel"] in ("store","load"):
                active=None
            if x["rel"]=="store":
                assert x["decl"]==rows[j-1]["node"]
            if x["rel"]=="load":
                assert rows[j-1]["decl"]==x["node"]
        bits=int(r["flags"])
        assert bool(bits&4)==bool(cross)
        assert bool(bits&8)==(len({x["node"] for x in rows})!=len(rows))
        code=sha(json.dumps(rows,sort_keys=True).encode())
        if code not in paths:
            paths[code]=rows
        assert paths[code]==rows
        routes[key]={**r,"path":code}
    assert not grouped
    summary=[]
    for code,rows in paths.items():
        first=rows[0]
        bindings={kind:({x["decl"] for x in rows if x["kind"]==kind} |
                        {x["node"] for x in rows if x["op"]==kind}) for kind in KINDS}
        summary.append(dict(path=code,root=first["node"],method=first["method"],line=first["line"],
                    op=first["op"],production=first["production"],distance=len(rows)-1,
                    target=rows[-1]["method"],end_line=rows[-1]["line"],
                    nonprod_nodes=sum(x["production"]=="0" for x in rows),
                    cross=sum(bool(x["return_site"]) for x in rows),
                    ordinary_nodes=sum(int(x["ordinary"])>=0 for x in rows),
                    unbound=sum(x["op"] in ("read","write") and x["decl"]=="0" for x in rows),
                    **{k:len(v) for k,v in bindings.items()}))
    return list(routes.values()),summary,[dict(path=k,**r) for k,v in paths.items() for r in v]


def assess(view,data,edits,depth,attrs):
    distance={(int(r["target"]),r["mode"]):int(r["distance"]) for r in data["route"]}
    def get(i,name,channel="receiver",filter="plain"):
        return distance[i,name+"_"+channel+"_"+filter]
    ordinary=attrs[2]
    for i,r in sorted(edits.items()):
        row=data["depth"][i-1]
        assert get(i,"ordinary")==int(row["ordinary"])
        assert get(i,"ordinary","values")==int(row["values"])
        for name in ("line","method"):
            assert get(i,name)==int(row[name])
        if view!="all":
            continue
        assert get(i,"ordinary")==int(r["data"])==int(ordinary[i-1])
        cap=lambda j:j if j<=24 else -1
        assert cap(get(i,"line"))==int(r["line"]) and cap(get(i,"method"))==int(r["method"])
        result=dict(target=i,mixed=int(depth[0,i-1]),role=row["role"],production=row["production"],
                    ordinary=get(i,"ordinary"),selected=r["selected"],base=r["distant"],
                    exact_rank=r["exact"],broad_rank=r["broad"],bridge_rank=r["bridge"])
        for name in ("line","method"):
            result.update({name+"_24":cap(get(i,name)),name:get(i,name),
                           name+"_filtered":get(i,name,filter="filtered"),
                           name+"_values":get(i,name,"values"),
                           name+"_prodSeed":get(i,name+"ProdSeed"),
                           name+"_prodWalk":get(i,name+"ProdWalk"),
                           name+"_prodFiltered":get(i,name+"ProdWalk",filter="filtered")})
        result["aligned"]=get(i,"aligned")
        yield result


def controls(issue,data,attrs,depth,orders,edits,dirs):
    """Change only the projected distances. Reuse the initial order and eligibility from #60."""
    fname=issue+".all.gz"
    raw=(dirs[0]/fname).read_bytes()
    assert raw==(dirs[1]/fname).read_bytes()
    other=json.loads(gzip.decompress(raw))
    rawprojections=other.pop("projection")
    assert other==data and len(rawprojections)==48
    arrays={r["mode"]:np.frombuffer(base64.b64decode(r["payload"],validate=True),">i4").astype("<i4")
            for r in rawprojections}
    assert len(arrays)==48 and all(v.shape==(depth.shape[1],) for v in arrays.values())
    for r in data["route"]:
        assert int(r["distance"])==arrays[r["mode"]][int(r["target"])-1]
    for w in data["walk"]:
        d=arrays[w["mode"]]
        assert int((d>0).sum())==int(w["methods"])
        assert int((d[attrs[0]==1]>0).sum())==int(w["production"])
        assert max(0,int(d.max()))==int(w["maximum"])
    assert np.array_equal(arrays["ordinary_receiver_plain"],attrs[2])
    ix=np.array(sorted(edits))-1
    for start in ("line","method","lineProdSeed","methodProdSeed","lineProdWalk","methodProdWalk","aligned"):
        for channel in ("receiver","values"):
            for filter in ("plain","filtered"):
                mode="_".join((start,channel,filter))
                vector=arrays[mode]
                for cap in (24,0):
                    alt=attrs.copy()
                    alt[3]=np.where(vector>cap,-1,vector) if cap else vector
                    p,m=a.predict(orders["distant"],depth,alt)
                    rank=p["exact"]
                    mask=m["exact"]
                    if cap and mode in ("line_receiver_plain","method_receiver_plain"):
                        assert np.array_equal(rank,orders["exact" if start=="line" else "broad"])
                    yield dict(mode=mode,cap=cap,reachable=int((alt[3]>0).sum()),promoted=int(mask.sum()),
                               selected_edits=int(mask[ix].sum()),best=int(rank[ix].min()),
                               top10=int(rank[ix].min()<=10),depths=a.prev.digest(alt[3]),
                               order=a.prev.digest(rank),ranks=" ".join(f"{i+1}={rank[i]}" for i in ix))


def main():
    first,second,output=map(Path,sys.argv[1:4])
    assert len(sys.argv)==6
    dirs=list(map(Path,sys.argv[4:]))
    result=defaultdict(list)
    found=set()
    for issue,rows,depth,attrs,orders,masks,edits in ranks():
        assert issue not in found
        found.add(issue)
        for view in ("all","prior"):
            fname=issue+"."+view+".gz"
            raw=(first/fname).read_bytes()
            assert raw==(second/fname).read_bytes()
            decoded=gzip.decompress(raw)
            data=json.loads(decoded)
            if view=="all":
                data["controls"]=list(controls(issue,data,attrs,depth,orders,edits,dirs))
            for label in ("seed","coord","edge"):
                data.setdefault(label,[])
            reconcile(issue,view,rows,data)
            data["graph"][0].update(receipt=sha(decoded))
            data["route"],data["path"],data["edge"]=witnesses(data)
            data["edits"]=list(assess(view,data,edits,depth,attrs))
            if view=="all":
                data["pool"]=[dict(pool=len(rows),mapped=depth.shape[1],**{k:int(v.sum()) for k,v in masks.items()})]
            for label,items in data.items():
                if label!="depth":
                    result[label].extend(dict(issue=issue,view=view,**row) for row in items)
            print(issue,view,len(data["seed"]),len(data["path"]),flush=True)
    assert found==CASES.keys() and len(result["edits"])==21
    assert sum(max(r["line_24"],r["method_24"])>0 for r in result["edits"])==8
    output.mkdir(exist_ok=True,parents=True)
    for label,items in sorted(result.items()):
        assert items
        save(output/(label+".csv"),items)


if __name__=="__main__":
    assert __debug__
    main()
