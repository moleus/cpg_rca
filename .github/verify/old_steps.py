import os, sys, time, resource, pickle, glob
os.environ["BENCH_VIEW"]="line"
R="old/research"
sys.path[:0]=[R+"/flow",R+"/scale"]
sys.setrecursionlimit(20000)
import gc
import bench
from snapshot import Snapshot
from flowgraph import FlowGraph
import flowgraph, prune
store=bench.Store(glob.glob("packs/*.zip"),10**9)
store.fresh()
for name in sys.argv[1:]:
    b=store.bug(name)
    src=[store.source(s) for _,s in b["files"]]
    t=time.process_time(); 
    parsed=[bench.parse_file(d) for d in src]; t1=time.process_time(); print(name,"files",len(src),"KB",sum(map(len,src))>>10,"parse %.2f"%(t1-t))
    gc.disable()
    t=time.process_time()
    snap=Snapshot([(p,f[0]) for (p,_),f in zip(b["files"],parsed)]); snap.build(False); t2=time.process_time(); print("snapshot %.2f"%(t2-t))
    marks=[]
    for n in ("guess_supertypes","keep_callbacks","open_libraries"):
        def wrap(n=n,f=getattr(FlowGraph,n)):
            def g(self,*a):
                s=time.process_time(); r=f(self,*a); marks.append((n,s,time.process_time())); return r
            return g
        setattr(FlowGraph,n,wrap())
    s=time.process_time(); g=FlowGraph(snap,[f[1] for f in parsed]); e=time.process_time()
    print("graph %.2f"%(e-s), "resolve %.2f"%(marks[0][1]-s), [(n,round(b-a,2)) for n,a,b in marks], "rest %.2f"%(e-marks[-1][2]))
    x=bench.opened(store,name)
    s=time.process_time(); c=x.graph.slice(x.starts,x.known,barred=x.barred); e=time.process_time(); print("slice %.2f"%(e-s), len(c), "of", x.snap.n, "nodes", len(x.graph.best), "exhausted", x.graph.exhausted)
    s=time.process_time(); x.graph.silent(); e=time.process_time(); print("silent %.2f"%(e-s))
    s=time.process_time(); k=bench.pruned(x,10); e=time.process_time(); print("prune %.2f"%(e-s), len(k))
    s=time.process_time(); k=bench.pruned(x,30); e=time.process_time(); print("prune again %.2f"%(e-s), len(k))
    print("MB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss>>10, flush=True)
