"""Join only after the public unlabelled overlay receipts have been rechecked."""
import csv
import gzip
import sys
from collections import Counter,defaultdict
from pathlib import Path

import numpy as np

from pm_frames import WAVES,DEST,RESULTS,FIELDS,read,sha,batches,write,keyed
from routes_evaluate import published


def assess(s):
    receipts=keyed(DEST/"graphs.csv")
    published_sites=keyed(Path("results/frame-sites.csv"))
    assert receipts.keys()==published_sites.keys()
    labels=defaultdict(set)
    cases,targets,stages=[],[],[]
    for w in WAVES:
        with gzip.open(RESULTS/w/"targets.tsv.gz","rt") as f:
            for r in csv.DictReader(f,delimiter="\t"):
                labels[r["issue"]].add(r["method"])
        audit=keyed(RESULTS/w/"all-audit.csv")
        for k,rows in batches(w,audit):
            ref=receipts.pop(k)
            prior=audit[k]
            meta=published_sites[k]
            assert ref["wave"]==w and prior["primary"]==meta["primary"]
            assert ref["ids"]==meta["ids"] and ref["sites_sha"]==meta["sha256"]
            assert ref["stack"]==meta["stack"] and ref["logger"]==meta["anchors"]
            assert ref["pool"]==prior["pool"] and ref["order"]==sha("".join("\t".join(r[:3])+"\n" for r in rows).encode())
            with np.load(s/"paired"/(k+".npz"),allow_pickle=False) as f:
                a,b=f["before"],f["after"]
            assert a.shape==b.shape==(int(ref["methods"]),len(FIELDS))
            assert int(ref["changed"]) or np.array_equal(a,b)
            names=Counter(r[2] for r in rows)
            chosen=[j for j,r in enumerate(rows) if r[2] in labels[k] and names[r[2]]==1]
            assert len(chosen)==len(labels[k])==int(prior["gold"])
            ix=[j for j in chosen if j<len(a)]
            assert len(ix)==int(prior["declared_targets"])
            group="unchanged" if ref["changed"]=="0" else "expanded" if int(ref["stack"]) else "restored"
            base=dict(wave=w,issue=k,primary=int(prior["primary"]),group=group)
            cases.append(dict(**base,keys=len(chosen),declared=len(ix),added=int(ref["added"]),
                              direct=int(meta["direct"]),old_frame=int(a[ix,1].sum()),new_frame=int(b[ix,1].sum())))
            for j in chosen:
                x=dict(**base,id=rows[j][1])
                for i,stage in enumerate(FIELDS):
                    x[stage+"_before"]=int(a[j,i]) if j<len(a) else -1
                    x[stage+"_after"]=int(b[j,i]) if j<len(b) else -1
                targets.append(x)
            for i,stage in enumerate(FIELDS):
                def metric(matrix):
                    return matrix[:,i]>0
                x,y=metric(a),metric(b)
                tx,ty=x[ix],y[ix]
                if stage+"_targets" in prior:
                    assert int(tx.sum())==int(prior[stage+"_targets"]),(k,stage)
                stages.append(dict(**base,stage=stage,old=int(x.sum()),new=int(y.sum()),
                    up=int((y&~x).sum()),down=int((x&~y).sum()),
                    old_edits=int(tx.sum()),new_edits=int(ty.sum()),gained=int((ty&~tx).sum()),
                    lost=int((tx&~ty).sum()),before=int(tx.any()),after=int(ty.any()),
                    win=int(ty.any() and not tx.any()),loss=int(tx.any() and not ty.any())))
                if stage in ("receiver","values","bothcall","exact","deep_receiver","deep_values","deep_bothcall"):
                    ax=x|(a[:,2]>0)
                    by=y|(b[:,2]>0)
                    stages.append(dict(**base,stage=stage+"_or_root",old=int(ax.sum()),new=int(by.sum()),
                        up=int((by&~ax).sum()),down=int((ax&~by).sum()),old_edits=int(ax[ix].sum()),
                        new_edits=int(by[ix].sum()),gained=int((by&~ax)[ix].sum()),lost=int((ax&~by)[ix].sum()),
                        before=int(ax[ix].any()),after=int(by[ix].any()),win=int(by[ix].any() and not ax[ix].any()),
                        loss=int(ax[ix].any() and not by[ix].any())))
        print(w,len(cases),flush=True)
    assert not receipts and len(targets)==909 and sum(r["primary"] for r in cases)==25
    summary=[]
    for group in ("all","primary","restored","expanded","changed","unchanged",*WAVES):
        subset=[r for r in stages if group=="all" or group==r["group"] or group==r["wave"] or
                (group=="primary" and r["primary"]) or (group=="changed" and r["group"]!="unchanged")]
        for stage in sorted({r["stage"] for r in subset}):
            part=[r for r in subset if r["stage"]==stage]
            summary.append(dict(group=group,stage=stage,n=len(part),**{c:sum(r[c] for r in part) for c in list(part[0])[5:]}))
    for name,part in (("cases",cases),("edits",targets),("stages",stages),("summary",summary)):
        write(DEST/(name+".csv"),part)


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==3
    published(sys.argv[2],DEST,("graphs","added","counters"))
    assess(Path(sys.argv[1]))
