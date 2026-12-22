"""Exploratory search over all simple grammar paths, restricted to the ten old trees."""
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path

import numpy as np

from route_graph import BLOCKED, Graph, chain
from routes_seal import (ARMS, OUT, RESULTS, WAVES, bases, batches, keyed, promote, read,
                         record, reference, sha, tiers, write)

DEST = RESULTS/"route-repair"
W = "seventeenth"
POLICIES = ("stored","reversed","equal","valid","raw_tree","raw_valid","prior")
KINDS = ("predicate_both","forwarded_both","argument_both","primary","combined",
         "carried","inline","field","parameter","local")
SOURCES = ("log","exact","raw_exact","prior")
FIELD = ("load/instance","store/write")
PARAM = ("use/parameter","argument/call")
LOCAL = ("use/local","assign/call","return/result")
PATTERNS = {
    "carried":FIELD+("assign/read","use/parameter","argument/read")+LOCAL,
    "inline":FIELD+("assign/read",)+PARAM+("return/result",),
    "field":FIELD+("assign/call","return/result"),
    "parameter":PARAM+("return/result",),
    "via_local":("use/parameter","argument/read")+LOCAL,
    "local":LOCAL,
}


def routes(g,roots):
    # Enumerate simple paths, including those that cross a second root. No beam.
    def delivery(path,allowed):
        i = len(path)-1
        for n,e in g.rev.get(path[-1][0],()):
            key = e+"/"+g.nodes[n][2]
            if key=="load/static":
                key = "load/instance"
            matched = [a for a in allowed if PATTERNS[a][i]==key]
            if not matched or any(n==v for v,_ in path):
                continue
            more = path+[(n,e)]
            for a in matched:
                if i+1==len(PATTERNS[a]):
                    yield ("parameter" if a=="via_local" else a),1,more
            todo = [a for a in matched if i+1<len(PATTERNS[a])]
            if todo:
                yield from delivery(more,todo)

    def advance(path,kind,count):
        prev = path[-1][0]
        if len(path)>24:
            return
        for n,e in g.rev.get(prev,()):
            if e not in ("return","yield","transform","assign","use"):
                continue
            if any(n==v for v,_ in path):
                continue
            curr = count
            if e=="return":
                if g.nodes[prev][2]!="call" or g.nodes[n][2]!="result":
                    continue
                curr += 1
                yield kind,curr,path+[(n,e)]
            if e=="yield" and g.nodes[prev][2]!="result":
                continue
            yield from advance(path+[(n,e)],kind,curr)

    for root in sorted(roots):
        op,name = g.nodes[root][2:4]
        path = [(root,"seed")]
        if op=="read":
            yield from delivery(path,PATTERNS)
        if op=="throw" or (op=="call" and name.lower() in ("error","warn","warning","fatal","log")):
            for n,e in g.rev.get(root,()):
                if n==root:
                    continue
                if e=="operand":
                    yield from advance(path+[(n,e)],"argument",0)
                elif e=="control" and g.nodes[n][2]=="guard":
                    for j,edge in g.rev.get(n,()):
                        if edge=="condition" and j not in (root,n):
                            yield from advance(path+[(n,e),(j,edge)],"predicate",0)


def flipped(g,roots):
    queue = deque(sorted(roots,reverse=True))
    via = {n:(0,0,"seed") for n in roots}
    while queue:
        v = queue.popleft()
        if via[v][0]==24:
            continue
        for n,e in g.rev.get(v,()):
            if n not in via and e not in BLOCKED:
                via[n]=(via[v][0]+1,v,e)
                queue.append(n)
    return via


def conflicts(path,via):
    for j in range(1,len(path)):
        n,edge = path[j]
        d,p,e = via[n]
        if (p,e)!=(path[j-1][0],edge):
            return j,n,p,e,"root" if not p else "tie" if d==j else "shorter"
    return 0,0,0,"","kept"


