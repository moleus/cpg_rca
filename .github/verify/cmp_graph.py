"""NAME: compare targets, groups and callers of the old and the new graph"""
from common import *
os.environ["BENCH_VIEW"]="line"
import bench, collections
from benchmarks.defects4j.packs import Packs, Bug
name=sys.argv[1]
store=bench.Store(ZIPS,10**9); store.fresh(); x=bench.opened(store,name); o=x.graph; s=x.snap
packs=Packs(ZIPS); b=Bug(packs,name); g=b.graph; p=b.project
lab=lambda m: f"{p.label(m)}:{p.methods[m].start}"
print("methods",s.n,len(p.methods))
n=0
for m in range(s.n):
    a=[list(t) for t in s.targets_of.get(m,[])]; c=[list(t) for t in g.targets.of_method[m]]
    if [sorted(t) for t in a]!=[sorted(t) for t in c]:
        for i,(q,w) in enumerate(zip(a,c)):
            if sorted(q)!=sorted(w):
                n+=1
                if n<8: print("TARGETS",lab(m),i,p.values[m].calls.get(i) and p.values[m].calls[i][:2],p.values[m].calls[i].line,"old",[lab(t) for t in q][:4],len(q),"new",[lab(t) for t in w][:4],len(w))
print("calls that differ",n,"open",len(o.open^g.targets.open))
gs=lambda gr,ids: sorted(tuple(sorted(gr[i])) for i in ids)
n=0
for k in set(o.lib)|set(g.library.run_by_call):
    a=gs(o.groups,o.lib.get(k,())); c=gs(g.groups.methods,g.library.run_by_call.get(k,()))
    if a!=c:
        n+=1
        if n<6:
            call=p.values[k[0]].calls[k[1]]
            print("LIB",lab(k[0]),k[1],call.name,call.receiver,call.arg_shapes,call.line,"only old",[[lab(t) for t in y][:3] for y in a if y not in c][:3],"only new",[[lab(t) for t in y][:3] for y in c if y not in a][:3])
print("library calls that differ",n)
n=0
for m in range(s.n):
    a=gs(o.groups,o.hidden.get(m,())); c=gs(g.groups.methods,g.library.run_by_language[m])
    if a!=c:
        n+=1
        if n<4: print("LANG",lab(m),[y for y in a if y not in c][:2],[y for y in c if y not in a][:2])
print("language",n,"implicit",{k:v for k,v in o.implicit.items() if v}=={k:v for k,v in g.calls.implicit.items() if v},"enters",o.enters==g.library.enters,"inner",{k:sorted(v) for k,v in o.inner.items()}=={k:sorted(v) for k,v in g.library.callbacks.items()})
new=collections.defaultdict(set); old=collections.defaultdict(set)
for pl,cs in g.changes.items():
    for c in cs: new[tuple(pl)[:2]+(pl.kind,)].add((c.method,c.is_content,len(c.sources),c.conditions))
for pl,cs in o.writers.items():
    for c in cs: old[pl+("field",)].add((c[0],len(c)>3,len(c[1]),c[2]))
for pl,cs in o.changed.items():
    for c in cs: old[pl+("variable",)].add((c[0],len(c)>3,len(c[1]),c[2]))
d=[k for k in set(old)|set(new) if old[k]!=new[k]]
print("changes that differ",len(d),[(k,[lab(z[0]) for z in old[k]-new[k]],[lab(z[0]) for z in new[k]-old[k]]) for k in d[:5]])
print("raises differ",[lab(m) for m in o.raise_memo if g.raises(m)!=o.raise_memo[m]][:5])
