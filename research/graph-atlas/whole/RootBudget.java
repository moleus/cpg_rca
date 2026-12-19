import java.util.*;

/** In a separate JVM, revisit the original values and receiver traversals with fewer roots. */
final class RootBudget {
    final Whole g;
    final Set<Integer> logs, frames, exact;
    final long totalV,totalR;
    RootBudget(Whole w) {
        g=w;
        logs=new TreeSet<>(g.logRoots);
        frames=new TreeSet<>(g.frameRoots);
        exact=new TreeSet<>(g.exactRoots);
        totalV=g.totals.get("visited_values");
        totalR=g.totals.get("visited_receiver");
    }
    void run() {
        for(int variant=0;variant<4;variant++) {
            g.logRoots.clear();g.frameRoots.clear();
            if(variant!=2)g.logRoots.addAll(logs);
            if(variant==0||variant==2)g.frameRoots.addAll(frames);
            if(variant==3)g.frameRoots.addAll(exact);
            for(int i=1;i<g.methods.size();i++) {
                var m=g.methods.get(i);
                m.best[0]=m.best[1]=-1;m.witness[0]=m.witness[1]=0;
            }
            Whole.Search search=g.search(0);
            g.search(1);
            int seeds=0;
            for(int d:search.dist())if(d==0)seeds++;
            g.outStream.println("B\t"+variant+"\t"+seeds);
            for(int i=1;i<g.methods.size();i++) {
                var m=g.methods.get(i);
                if(m.best[1]<0)continue;
                int v=m.witness[0];
                StringBuilder line=new StringBuilder("H\t"+i+"\t"+m.best[0]+"\t"+m.best[1]);
                if(v!=0) {
                    var path=new ArrayList<Integer>();
                    while(v!=0) {
                        path.add(v);v=search.prev()[v];
                        if(path.size()>25)throw new IllegalStateException();
                    }
                    int r=path.getLast();
                    var origin=g.nodes.get(r);
                    int flags=(logs.contains(r)?1:0)+(frames.contains(r)?2:0)+(exact.contains(r)?4:0);
                    if(flags==0||path.size()!=m.best[0]+1)throw new IllegalStateException();
                    line.append("\t").append(flags).append("\t").append(origin.owner()).append("\t").append(origin.line());
                    line.append("\t").append(g.nodes.get(path.getFirst()).op());
                    line.append("\t").append(g.nodes.get(path.getFirst()).name()).append("\t");
                    for(int j=0;j<path.size()-1;j++){
                        if(j>0)line.append(",");
                        line.append(search.how()[path.get(j)]);
                    }
                }
                g.outStream.println(line);
            }
        }
        g.totals.put("visited_values",totalV);
        g.totals.put("visited_receiver",totalR);
    }
}