def inspect(g):
    k = g.k
    prior = g.verify_stream("prior")
    assert all(r[6:8]==r[8:10] for r in prior.values())
    earlier = {i for i,(p,_) in g.prior_trees[4].items() if p==0}
    assert g.prior_trees[3]==g.prior_trees[4] and earlier<=g.log
    groups = defaultdict(list)
    for i,(file,lo,_) in g.spans.items():
        groups[g.path_index.get(file),lo,g.identity[i][1]].append(i)
    records,meta,distances = [],[],[]
    all_dist = {}
    seen = defaultdict(set)
    for source in SOURCES:
        roots = earlier if source=="prior" else g.roots(source)
        if source=="prior":
            best,via = g.walk(roots)
            assert all(best.get(i,(-1,0))==r[8:10] for i,r in prior.items())
            assert set(via)==set(g.prior_trees[4])
            assert all(g.prior_trees[4][n]==(p,e) for n,(_,p,e) in via.items() if p)
        else:
            best,via = g.checked(source)
        all_dist[source] = best
        other = flipped(g,roots)
        assert {n:z[0] for n,z in via.items()}=={n:z[0] for n,z in other.items()}
        count = Counter()
        for kind,nret,seq in routes(g,roots):
            tip = seq[-1][0]
            line,mid,op,name,_,file = g.nodes[tip]
            assert op=="result" and len(seq)<=25
            assert groups[file,line,name]==[mid]
            j,node,parent,edge,reason = conflicts(seq,via)
            one = int(reason=="kept")
            reverse = int(seq==chain(other,tip))
            assert one==int(seq==chain(via,tip))
            eq = int(len(seq)-1==via[tip][0])
            assert one<=eq and reverse<=eq
            count.update({"kept":one,"reverse":reverse,"equal":eq,"valid":1})
            nodes = " ".join(str(n) for n,e in seq)
            if one:
                seen[source].add((str(mid),kind,str(nret),nodes))
            records.append(dict(issue=k,source=source,mode="3" if source=="log" else "4",
                id=str(mid),kind=kind,returns=str(nret),tip=tip,role=g.roles[mid],production=g.methods[mid][1],
                root=seq[0][0],length=len(seq)-1,distance=via[tip][0],stored=one,reverse=reverse,
                equal=eq,first_step=j,point=node,existing=parent,relation=edge,reason=reason,
                nodes=nodes,edges=" ".join(e for _,e in seq[1:])))
        meta.append(dict(issue=k,source=source,digest=g.ref["digest"],roots=len(roots),visited=len(via),
            returned=sum(e=="return" and g.nodes[n][2]=="result" for n,(d,p,e) in via.items()),
            **{x:count[x] for x in ("kept","reverse","equal","valid")}))
    for source,mode in (("log","3"),("exact","4")):
        old = [(r["id"],r["kind"],r["returns"],r["nodes"]) for r in read(OUT/"witnesses.csv")
               if r["issue"]==k and r["mode"]==mode]
        assert seen[source]==set(old) and len(old)==len(seen[source])
    for i in g.methods:
        values = {a:all_dist[a].get(i,(-1,0)) for a in SOURCES}
        if any(d>=0 for d,_ in values.values()):
            distances.append(dict(issue=k,id=i,role=g.roles[i],**{a:d for a,(d,t) in values.items()},
                **{a+"_node":t for a,(d,t) in values.items()}))
    return records,meta,distances


def select(policy,points):
    for r in points:
        src = r["source"]
        if policy=="prior":
            if src=="prior" and r["stored"]:
                yield r
        elif policy in ("raw_tree","raw_valid"):
            if src in ("log","raw_exact") and (policy=="raw_valid" or r["stored"]):
                yield r
        elif src in ("log","exact") and (policy=="valid" or
                r[{"stored":"stored","reversed":"reverse","equal":"equal"}[policy]]):
            yield r


def run(cache,work,scratch):
    inventory = {r["issue"]:r for r in read(OUT/"candidates.csv") if r["wave"]==W}
    old = {(r["issue"],r["model"],r["arm"]):r for r in read(OUT/"scores.csv") if r["wave"]==W}
    audit,known = reference()
    marks,checks,dist,scores = [],[],[],[]
    for k,rows in batches(W,inventory):
        g = Graph(k,W,cache/W/"dumps",work)
        paths,meta,d = inspect(g)
        marks.extend(paths)
        checks.extend(meta)
        dist.extend(d)
        base,order = bases(cache,W,k,rows,audit[k],known)
        assert inventory.pop(k)["candidate_order"]==order
        eligible = {r[1] for r in rows if r[3]=="1" and r[15]=="0" and r[1].isdigit()}
        assert all((r[2],r[3])==g.methods[int(r[1])] for r in rows if r[1].isdigit())
        for policy in POLICIES:
            sets = tiers(list(select(policy,paths)),eligible)
            for a in ("base",*KINDS):
                mask = np.array([r[1] in sets[a] for r in rows])
                for model,b in base.items():
                    r = record(model,a,promote(b,mask),len(sets[a]))
                    if policy=="stored":
                        assert r["scores"]==old[k,model,a]["scores"]
                    scores.append(dict(issue=k,policy=policy,order=order,pool=len(rows),**r,
                        ids=" ".join(sorted(sets[a],key=int))))
        print(k,len(paths),len(d),flush=True)
        del g
    assert not inventory and len(checks)==40 and len(scores)==1540
    for name,data in (("search",checks),("paths",marks),("scores",scores)):
        path = DEST/(name+".csv")
        if not path.exists():
            write(path,data)
        assert read(path)==[{k:str(v) for k,v in row.items()} for row in data]
    write(scratch/"distances.csv",dist)
    print("VERIFIED",len(marks),len(scores))


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==4
    run(*map(Path,sys.argv[1:]))
