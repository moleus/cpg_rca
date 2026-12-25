from common import *
import time, resource, gc, cProfile, pstats
from benchmarks.defects4j.packs import Packs, Bug
from benchmarks.defects4j import experiment as e
from src.javagraph import reading, graph as G, calls, library, types, project as P, syntax, values
from src.javagraph.dependence import Dependences
from src.javagraph.walk import Walk
from src.javagraph.pruning import Pruning
name,what=sys.argv[1],(sys.argv[2:] or [""])[0]
packs=Packs(ZIPS); rec=packs.record(name); src=[packs.source(s) for _,s in rec["files"]]
T=time.process_time
def step(label,f):
    if label==what:
        pr=cProfile.Profile(); pr.enable(); r=f(); pr.disable(); pstats.Stats(pr).sort_stats("tottime").print_stats(18); return r
    t=T(); r=f(); print(f"{label:12s}{T()-t:7.2f}"); return r
if what!="nogc": pass
parsed=step("parse",lambda:[reading.parse(d) for d in src]) if what in("","parse") else [packs.parsed(s) for _,s in rec["files"]]
gc.disable()
p=step("project",lambda:P.Project([(path,*f) for (path,_),f in zip(rec["files"],parsed)]))
marks={}
class Timed(G.Graph): pass
orig={}
for mod,cls in ((G,"Calls"),(G,"Library")):
    c=getattr(mod,cls)
    def wrap(c=c,cls=cls):
        def make(*a):
            t=T(); r=c(*a); marks[cls]=T()-t; return r
        return make
    setattr(mod,cls,wrap())
g=step("graph",lambda:G.Graph(p)); print("   ",{k:round(v,2) for k,v in marks.items()})
b=Bug(packs,name); g=b.graph
d=Dependences(g,ignored_callers=b.other_tests)
w=step("walk",lambda:Walk(d,b.starts)); print("    methods",len(w.cost),"of",len(b.project.methods),"nodes",len(w.best),"popped<=40",sum(c<=40 for c in w.best.values()),"edges",sum(len(ns) for n in d._edges.values() for _,ns in n[0]))
step("walk again",lambda:Walk(d,b.starts))
step("forgotten",w.forgotten)
pr=step("pruning",lambda:Pruning(g))
step("prune 10",lambda:e.kept_methods(b,pr,10)); step("prune 30",lambda:e.kept_methods(b,pr,30))
step("table",lambda:e.table(b,"x"))
print("MB",resource.getrusage(resource.RUSAGE_SELF).ru_maxrss>>10)
