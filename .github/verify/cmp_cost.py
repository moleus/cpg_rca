from common import *
os.environ["BENCH_VIEW"]="line"
import bench, importlib
from benchmarks.defects4j.packs import Packs, Bug
from src.javagraph.dependence import Dependences
from src.javagraph.walk import Walk
name=sys.argv[1]
store=bench.Store(ZIPS,10**9); store.fresh(); x=bench.opened(store,name); old=x.graph.slice(x.starts,x.known,barred=x.barred)
packs=Packs(ZIPS); b=Bug(packs,name); d=Dependences(b.graph,ignored_callers=b.other_tests); w=Walk(d,b.starts)
print("exhausted",x.graph.exhausted,len(old),len(w.cost))
diff=sorted((min(old.get(m,99),w.cost.get(m,99)),m) for m in set(old)|set(w.cost) if abs(old.get(m,99)-w.cost.get(m,99))>1e-6)
print(len(diff))
for c,m in diff[:4]:
    print(b.project.label(m),b.project.path(m),"old",old.get(m),"new",w.cost.get(m))
    n=[n for n in x.graph.best if n[0] not in "FHGKP" and n[1]==m]
    if n: print("  OLD",[(q,round(x.graph.best[q],2)) for q in x.graph.why(min(n,key=lambda q:x.graph.best[q]))][-7:])
    print("  NEW",[(q,round(w.best[d.id_of(q)],2)) for q in w.path({m})][-7:])
