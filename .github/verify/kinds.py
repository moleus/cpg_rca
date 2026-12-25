from common import *
import collections, time
from benchmarks.defects4j.packs import Packs, Bug
from src.javagraph.dependence import Dependences
from src.javagraph.walk import Walk
packs=Packs(ZIPS)
for name in sys.argv[1:]:
    b=Bug(packs,name); d=Dependences(b.graph,ignored_callers=b.other_tests); t=time.process_time(); w=Walk(d,b.starts); print(name,"walk %.2f"%(time.process_time()-t))
    nodes,edges=collections.Counter(),collections.Counter()
    for n,(ns,_) in d._edges.items():
        nodes[d.nodes[n][0]]+=1; edges[d.nodes[n][0]]+=sum(len(x) for _,x in ns)
    print("  ",[(k,nodes[k],e) for k,e in edges.most_common()])
    g=b.graph.groups; print("   groups",len(g.methods),"members",sum(map(len,g.methods)),"bundles",len(g.bundles),"calls in them",sum(map(len,g.bundles)),"group-bundle links",sum(map(len,g.bundles_of)),
        "group-call links",sum(len(g.bundles[b]) for bs in g.bundles_of for b in bs))
    shared=collections.Counter(len(x) for x in g.bundles); print("   size of bundles",shared.most_common(6),"groups per bundle",collections.Counter(len(k) for k in g._bundle_ids).most_common(8))
