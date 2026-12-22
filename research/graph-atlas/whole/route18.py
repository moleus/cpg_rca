"""Standalone structural diagnostics on the four closed intake 18 subjects."""
import sys
from collections import defaultdict,deque
from pathlib import Path

from route_graph import BLOCKED, EXPR, EXTRAS, Graph, chain
from routes_extract import RESULTS, read, write

SUBJECTS = {"FOP-3129":8036,"TUSCANY-1939":8008,"TUSCANY-2229":13945,"ACE-307":1556}
MODES = ("log","exact","values","receiver",*EXTRAS)
OUT = RESULTS/"route18"


def production(g):
    allowed = {i for i,(_,prod) in g.methods.items() if prod=="1"}
    d = {i:0 for i in allowed if g.roles[i]}
    q = deque(d)
    while q:
        i = q.popleft()
        for m,_ in g.outgoing.get(i,[])+g.incoming.get(i,[]):
            if m in allowed and m not in d:
                d[m]=d[i]+1
                q.append(m)
    return d


def full(g,mode):
    best,via = g.checked(mode)
    values = mode in ("values","deep_values")
    deep,paths = g.walk(g.roots(mode),None,values)
    assert all(deep[i]==r for i,r in best.items())
    return best,via,deep,paths


def at_change(i,m,ln):
    if i==8036 and m==i:
        if 560<=ln<=570:
            return "inside"
        if ln in (614,615):
            return "flank"
    return ""


def hops(g,i,mode,via,tip,tables):
    seq = chain(via,tip)
    blocked = BLOCKED|({"receiver","unresolvedReceiver"} if mode=="deep_values" else set())
    for step,(point,edge) in enumerate(seq):
        ln,m,op,_,decl,_ = g.nodes[point]
        alternatives = []
        if step:
            prev = seq[step-1][0]
            alternatives = [(v,rel) for v,rel in g.rev[prev] if rel==edge]
            assert (point,edge) in alternatives and edge not in blocked
            if len(alternatives)>1:
                for v,rel in sorted(alternatives):
                    l,j,o,_,d,_ = g.nodes[v]
                    tables["branches"].append(dict(issue=g.k,mode=mode,step=step,prev=prev,edge=rel,
                        selected=int(v==point),node=v,method=j,line=l,op=o,decl=d))
        tables["hops"].append(dict(issue=g.k,mode=mode,step=step,node=point,method=m,line=ln,op=op,
            decl=decl,edge=edge,choices=len(alternatives),change=at_change(i,m,ln)))
    return seq


def trace(g,i,tables):
    b = g.method_walk()
    prod = production(g)
    seq = chain(b,i)
    origins = {m for m,x in g.roles.items() if x}
    assert seq[0][0] in origins
    for m in sorted(origins|{j for j,s in g.sites.items() if s}):
        tables["roots"].append(dict(issue=g.k,method=m,role=g.roles[m],
            observed=" ".join(map(str,sorted(g.sites[m]))),
            **{name:sum(g.nodes[q][1]==m for q in getattr(g,name)) for name in ("log","frame","exact","raw","calls")}))
    for mode in MODES:
        best,via,deep,paths = full(g,mode)
        d0 = best.get(i,(-1,0))[0]
        dist,tip = deep.get(i,(-1,0))
        owner = [n for n in paths if g.nodes[n][1]==i]
        assert bool([n for n in owner if paths[n][0] and g.nodes[n][2] in EXPR])==bool(tip)
        blocked = BLOCKED|({"receiver","unresolvedReceiver"} if mode in ("values","deep_values") else set())
        assert not any(j not in paths for q in paths for j,rel in g.rev.get(q,()) if rel not in blocked)
        tables["coverage"].append(dict(issue=g.k,method=i,mode=mode,roots=len(g.roots(mode)),visited=len(via),
            distance=d0,uncapped=len(paths),depth=max((r[0] for r in paths.values()),default=0),
            target_nodes=len(owner),uncapped_distance=dist,tip=tip,bothcall=len(seq)-1,production_call=prod.get(i,-1)))
        if mode=="deep_receiver":
            for step,(m,rel) in enumerate(seq):
                sites = []
                if step:
                    start,end = seq[step-1][0],m
                    if rel=="caller":
                        start,end = end,start
                    sites = [n for j,n in g.outgoing[start] if j==end]
                    assert sites
                tables["methods"].append(dict(issue=g.k,step=step,method=m,production=g.methods[m][1],
                    edge=rel,sites=" ".join(map(str,sites)),lines=" ".join(str(g.nodes[n][0]) for n in sites),
                    reached_sites=sum(n in paths for n in sites),distance=deep.get(m,(-1,0))[0],
                    nodes=sum(g.nodes[n][1]==m for n in paths)))
            if i==13945:
                for n,node in enumerate(g.nodes[1:],1):
                    l,m,op,_,decl,_ = node
                    if (m==4845 and l in (321,332,346)) or (m==i and l in (171,196,222)):
                        tables["container"].append(dict(issue=g.k,node=n,method=m,line=l,op=op,decl=decl,
                            reached=int(n in paths),parents=" ".join(str(j) for j,_ in g.rev[n]),
                            edges=" ".join(rel for _,rel in g.rev[n])))
        if i==8036 and mode=="deep_values":
            assert d0==dist==53
            s = hops(g,i,mode,paths,tip,tables)
            assert all(not at_change(i,*g.nodes[n][1::-1]) for n,_ in s)
            assert s[-2][0]==170295 and s[-1][0]==171195
            # A different final argument can have exactly the same shortest distance.
            last = [(q,g.nodes[q][0]) for q,rel in g.rev[s[-2][0]] if rel=="argument"]
            assert sorted(l for _,l in last)==[557,567,606,704]
            for q,l in last:
                assert g.nodes[q][1]==i and paths[q][0]==53 and paths[q][1:]==(170295,"argument")
                assert chain(paths,q)[:-1]==s[:-1]
            for n,node in enumerate(g.nodes[1:],1):
                l,m,op,_,decl,_ = node
                if at_change(i,m,l):
                    tables["contact"].append(dict(issue=g.k,node=n,method=m,line=l,op=op,decl=decl,
                        change=at_change(i,m,l),on_path=int(any(n==q for q,_ in s)),depth=paths.get(n,(-1,))[0]))
        if i==8008 and mode in ("raw_exact","raw_methods"):
            assert (d0,dist)==((-1,30) if mode=="raw_exact" else (21,21))
            hops(g,i,mode,paths,tip,tables)
        if i in (1556,13945):
            assert not owner


def run(dumps,work):
    tables = defaultdict(list)
    assert {r["issue"] for r in read(RESULTS/"eighteenth/evaluation/edits.csv")}==set(SUBJECTS)
    for k,i in SUBJECTS.items():
        g = Graph(k,"eighteenth",dumps,work)
        trace(g,i,tables)
        print(k,i,len(g.methods),flush=True)
        del g
    for name in ("roots","coverage","hops","branches","methods","container","contact"):
        write(OUT/(name+".csv"),tables[name])


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==3
    run(*map(Path,sys.argv[1:]))
