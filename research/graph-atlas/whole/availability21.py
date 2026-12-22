"""Public observation coverage. Report-weighted project bootstrap, without any labels."""
import numpy as np
from pathlib import Path
from whole.fit_audit import ROOT,table,indexed,save

OUT=ROOT/"twentyfirst"


def inputs():
    quality=indexed(table(OUT/"quality.csv"))
    observed=indexed(table(Path("results/twentyfirst-observations.csv")))
    opaque=indexed(table(Path("results/twentyfirst-opaque.csv")))
    assert quality.keys()==observed.keys()==opaque.keys() and len(quality)==178
    rows=[]
    for k,q in sorted(quality.items()):
        r,u=observed[k],opaque[k]
        assert q["repo"]==r["repo"]==u["repo"] and q["accepted"]==r["lines"]
        assert int(q["accepted"])>0
        assert int(q["severity_any"])==sum(int(q[key]) for key in ("accepted","late_level","embedded_frame","format_rejected"))
        assert int(q["format_rejected"])==sum(int(value) for key,value in q.items() if key.startswith("rejected_"))
        n=lambda key:int(q[key])
        rows.append(dict(issue=k,repo=q["repo"],one=n("accepted")==1,
            at_least_three=n("accepted")>=3,three_distinct=int(r["distinct_lines"])>=3,
            timed=n("accepted_time")>0,three_timed=n("accepted_time")>=3,
            three_ticks=n("distinct_ticks")>=3,three_seconds=n("distinct_time")>=3,
            same_second=n("same_second")>0,has_error=n("accepted_error")>0,
            has_frame=n("frame_records")>0,has_header=n("exception_headers")>0,
            one_no_frame=n("accepted")==1 and n("frame_records")==0,
            no_error_no_frame=n("accepted_error")==n("frame_records")==0,
            elision=n("frame_elisions")>0,unknown_source=n("unknown_source")>0,
            clipped=n("clipped")>0,format_rejected=n("format_rejected")>0,
            repeated_thread=int(r["repeated_threads"])>0,repeated_opaque=int(u["repeated_ids"])>0,
            repeated_timed_opaque=int(u["timed_ids"])>0))
    return rows


def main():
    rows=inputs()
    projects=sorted({r["repo"] for r in rows})
    assert len(projects)==31
    fields=list(rows[0])[2:]
    data=[dict(repo=p,n=sum(r["repo"]==p for r in rows),
               **{f:sum(r[f] for r in rows if r["repo"]==p) for f in fields}) for p in projects]
    save(OUT/"availability-projects.csv",data)
    a=np.array([[r[f] for f in ["n",*fields]] for r in data],dtype=np.int64)
    totals=a.sum(axis=0)
    rng=np.random.default_rng(4117821)
    draws=rng.integers(len(data),size=(20000,len(data)))
    sample=a[draws].sum(axis=1)
    fractions=sample[:,1:]/sample[:,:1]
    lo,hi=np.quantile(fractions,[.025,.975],axis=0)
    result=[]
    for j,f in enumerate(fields):
        n=int(totals[j+1])
        deleted=(n-a[:,j+1])/(len(rows)-a[:,0])
        result.append(dict(indicator=f,reports=n,total=len(rows),projects=int((a[:,j+1]>0).sum()),
            fraction=f"{n/len(rows):.8f}",project_low=f"{lo[j]:.8f}",project_high=f"{hi[j]:.8f}",
            omit_one_min=f"{min(deleted):.8f}",omit_one_max=f"{max(deleted):.8f}"))
        print(f,n)
    save(OUT/"availability.csv",result)


if __name__=="__main__":
    assert __debug__
    main()
