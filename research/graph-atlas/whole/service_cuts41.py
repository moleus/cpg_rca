"""Short windows and lost multiplicities. Reuse the unchanged service benchmark."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
from whole.fit_audit import ROOT,table,save,sign

OUT=ROOT/"service-cuts41"
DURATIONS=(300,120,60,30,15,5)
MODES=("observed","distinct","absent_before")
CHANNELS=("literal","error_count","error_change","stack_change","volume_change","logs","all","scope","words")


def replay(root,proto):
    import duckdb
    from stack_marker import PINS
    for name,pin in {**PINS,"stress.py":"c5aa81b512b5f15fb81ec1b5dd36121397a31b87f3547132835b115a8bce460a"}.items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest()==pin
    sys.path.insert(0,str(root.resolve()))
    from stress import evidence
    from eval.rca_rank import SIGNALS,profiles,log_scores,rank_bounds,fuse
    from eval.rca_flow_projection import graph_scores
    assert hashlib.sha256(proto.read_bytes()).hexdigest()=="b1f2fa42c0a9305211bf51fba7d8b5832cd3defd7b8855c327ebd5b1f0f86884"
    rpc={}
    for line in proto.read_text().splitlines():
        if line.startswith("service "):
            service=line.split()[1].lower()
        match=re.match(r"\s*rpc\s+(\w+)",line)
        if match:
            name=match[1]
            rpc[name]=service,{w.lower() for w in re.findall("[A-Z][a-z]+",name)}
    db=duckdb.connect(config={"threads":1})
    times=dict(db.execute('SELECT "case", inject_time FROM read_parquet(?)',
                          [str(root/next(x for x in PINS if x.endswith(".parquet")))]).fetchall())
    cat=json.loads((root/"cat.json").read_text())
    rows=[]
    for entry in json.loads((root/"ob.json").read_text()):
        k=entry["case"]
        path=root/(k+".parquet")
        assert hashlib.sha256(path.read_bytes()).hexdigest()==entry["input_sha256"]
        t=times[k]
        for sec in DURATIONS:
            parts=db.execute("""SELECT timestamp>=?,container_name,coalesce(message,''),count(*)
                FROM read_parquet(?) WHERE timestamp>=? AND timestamp<? GROUP BY ALL ORDER BY ALL""",
                [t,str(path),t-sec,t+sec]).fetchall()
            for mode in MODES:
                windows=[[],[]]
                for post,s,m,n in parts:
                    if mode=="absent_before" and not post:
                        continue
                    windows[post].append((s,m,1 if mode=="distinct" else n))
                prof=profiles(*windows)
                raw=log_scores(prof)
                flat,scope,_=graph_scores(cat,*windows)
                if sec==300 and mode=="observed":
                    assert flat==entry["all_rpc"] and scope==entry["scoped_rpc"]
                    assert {a:{s:v for s,v in vs.items() if v>0} for a,vs in raw.items()}==entry["logs"]
                direct=[raw[a] for a in SIGNALS]
                words=evidence(*windows,rpc)
                literal=Counter()
                for s,m,n in windows[1]:
                    if re.search(r"\berror\b",m,re.I):
                        literal[s]+=n
                scores={**raw,"literal":literal,"logs":fuse(direct),"scope":fuse(direct+[scope]),
                        "all":fuse(direct+[flat]),"words":fuse(direct+[words])}
                ranks={a:(rank_bounds(scores[a],entry["label"]) or (0,0))[1] for a in CHANNELS}
                rows.append(dict(case=k,scenario=k.rsplit("_",1)[0],seconds=sec,mode=mode,
                                 before=sum(x["before"] for x in prof.values()),
                                 after=sum(x["after"] for x in prof.values()),
                                 containers=len(prof),literal_services=len(literal),
                                 literal_target=int(literal[entry["label"]]>0),
                                 target_stacks=prof.get(entry["label"],{}).get("stacks_after",0),
                                 stacks=sum(x["stacks_after"] for x in prof.values()),
                                 **ranks))
        print(k,flush=True)
    db.close()
    OUT.mkdir(exist_ok=True)
    save(OUT/"ranks.csv",rows)


def compare(part,left,right,base):
    diffs=[]
    by=Counter()
    for r in part:
        x=int(base[r["case"]][left])
        y=int(r[right])
        diff=int(y==1)-int(x==1)
        diffs.append(diff)
        by[r["scenario"]]+=diff
    return dict(gain=diffs.count(1),loss=diffs.count(-1),p_scenario=sign(by))


def summary():
    rows=table(OUT/"ranks.csv")
    orig={r["case"]:r for r in table(ROOT/"service-quality/stack-ranks.csv") if r["mode"]=="full"}
    assert len(rows)==len(DURATIONS)*len(MODES)*len(orig)==540
    ref={}
    out=[]
    for sec in DURATIONS:
        for mode in MODES:
            part=[r for r in rows if int(r["seconds"])==sec and r["mode"]==mode]
            by={r["case"]:r for r in part}
            assert by.keys()==orig.keys() and len(part)==30
            assert set(Counter(r["scenario"] for r in part).values())=={3}
            if sec==300 and mode=="observed":
                ref=by
                assert all(orig[k][a]==r[a] for k,r in by.items() for a in ("logs","scope","all"))
                assert [sum(int(r[key]) for r in part) for key in ("before","after","stacks")]==[439914,434714,2695]
                assert all(r["scope"]==r["words"] for r in part)
                assert sum(int(r["target_stacks"]) for r in part)==2687
            if mode=="observed":
                current=by
            else:
                for k,r in by.items():
                    assert all(int(r[x])<=int(current[k][x]) for x in ("before","after","stacks"))
                    if mode=="absent_before":
                        assert r["before"]=="0" and r["after"]==current[k]["after"]
            for name in CHANNELS:
                ranks=[int(r[name]) for r in part]
                for left,baseline in (("original",ref),("matched",current),("words",by)):
                    if left=="words" and name!="scope":
                        continue
                    against="words" if left=="words" else name
                    out.append(dict(seconds=sec,mode=mode,method=name,reference=left,
                        hits=ranks.count(1),mrr=f"{sum(1/v for v in ranks if v)/30:.6f}",
                        missing=ranks.count(0),different=sum(r[name]!=baseline[r["case"]][against] for r in part),
                        **compare(part,against,name,baseline)))
    save(OUT/"summary.csv",out)
    print("verified",len(rows),"observations",len(out),"contrasts")


if __name__=="__main__":
    assert __debug__ and len(sys.argv) in (1,3)
    if len(sys.argv)>1:
        replay(*map(Path,sys.argv[1:]))
    summary()
