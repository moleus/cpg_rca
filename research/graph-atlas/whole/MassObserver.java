import com.sun.source.tree.CompilationUnitTree;
import java.io.*;
import java.util.*;
import java.nio.charset.StandardCharsets;

// Diagnostic only. One strongest inverse-degree path per method, with the
// same damping and uniform start as the summed walk. No target IDs.
final class MassObserver {
    record Entry(int node,double weight) {}
    static void view(Whole g, PrintStream out, String name, boolean calls, Set<Integer> seeds) {
        Whole.Edges[] adj = calls ? new Whole.Edges[]{g.forward,g.callers}:new Whole.Edges[]{g.rev};
        double[] best=new double[calls?g.methods.size():g.nodes.size()], leaders=new double[g.methods.size()];
        var queue=new PriorityQueue<Entry>(Comparator.comparingDouble(Entry::weight).reversed());
        for(int i:seeds) {
            best[i]=1.0/seeds.size();
            queue.add(new Entry(i,best[i]));
        }
        int reached=0;
        while(!queue.isEmpty()) {
            var next=queue.poll();
            int v=next.node();
            if(best[v]!=next.weight())continue;
            reached++;
            int m=calls?v:Whole.EXPR.contains(g.nodes.get(v).op())?g.nodes.get(v).owner():0;
            if(m>0)leaders[m]=Math.max(leaders[m],best[v]*(1-PathMass.STEP));
            int degree=0;
            for(var a:adj)for(int e=a.first(v);e!=0;e=a.link[e])
                if(PathMass.allowed(a.rel[e]))degree++;
            if(degree==0)continue;
            double share=best[v]*PathMass.STEP/degree;
            for(var a:adj)for(int e=a.first(v);e!=0;e=a.link[e]) {
                int t=a.to[e];
                if(PathMass.allowed(a.rel[e]) && share>best[t]) {
                    best[t]=share;
                    queue.add(new Entry(t,share));
                }
            }
        }
        out.println("B\t"+name+"\t"+reached);
        for(int i=1;i<leaders.length;i++) if(leaders[i]>0)
            out.println("V\t"+name+"\t"+i+"\t"+leaders[i]);
    }

    static void run(Whole g,List<CompilationUnitTree> files) throws IOException {
        try(var out=new PrintStream(new BufferedOutputStream(new FileOutputStream(
                System.getenv("MASS_SIDE"))),false,StandardCharsets.UTF_8)) {
            var starts=new TreeSet<>(g.logRoots);
            starts.addAll(g.exactRoots);
            view(g,out,"exact",false,starts);
            starts=new TreeSet<>(g.logRoots);
            starts.addAll(g.frameRoots);
            view(g,out,"wide",false,starts);
            view(g,out,"call",true,new TreeSet<>(g.active));
            var scan=new CollectionOrigins(g,new TreeSet<>(g.active));
            for(var u:files)scan.scan(u,0);
            scan.emit(out);
            out.println("END\t"+(g.methods.size()-1));
            if(out.checkError())throw new IOException("side output");
        }
    }
}
