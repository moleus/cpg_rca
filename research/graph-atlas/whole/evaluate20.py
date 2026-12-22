"""Join only publicly sealed and fully replayed rankings to direct method labels."""
import csv
import gzip
import hashlib
from itertools import groupby
import lzma
from pathlib import Path
import sys
import numpy as np
from atlas.ninth import pairs, dest, wave, write_csv
from atlas.variable_inputs import artifact
from whole.choice import HEADER,labels_for,worst
from whole.body_signal import row_hash
from whole.fourteenth_tables import sign

ROOT=Path("whole/results/twentieth")
OUTPUT=ROOT/"evaluation"
ORDERS=("registered","distant")
CUTS=("first_both","first_log","first_frame","stack_only","prior")


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def indexed(path,keys=("issue",)):
    rows=read(path)
    entries={(tuple(r[k] for k in keys) if len(keys)>1 else r[keys[0]]):r for r in rows}
    assert len(entries)==len(rows)
    return entries


def sha(b):
    return hashlib.sha256(b).hexdigest()


def targets_for(rows,labels):
    return np.flatnonzero(labels_for([r[2] for r in rows],labels))


def extras(k,g,targets):
    path=dest/"graphs-all"/(k+".all.tsv.gz")
    with path.open("rb") as f:
        assert hashlib.file_digest(f,"sha256").hexdigest()==g["sha256"]
    result={}
    cols=None
    with gzip.open(path,"rb") as f:
        for line in f:
            if not line.startswith(b"Z\t"):
                continue
            _,number,*data=line.decode().rstrip("\n").split("\t")
            if number=="0":
                assert cols is None
                cols=data
            elif number in targets:
                assert number not in result
                result[number]=dict(zip(cols,map(int,data),strict=True))
    assert cols and line==b"D\t"+g["digest"].encode()+b"\n"
    return {i:result.get(i,dict.fromkeys(cols,-1)) for i in targets}


def minimum(values):
    return min((int(d) for d in values if d>0),default=-1)


