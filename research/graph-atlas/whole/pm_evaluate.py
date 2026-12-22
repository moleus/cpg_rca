"""Verify every sealed rank and channel before accessing the edit join."""
import os
import subprocess
import sys
from collections import Counter,defaultdict
from pathlib import Path

import numpy as np

from whole.pm_seal import ARMS, BASES, CHANNELS, FILES, RESULTS, OUT, WAVES, batches, decode, keyed, read, sha, write
from routes_evaluate import published
from fourteenth_tables import sign


def ranks(f,r,m):
    assert f.tell()==int(r[m+"_offset"])
    block=f.read(int(r[m+"_bytes"]))
    assert sha(block)==r[m+"_sha"]
    return decode(block,int(r["pool"]))


def verify(folder,commit,root):
    published(commit,folder,FILES)
    path=folder/"ranks.xz"
    expected=subprocess.check_output(["git","rev-parse",commit+":research/graph-atlas/whole/results/"+folder.name+"/ranks.xz"])
    assert expected==subprocess.check_output(["git","hash-object",path])
    inventory=keyed(folder/"inventory.csv")
    checks={(r["issue"],r["channel"]):r for r in read(folder/"channels.csv")}
    scores={(r["issue"],r["model"],r["arm"]):r for r in read(folder/"scores.csv")}
    assert len(scores)==len(inventory)*len(ARMS)*2
    with path.open("rb") as f:
        for k,r in inventory.items():
            for m in BASES:
                for a,v in zip(ARMS,ranks(f,r,m),strict=True):
                    row=scores[k,m,a]
                    assert row["ranks"]==sha(v.tobytes()) and int(row["top10"])==int((v<=10).sum())
            with np.load(root/"mass"/(k+".npz"),allow_pickle=False) as src:
                for c in CHANNELS:
                    ref=checks[k,c]
                    assert ref["credit"]==sha(src[c].tobytes()) and ref["strongest"]==sha(src["max_"+c].tobytes())
                    assert ref["max_reached"]==ref["reached"] and ref["max_owners"]==ref["owners"]
                    assert np.all((src[c]==0)|(src["max_"+c]>0))
        assert not f.read(1)
    print("ALL_RANKS_AND_CREDITS_VERIFIED",len(inventory),flush=True)
    return inventory,scores


def summarize(cases):
    groups=defaultdict(list)
    for r in cases:
        w=r["wave"]
        labels=[w if r["view"]=="all" else "behavior"]
        if w in WAVES[:-1]:
            labels.extend(["transfer","overlap" if int(r["overlap"]) else "no_archive"])
        for g in labels:
            groups[g,r["model"]].append(r)
    for (group,model),part in groups.items():
        for arm in ARMS:
            for ref in (("base","max_"+arm) if arm in (*CHANNELS,"data","agreement") else ("base",)):
                blocks=Counter()
                results=Counter()
                for r in part:
                    x,y=r[ref],r[arm]
                    win=(0<y<=10) and not (0<x<=10)
                    loss=(0<x<=10) and not (0<y<=10)
                    blocks[r["repo"]]+=int(win)-int(loss)
                    for key,v in dict(top1=y==1,top3=0<y<=3,top10=0<y<=10,wins=win,losses=loss,
                                      up=0<y<x,down=0<x<y,absent=y==0).items():
                        results[key]+=int(v)
                yield dict(group=group,model=model,reference=ref,arm=arm,n=len(part),projects=len(blocks),**results,
                           mrr30=round(sum(1/r[arm] for r in part if 0<r[arm]<=30)/len(part),9),
                           p_project=sign(blocks))


