"""One log-method or frame-position perturbation at a time. No labels."""
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from route_graph import EXPR, Graph, chain
from route_repair import DEST, W, routes, conflicts
from routes_seal import (BASES, OUT, RESULTS, bases, batches, keyed, promote, read,
                         record, reference, tiers, write)

SAVE = RESULTS/"route-cuts"
ARMS = ("base","predicate_both","argument_both","primary","combined",
        "write_tree","write_full","two","extended")


def trials(g):
    lm,positions = defaultdict(set),defaultdict(set)
    for n in sorted(g.log):
        lm[g.nodes[n][1]].add(n)
    for n in sorted(g.exact):
        l,m = g.nodes[n][:2]
        positions[m,l].add(n)
    yield "full",0,0,g.log,g.exact
    for channel,groups in (("log",lm),("line",positions)):
        all_nodes = set().union(*groups.values())
        for op in ("none","drop","only"):
            for key in (sorted(groups) if groups and op!="none" else [0]):
                part = groups.get(key,set())
                selected = set() if op=="none" else part if op=="only" else all_nodes-part
                owner,line = key if isinstance(key,tuple) else (key,0)
                yield channel+"_"+op,owner,line,selected if channel=="log" else g.log,selected if channel=="line" else g.exact


def writers(g,lines):
    for start in sorted(lines):
        if g.nodes[start][2]!="read":
            continue
        for field,e in g.rev.get(start,()):
            if e!="load" or g.nodes[field][2] not in ("instance","static"):
                continue
            for point,r in g.rev.get(field,()):
                if r=="store" and g.nodes[point][2]=="write":
                    assert g.nodes[point][4]==field==g.nodes[start][4]
                    yield [(start,"seed"),(field,e),(point,r)]


def sets(g,log,lines,possible,prefix,eligible):
    roots = log|lines
    _,a = g.walk(log)
    _,b = g.walk(roots)
    points = []
    for kind,count,path in possible:
        for mode,starts,via in (("3",log,a),("4",roots,b)):
            if path[0][0] in starts and not conflicts(path,via)[0]:
                points.append(dict(kind=kind,mode=mode,id=str(g.nodes[path[-1][0]][1]),returns=count))
    result = tiers(points,eligible)
    result["two"] = {str(g.nodes[n][1]) for n,(depth,p,edge) in b.items()
                     if depth==2 and g.nodes[n][2] in EXPR}&eligible
    result["write_full"],result["write_tree"] = set(),set()
    for seq in prefix:
        if seq[0][0] in lines:
            mid = str(g.nodes[seq[-1][0]][1])
            if mid in eligible:
                result["write_full"].add(mid)
                if not conflicts(seq,b)[0]:
                    result["write_tree"].add(mid)
    assert result["write_tree"]<=result["two"]
    result["extended"] = result["write_full"]|result["combined"]
    return result


def gather(g,entries):
    _,via = g.checked("exact")
    for kind,n,path in entries:
        j,point,parent,edge,reason = conflicts(path,via)
        if not point:
            continue
        curr = chain(via,point)
        tip = path[-1][0]
        yield dict(issue=g.k,kind=kind,id=g.nodes[tip][1],tip=tip,
                   root=path[0][0],alternative_root=curr[0][0],reason=reason,
                   step=j,point=point,old_length=len(curr)-1,
                   required=" ".join(str(x) for x,_ in path),
                   lines=" ".join(str(g.nodes[x][0]) for x,_ in path),
                   owners=" ".join(str(g.nodes[x][1]) for x,_ in path),
                   stored=" ".join(str(x) for x,_ in curr),
                   stored_lines=" ".join(str(g.nodes[x][0]) for x,_ in curr),
                   stored_ops=" ".join(g.nodes[x][2] for x,_ in curr),
                   stored_edges=" ".join(e for _,e in curr))


def run(cache,work):
    data,scores,marks,lost = [],[],[],[]
    keys = {r["issue"] for r in read(OUT/"inventory.csv") if r["wave"]==W}
    old = {(r["issue"],r["model"],r["arm"]):r["scores"] for r in read(OUT/"scores.csv") if r["wave"]==W}
    audit,known = reference()
    for k,rows in batches(W,keys):
        g = Graph(k,W,cache/W/"dumps",work)
        ids = [r[1] for r in rows]
        base,order = bases(cache,W,k,rows,audit[k],known)
        eligible = {r[1] for r in rows if r[3]=="1" and r[15]=="0" and r[1].isdigit()}
        entries = list(routes(g,g.log|g.exact))
        lost.extend(gather(g,entries))
        prefix = list(writers(g,g.exact))
        _,via = g.checked("exact")
        for p in prefix:
            a,b,c = (n for n,_ in p)
            m = g.nodes[c][1]
            marks.append(dict(issue=k,root=a,field=b,point=c,method=m,read_line=g.nodes[a][0],
                write_line=g.nodes[c][0],eligible=int(str(m) in eligible),kept=int(not conflicts(p,via)[0])))
        cache_scores = {}
        for case,(variant,m,l,log,lines) in enumerate(trials(g)):
            groups = sets(g,log,lines,entries,prefix,eligible)
            data.append(dict(issue=k,case=case,variant=variant,method=m,line=l,logs=len(log),positions=len(lines),
                             order=order,pool=len(rows)))
            for arm in ARMS:
                marked = groups[arm]
                key = tuple(sorted(marked,key=int))
                if key not in cache_scores:
                    mask = np.array([i in marked for i in ids])
                    cache_scores[key] = {model:record(model,"",promote(v,mask),len(key)) for model,v in base.items()}
                for model,item in cache_scores[key].items():
                    r = dict(issue=k,case=case,**item,ids=" ".join(key))
                    r["arm"] = arm
                    if variant=="full" and arm in ARMS[:5]:
                        assert r["scores"]==old[k,model,arm]
                    scores.append(r)
        print(k,case+1,len(prefix),flush=True)
        del g
    assert len(keys)==10 and len(scores)==len(data)*len(ARMS)*len(BASES)
    for name,part in (("trials",data),("scores",scores),("writers",marks),("conflicts",lost)):
        path = SAVE/(name+".csv")
        if not path.exists():
            write(path,part)
        assert read(path)==[{k:str(v) for k,v in row.items()} for row in part]
    print("sealed",len(data),len(scores),len(marks),len(lost))


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==3
    run(*map(Path,sys.argv[1:]))
