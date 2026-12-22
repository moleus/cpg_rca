"""Secondary cutoffs and per-project sensitivity; the Top 10 decisions stay fixed."""
from collections import Counter
from math import fsum
from whole.fit_audit import save,sign,table
from whole.state_audit40 import audit,cohorts,WAVES,RECENT,OUT,hit,ARMS


def rr(r,a):
    return 1/int(r[a]) if hit(r,a,30) else 0.


def run():
    summary=[]
    changes=[]
    for panel,waves in (("historical",WAVES),("recent",[RECENT])):
        rows=[r for w in waves for r in audit(w)]
        groups=cohorts(panel,rows)
        stats={(r["group"],r["model"]):r for r in table(OUT/"metrics.csv") if r["panel"]==panel}
        for ref,model in [("registered",arm) for arm in ARMS[1:]]+[
                ("soft","writers"),("soft","qualified"),("qualified","state"),("shifted","state")]:
            for k in (1,3,10,30):
                for name,part in groups.items():
                    diff=Counter()
                    for r in part:
                        value=hit(r,model,k)-hit(r,ref,k)
                        diff[r["repo"]]+=value
                        if value and name=="all":
                            changes.append(dict(panel=panel,issue=r["issue"],group=r["group"],
                                                reference=ref,model=model,k=k,before=r[ref],after=r[model]))
                    net=sum(diff.values())
                    assert net==int(stats[name,model]["top"+str(k)])-int(stats[name,ref]["top"+str(k)])
                    wins=sum(hit(r,model,k)>hit(r,ref,k) for r in part)
                    summary.append(dict(panel=panel,group=name,reference=ref,model=model,endpoint="top"+str(k),
                                        n=len(part),projects=len(diff),gains=wins,losses=wins-net,
                                        delta=net/len(part),p_project=sign(diff),min_leave="",max_leave=""))
            for name,part in groups.items():
                values=[(r["repo"],rr(r,model)-rr(r,ref)) for r in part]
                repos={p for p,d in values}
                mean=fsum(d for p,d in values)/len(part)
                assert abs(float(stats[name,model]["mrr30"])-float(stats[name,ref]["mrr30"])-mean)<1e-14
                leave=[]
                for omit in repos:
                    kept=[d for p,d in values if p!=omit]
                    if kept:
                        leave.append(fsum(kept)/len(kept))
                summary.append(dict(panel=panel,group=name,reference=ref,model=model,endpoint="mrr30",
                                    n=len(part),projects=len(repos),gains=sum(d>0 for p,d in values),
                                    losses=sum(d<0 for p,d in values),delta=mean,p_project="",
                                    min_leave=min(leave,default=""),max_leave=max(leave,default="")))
    save(OUT/"cutoffs.csv",summary)
    save(OUT/"cutoff-changes.csv",changes)
    print("verified",len(summary),"cutoff contrasts and",len(changes),"changed decisions")


if __name__=="__main__":
    assert __debug__
    run()
