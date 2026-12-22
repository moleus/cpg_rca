"""Independent numerical diagnostic on the already identified FOP edit. No reranking."""
from pathlib import Path
import os
import sys
import numpy as np
from scipy.sparse import csr_matrix
from route_graph import Graph, EXPR, BLOCKED
from routes_seal import RESULTS, read, write

K="FOP-3129"
TARGET=8036


def trace(g,c,record,archive):
    calls=c=="call"
    seeds={i for i in g.roles if g.roles[i]} if calls else g.roots("exact" if c=="exact" else "receiver")
    queue=sorted(seeds)
    ids={v:i for i,v in enumerate(queue)}
    depth=[0]*len(queue)
    owners,src,dst,weight=[],[],[],[]
    for i,v in enumerate(queue):
        if calls:
            owners.append(v)
            edges=[j for a in (g.outgoing,g.incoming) for j,_ in a.get(v,())]
        else:
            _,m,op,*_=g.nodes[v]
            owners.append(m if op in EXPR else 0)
            edges=[j for j,rel in g.rev.get(v,()) if rel not in BLOCKED]
        for j in edges:
            if j not in ids:
                ids[j]=len(ids)
                queue.append(j)
                depth.append(depth[i]+1)
            src.append(i)
            dst.append(ids[j])
            weight.append(.85/len(edges))
    assert len(queue)==int(record["reached"]) and len(seeds)==int(record["seeds"])
    n=len(queue)
    a=csr_matrix((weight,(dst,src)),shape=(n,n))
    x=np.zeros(n)
    x[:len(seeds)]=1./len(seeds)
    owned=np.array(owners)
    hit=owned==TARGET
    first=min(np.asarray(depth)[hit])
    steps=int(record["steps"])
    acc=np.zeros(n)
    for i in range(steps):
        if i==first:
            arrival=(1-.85)*x[hit].sum()
        acc+=(1-.85)*x
        x=a@x
    left=x.sum()
    assert abs(left-float(record["residual"]))<1e-18 and left<=1e-10
    q=archive[c]
    credit=np.bincount(owned,weights=acc,minlength=len(q)+1)[1:]
    assert np.array_equal(np.floor(credit*1e10+.5),q)
    value=credit[TARGET-1]
    delta=0.
    extra=0
    while x.sum()>1e-60:
        delta+=(1-.85)*x[hit].sum()
        x=a@x
        extra+=1
    return dict(issue=K,id=TARGET,channel=c,seeds=len(seeds),nodes=n,first=int(first),steps=steps,
                strongest=archive["max_"+c][TARGET-1],arrival=arrival,credit=value,units=q[TARGET-1],
                tail_bound=left,extra_steps=extra,extra_credit=delta,extended=value+delta,
                remaining=x.sum(),positive_before=int((credit>0).sum()),positive_after=int((q>0).sum()),
                rounded_away=int(((q==0)&(credit>0)).sum()),reached_no_mass=int(record["owners"])-(credit>0).sum())


if __name__=="__main__":
    assert __debug__
    folder=RESULTS/"pm-dev"
    g=Graph(K,"eighteenth",Path(sys.argv[1]),Path(os.environ["W18"]))
    with np.load(Path(os.environ["PMROOT"])/"mass"/(K+".npz"),allow_pickle=False) as archive:
        rows=[trace(g,r["channel"],r,archive) for r in read(folder/"channels.csv") if r["issue"]==K]
    assert len(rows)==3
    write(folder/"evaluation/precision.csv",rows)