def assess(group,commit,root):
    folder=RESULTS/("pm-"+group)
    inventory,scores=verify(folder,commit,root)
    by_issue=defaultdict(dict)
    for r in read(OUT/"edits.csv"):
        if r["issue"] in inventory:
            by_issue[r["issue"]].setdefault(r["id"],{})[r["model"]]=r
    if group=="dev":
        assert (folder/"events.csv").read_bytes()==(RESULTS/"collection-origins/witnesses.csv").read_bytes()
        roles={(r["issue"],r["id"]):r["role"] for r in read(Path("results/eighteenth-roles.csv"))}
        src=keyed(RESULTS/"eighteenth/source-content.csv")
        for r in read(RESULTS/"eighteenth/evaluation/edits.csv"):
            k,i=r["issue"],r["id"]
            by_issue[k][i]={m:dict(base=r[m],role=roles[k,i],repo=src[k]["repo"],overlap="") for m in BASES}
        old={(r["issue"],r["arm"]):r for r in read(Path("results/repeated-writes.csv"))}
    assert inventory.keys()==by_issue.keys()
    cases,edits,signals=[],[],[]
    with (folder/"ranks.xz").open("rb") as f:
        for w in [*WAVES,"eighteenth"]:
            keys={k for k,r in inventory.items() if r["wave"]==w}
            if not keys:
                continue
            for k,rows in batches(w,keys):
                inv=inventory[k]
                assert inv["order"]==sha("".join("\t".join(r[:3])+"\n" for r in rows).encode())
                gold=by_issue[k]
                ids={r[1]:j for j,r in enumerate(rows)}
                with np.load(root/"mass"/(k+".npz"),allow_pickle=False) as src:
                    q={c:src[c] for c in CHANNELS}
                    mx={c:src["max_"+c] for c in CHANNELS}
                for i,item in gold.items():
                    j=ids[i]
                    rec=dict(wave=w,issue=k,id=i,role=item["registered"]["role"],declared=int(i.isdigit()),
                             production=rows[j][3],root_role=rows[j][15])
                    eligible=i.isdigit() and rows[j][3]=="1" and rows[j][15]=="0"
                    for c in CHANNELS:
                        rec[c+"_reached"]=int(mx[c][j]>0)
                        rec[c+"_strongest"]=mx[c][j]
                        rec[c+"_q"]=int(q[c][j])
                        rec[c+"_usable"]=int(eligible and q[c][j]>0)
                    rec["data_usable"]=int(rec["exact_usable"] or rec["wide_usable"])
                    rec["agreement_usable"]=rec["data_usable"]*rec["call_usable"]
                    signals.append(rec)
                for model in BASES:
                    table=ranks(f,inv,model)
                    found=[]
                    for i,item in gold.items():
                        src=item[model]
                        base=dict(wave=w,issue=k,model=model,repo=src["repo"],overlap=src["overlap"])
                        e=dict(**base,id=i,role=src["role"],**dict(zip(ARMS,map(int,table[:,ids[i]]))))
                        assert e["base"]==int(src["base"]),(k,model,i)
                        found.append(e)
                        edits.append(e)
                    for view in (("all","behavior") if w=="seventeenth" else ("all",)):
                        part=[r for r in found if view=="all" or r["role"]==view]
                        r=dict(**base,view=view,keys=len(part))
                        for arm in ARMS:
                            r[arm]=min((x[arm] for x in part),default=0)
                            if group=="dev" and view=="all" and model=="initialized" and arm in ("base","same","repeated","different"):
                                a=old[k,arm]
                                b=scores[k,model,arm]
                                assert a["receipt"]==b["writer_receipt"] and int(a["first"])==r[arm]
                                assert all(a[t]==b[t] for t in ("leaders","maximum","promoted"))
                        cases.append(r)
    summaries=list(summarize(cases))
    if group=="transfer":
        check={(r["group"],r["model"]):(r["n"],r["top10"]) for r in summaries if r["arm"]=="base"}
        for g,n,reg,init in (("transfer",228,75,63),("no_archive",157,53,47)):
            assert check[g,"registered"]==(n,reg) and check[g,"initialized"]==(n,init),check
    for name,data in (("cases",cases),("edits",edits),("signals",signals),("summary",summaries)):
        write(folder/"evaluation"/(name+".csv"),data)
    print("EVALUATED",group,len(cases),len(edits),len(signals))


if __name__=="__main__":
    assert __debug__ and sys.argv[1] in ("dev","transfer")
    assess(sys.argv[1],sys.argv[2],Path(os.environ["PMROOT"]))
