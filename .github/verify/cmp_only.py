from common import *
import math, types
os.environ["BENCH_VIEW"]="line"
import bench, flowgraph
flowgraph.math=types.SimpleNamespace(log2=lambda n: round(math.log2(n)*2**38)/2**38)
from benchmarks.defects4j.packs import Packs, Bug
from benchmarks.defects4j import experiment as e
from src.javagraph.dependence import Dependences
from src.javagraph.pruning import Pruning
from src.javagraph.walk import Walk
name,share=sys.argv[1],int(sys.argv[2])
store=bench.Store(ZIPS,10**9); store.fresh(); x=bench.opened(store,name); g=x.graph
packs=Packs(ZIPS); b=Bug(packs,name); d=Dependences(b.graph,ignored_callers=b.other_tests); pr=Pruning(b.graph)
g.slice(x.starts,x.known,barred=x.barred); Walk(d,b.starts)
kept=bench.pruned(x,share)
only=kept|x.seen|x.tests|x.parts
new_only=e.kept_methods(b,pr,share)|{b.failing}|b.tests|{m for ms in b.graph.calls.implicit.values() for m in ms}
print("only equal",only==new_only, len(only))
old=g.slice(x.starts,x.known,barred=x.barred,only=only); w=Walk(d,b.starts,only=new_only)
diff=sorted((min(old.get(m,99),w.cost.get(m,99)),m) for m in set(old)|set(w.cost) if abs(old.get(m,99)-w.cost.get(m,99))>1e-9)
print(name,share,"differ",len(diff),"raises",[b.project.label(m) for m in g.raise_memo if g.raise_memo[m]!=b.graph.raises(m)][:5],"fills",sum(g.change_memo[k]!=b.graph.fills(*k) for k in g.change_memo))
for c,m in diff[:5]:
    print(" ",b.project.label(m),b.project.path(m),b.project.methods[m].start,"old",old.get(m),"new",w.cost.get(m))
    n=[n for n in g.best if n[0] not in "FHGKP" and n[1]==m]
    if n: print("    OLD",[(q,round(g.best[q],2)) for q in g.why(min(n,key=lambda q:g.best[q]))][-8:])
    print("    NEW",[(q[0],*q[1:],round(w.best[d.id_of(q)],2)) for q in w.path({m})][-8:])