def grade(key,rows,a,p,g,rec,family,legacy,*,orders=ORDERS):
    assert key==a["issue"]==p["issue"]==legacy["issue"]==g["issue"]
    assert tuple(rec)==orders
    assert a["built"]==p["built"]=="1"
    assert len(rows)==int(a["pool"])==int(p["pool"])
    assert int(g["methods"])==int(a["declarations"])
    inputs=artifact(pairs[key],"remote")
    labels=set(inputs["gold"])
    enclosing=set(inputs["enclosing_only"])
    assert len(labels)==int(a["gold"])==int(legacy["direct"])
    assert len(enclosing)==int(legacy["enclosing_only"]) and not labels&enclosing
    y=targets_for(rows,labels)
    previous=targets_for(rows,labels|enclosing)
    assert len(y)==int(a["mapped"]) and set(y)<=set(previous)
    active={rows[i][1] for i in y if rows[i][1].isdigit()}
    assert len(active)==int(a["declared_targets"])
    order=row_hash(rows)
    data=extras(key,g,active)
    with np.load(dest/"reproduced"/(key+".npz"),allow_pickle=False) as io:
        depth=io["depth"]
        ranks={m:io[m] for m in orders}
    assert depth.shape==(2,int(g["methods"]))
    assert all(r["candidate_order"]==order and r["distances"]==sha(depth.tobytes()) and
               int(r["pool"])==len(rows) for r in rec.values())
    case=dict(issue=key,repo=a["repo"],scope=a["scope"],audited=int(family["audited_separate"]),
              separate=int(family["scope"]=="separate"))
    for name in "clean strict frame_gold strict6 primary unique outside gold retrieved declared_targets target_expr ambiguous_targets mapped pool old_pool unmatched hard_pool hard_targets hard old_dropped".split():
        case[name]=int(a[name])
    assert case["primary"]==int(case["clean"] and case["strict"] and not case["frame_gold"])
    if orders==ORDERS:
        assert case["primary"]==case["unique"]
    direct=[]
    for i in y:
        r=rows[i]
        z=data.get(r[1],{})
        item=dict(issue=key,id=r[1],production=int(r[3]),role=int(r[15]))
        for field in ("deep_bothcall","deep_receiver","first_both","first_log","first_frame","stack_only"):
            item[field]=z.get(field,-1)
        if r[1].isdigit():
            assert int(r[1])==i+1 and [item["deep_bothcall"],item["deep_receiver"]]==depth[:,i].tolist()
        assert item["deep_receiver"]==int(r[19])
        for name in orders:
            item[name]=int(ranks[name][i])
        direct.append(item)
    for name in ("deep_bothcall","deep_receiver"):
        assert sum(r[name]>0 for r in direct)==int(a[name+"_targets"])
        case[name]=minimum(r[name] for r in direct)
    d=case["deep_bothcall"]
    case["distance"]="no_path" if d<0 else "far" if d>=3 else "near"
    case["difficulty"]=int(case["primary"] and (d<0 or d>=3))
    case["panel"]=case["audited"]*case["difficulty"]
    case["missing_declaration"]=int(not active)
    case["zero_root"]=int(any(item["role"] for item in direct))
    case["no_call_root"]=int(not int(g["extra_deep_bothcall_roots"]))
    case["enclosing_only"]=len(enclosing)
    case["old_scope"]=legacy["old_scope"]
    case["old_eligible"]=int(case["clean"] and int(legacy["old_strict"]) and not int(legacy["old_frame"]))
    case["old_mixed"]=minimum(depth[0,i] for i in previous if i<depth.shape[1])
    case["old_panel"]=int(case["audited"] and case["old_eligible"] and case["old_mixed"] not in (1,2))
    case["full_path"]=int(0<case["deep_receiver"]<=24)
    assert case["full_path"]==int(int(a["receiver_targets"])>0)
    case["full_root"]=int(int(g["extra_deep_receiver_roots"])>0)
    for cut in CUTS:
        if cut=="prior":
            hit=int(p["receiver_targets"])>0
            seeds=int(p["logs"])+int(p["frameCalls"])
        else:
            hit=any(x[cut]>0 for x in direct)
            seeds=int(g["extra_"+cut+"_roots"])
        assert not hit or seeds>0
        case[cut+"_path"]=int(hit)
        case[cut+"_root"]=int(seeds>0)
    for name,v in ranks.items():
        assert sha(v.tobytes())==rec[name]["worst"] and len(v)==len(rows)
        assert np.array_equal(v,worst(-v)) and np.all(v>0)
        q=min((int(v[i]) for i in y),default=0)
        case[name]=q
        case[name+"_hit"]=int(0<q<=10)
        case["old_"+name]=min((int(v[i]) for i in previous),default=0)
        ahead=int((v<q).sum())
        ties=int((v==q).sum())
        assert q==ahead+ties
        case[name+"_ahead"]=ahead
        case[name+"_ties"]=ties
    if not enclosing:
        assert case["old_panel"]==case["panel"] and case["old_eligible"]==case["primary"]
    return case,direct


def paired(s,left,right):
    n=len(s)
    a=sum(x[left] for x in s)
    b=sum(x[right] for x in s)
    lost=sum(x[left]>x[right] for x in s)
    gained=sum(x[left]<x[right] for x in s)
    repos={x["repo"] for x in s}
    blocks={p:sum(r[right]-r[left] for r in s if r["repo"]==p) for p in repos}
    assert b-a==gained-lost==sum(blocks.values())
    leave=[100*(b-a-blocks[p])/sum(r["repo"]!=p for r in s) for p in repos if len(repos)>1]
    return dict(n=n,projects=len(repos),base=a,alternative=b,lost=lost,gained=gained,
                delta_pp=100*(b-a)/n if n else "",p_project=sign(blocks) if leave else "",
                omit_min_pp=min(leave,default=""),omit_max_pp=max(leave,default=""))


