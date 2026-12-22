"""Audit paired input removals from compressed depths without issue text or source."""
from collections import defaultdict
from hashlib import sha256
import lzma
import numpy as np
from whole.fit_audit import table,indexed,save
from whole.order21 import OUT,arrays

DIR=OUT/"context"
NAMES=("log","both","error","error_stack","first_line","first_line_stack","last_line","last_line_stack",
       "bracket","bracket_stack","stack_only")


def check():
    rows=table(DIR/"cases.csv")
    cases=indexed(rows)
    manifest=indexed(table(DIR/"checks.csv"))
    graphs=indexed([r for r in table(OUT/"graphs.csv") if r["view"]=="all"])
    original=indexed(table(OUT/"evaluation/cases.csv"))
    lines=indexed(table(OUT/"line-quality.csv"))
    severity=indexed(table(OUT/"severity.csv"))
    quality=indexed(table(OUT/"quality.csv"))
    edits=defaultdict(dict)
    for r in table(DIR/"edits.csv"):
        edits[r["issue"]][int(r["id"])]=r
    targets={(r["issue"],int(r["id"])) for r in table(OUT/"evaluation/edits.csv")}
    assert targets=={(k,i) for k,d in edits.items() for i in d} and len(targets)==549
    assert len(rows)==len(manifest)==178
    # The archive follows the ordered rows of cases.csv.
    complete={k:d[1] for k,d,ranks in arrays()}
    assert complete.keys()==cases.keys()==manifest.keys()==original.keys()==lines.keys()==quality.keys()==severity.keys()
    with lzma.open(DIR/"depths.xz","rb") as f:
        for c in rows:
            k=c["issue"]
            info=manifest[k]
            g=graphs[k]
            n=int(g["methods"])
            assert n==int(info["methods"]) and g["sha256"]==info["original"]
            assert int(info["variants"])==len(NAMES)
            assert lines[k]["lines"]==c["lines"]==quality[k]["accepted"]
            sv=severity[k]
            assert lines[k]["errors"]==c["errors"]==sv["first"]
            assert quality[k]["accepted_error"]==sv["anywhere"]
            assert int(sv["anywhere"])-int(sv["first"])==sum(int(sv[a]) for a in "INFO DEBUG WARNING WARN TRACE".split())
            assert bool(int(sv["first"]))==bool(int(sv["anywhere"]))
            assert len(edits[k])==int(c["gold"])
            raw=f.read(4+(4+n)*len(NAMES))
            assert sha256(raw).hexdigest()==info["depths"] and int.from_bytes(raw[:4],"big")==n
            for z,name in enumerate(NAMES):
                p=4+(4+n)*z
                seeds=int.from_bytes(raw[p:p+4],"big")
                v=np.frombuffer(raw,"i1",count=n,offset=p+4)
                assert np.all((v==-1)|((v>=1)&(v<=24)))
                assert int(c[name+"_seeds"])==seeds and int(c[name+"_root"])==int(seeds>0)
                assert int(c[name+"_reachable"])==int((v>0).sum())
                for i,item in edits[k].items():
                    assert 0<i<=n and int(item[name])==v[i-1]
                count=sum(int(v[i-1]>0) for i in edits[k])
                assert int(c[name+"_labels"])==count and int(c[name+"_path"])==int(count>0)
                if name=="both":
                    d=complete[k]
                    assert np.array_equal(v,np.where(d>24,-1,d))
            for field in ("panel","gold","audited","repo"):
                assert c[field]==original[k][field]
            for field in ("root","path"):
                assert c["both_"+field]==original[k]["full_"+field]
                assert c["stack_only_"+field]==original[k]["stack_only_"+field]
        assert not f.read(1)
    effects=table(DIR/"effects.csv")
    groups={"all":rows,"audited":[c for c in rows if int(c["audited"])],
            "primary":[c for c in rows if int(c["panel"])],"with_error":[c for c in rows if int(c["errors"])],
            "multiple":[c for c in rows if int(c["lines"])>1],"labeled":[c for c in rows if int(c["gold"])],
            "without_netbeans":[c for c in rows if c["repo"]!="netbeans"]}
    assert len(effects)==len(groups)*24
    for r in effects:
        part=groups[r["group"]]
        a,b=[np.array([int(c[r[key]+"_"+r["endpoint"]]) for c in part]) for key in ("base_view","other_view")]
        assert [len(part),a.sum(),b.sum(),(a>b).sum(),(a<b).sum()]==[int(r[k]) for k in ("n","base","alternative","lost","gained")]
    # Control for targets explicitly observed in stack frames, independently of prior panels.
    groups.pop("without_netbeans")
    groups["no_edited_frame"]=[c for c in rows if not int(original[c["issue"]]["frame_gold"])]
    groups["edited_frame"]=[c for c in rows if int(original[c["issue"]]["frame_gold"])]
    groups["no_frame"]=[c for c in rows if not int(quality[c["issue"]]["frame_records"])]
    groups["frame"]=[c for c in rows if int(quality[c["issue"]]["frame_records"])]
    rng=np.random.default_rng(4117821)
    out=[]
    for group,part in groups.items():
        repos=sorted({c["repo"] for c in part})
        m=len(repos)
        sample=rng.multinomial(m,[1/m]*m,size=20000)
        for endpoint in ("path","root"):
            for cut in NAMES:
                a,b=[name+"_"+endpoint for name in ("both",cut)]
                totals=np.array([[len(rs),sum(int(r[a]) for r in rs),sum(int(r[b]) for r in rs),
                        sum(r[a]>r[b] for r in rs),sum(r[b]>r[a] for r in rs)]
                    for p in repos for rs in [[c for c in part if c["repo"]==p]]])
                n,full,alt,lost,gained=map(int,totals.sum(axis=0))
                assert full-alt==lost-gained
                t=sample@totals
                lo,hi=np.quantile((t[:,1]-t[:,2])/t[:,0],[.025,.975])
                out.append(dict(group=group,endpoint=endpoint,keep=cut,n=n,projects=m,
                                full=full,retained=alt,lost=lost,gained=gained,net_loss_pp=f"{100*(full-alt)/n:.4f}",
                                low_pp=f"{100*lo:.4f}",high_pp=f"{100*hi:.4f}"))
    save(DIR/"uncertainty.csv",out)
    print("verified",len(rows),"reports",len(targets),"edits",len(out),"stratified summaries")


if __name__=="__main__":
    assert __debug__
    check()