def estimate(rows):
    n=len(rows)
    rule=paired(rows,"registered_hit","distant_hit")
    need=(4*n+4)//5
    return dict(**rule,need=need if n else "",pass80=int(rule["alternative"]>=need) if n else "",
                registered_rate=rule["base"]/n if n else "",distant_rate=rule["alternative"]/n if n else "",
                unmapped=sum(not r["mapped"] for r in rows),
                old_registered=sum(0<r["old_registered"]<=10 for r in rows),
                old_distant=sum(0<r["old_distant"]<=10 for r in rows))


def summaries(rows):
    s=[r for r in rows if r["audited"]]
    groups={
        "primary":[r for r in rows if r["panel"]],
        "far":[r for r in rows if r["panel"] and r["distance"]=="far"],
        "no_path":[r for r in rows if r["panel"] and r["distance"]=="no_path"],
        "strict_audited":[r for r in s if r["primary"]],
        "strict_all":[r for r in rows if r["primary"]],
        "original_difficult":[r for r in rows if r["separate"] and r["difficulty"]],
        "without_repeats":[r for r in rows if r["panel"] and r["unique"]],
        "all_audited":s,
        "original_separate":[r for r in rows if r["separate"]],
        "related":[r for r in rows if not r["audited"]],
        "related_strict":[r for r in rows if not r["audited"] and r["primary"]],
        "related_difficult":[r for r in rows if not r["audited"] and r["difficulty"]],
        "old_mask":[r for r in rows if r["old_panel"]],
        "all":rows}
    write_csv(OUTPUT/"summary.csv",[dict(group=k,**estimate(v)) for k,v in groups.items()])
    write_csv(OUTPUT/"projects.csv",[dict(group=k,repo=p,**estimate([r for r in groups[k] if r["repo"]==p]))
               for k in ("primary","strict_audited","all") for p in sorted({r["repo"] for r in rows})])
    effects=[]
    for group in ("all","all_audited","related","primary"):
        for subset in ("all","labeled"):
            cohort=[r for r in groups[group] if subset=="all" or r["gold"]]
            for cut in CUTS:
                for kind in ("root","path"):
                    effect=paired(cohort,"full_"+kind,cut+"_"+kind)
                    effects.append(dict(group=group,subset=subset,cut=cut,endpoint=kind,**effect))
    write_csv(OUTPUT/"effects.csv",effects)


def main():
    assert __debug__ and wave=="twentieth"
    assert (dest/"replay.commit").read_text().strip()==sys.argv[2] and len(sys.argv[2])==40
    audit=indexed(ROOT/"all-audit.csv")
    prior=indexed(ROOT/"prior-audit.csv")
    graphs=indexed(ROOT/"graphs.csv",("issue","view"))
    receipts=indexed(ROOT/"receipts.csv",("issue","model"))
    families=indexed(Path("results/twentieth-families.csv"),("repo",))
    sensitivity={r["issue"]:r for p in (dest/"sensitivity").glob("*.csv") for r in read(p)}
    assert len(graphs)==len(receipts)==78 and audit.keys()==prior.keys()==sensitivity.keys()==pairs.keys()
    cases=[]
    edits=[]
    with lzma.open(ROOT/"methods.tsv.xz","rt") as f:
        table=csv.reader(f,delimiter="\t")
        assert next(table)==HEADER
        for key,part in groupby(table,lambda r:r[0]):
            g=graphs[key,"all"]
            rec={m:receipts.pop((key,m)) for m in ORDERS}
            c,local=grade(key,list(part),audit.pop(key),prior.pop(key),g,rec,families[g["repo"]],sensitivity.pop(key))
            assert c["prior_root"]==int(int(graphs[key,"prior"]["extra_deep_receiver_roots"])>0)
            cases.append(c)
            edits.extend(local)
    assert len(cases)==39 and not receipts and not audit and not sensitivity and not prior
    assert sum(r["audited"] for r in cases)==sum(r["separate"] for r in cases)==28
    OUTPUT.mkdir(exist_ok=True)
    write_csv(OUTPUT/"cases.csv",cases)
    if edits:
        write_csv(OUTPUT/"edits.csv",edits)
    summaries(cases)
    print("verified",len(cases),"cases",len(edits),"direct mapped labels")


if __name__=="__main__":
    main()
