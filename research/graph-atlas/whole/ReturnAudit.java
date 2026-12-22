import java.io.*;
import java.util.*;
import java.nio.charset.StandardCharsets;

/** Separate, anonymous observer after all original searches. */
final class ReturnAudit {
    static void run(Alternatives g) {
        if(g.missing!=0 || g.mismatch!=0 || g.arguments!=g.totals.getOrDefault("edge_argument",0L)
            || g.returns!=g.totals.getOrDefault("edge_return",0L))throw new IllegalStateException("shortcut");
        try(var out=new PrintStream(new BufferedOutputStream(new FileOutputStream(
                System.getenv("RETURN_SIDE"))),false,StandardCharsets.UTF_8)) {
            var seeds=new TreeSet<>(g.logRoots);
            seeds.addAll(g.frameRoots);
            out.println("CHECK\t"+g.arguments+"\t"+g.returns+"\t"+seeds.size());
            for(int view=0;view<3;view++) {
                Alternatives.Walk walk=new Alternatives.Walk(g.rev,g.nodes.size(),seeds,false,view>0,view==2);
                boolean[] seen=new boolean[g.methods.size()];
                int total=0;
                for(int idx=0;idx<walk.tail;idx++) {
                    int key=walk.queue[idx],v=key>>1;
                    var node=g.nodes.get(v);
                    int id=node.owner();
                    if(walk.parent[key]<0 || id==0 || seen[id] || !Whole.EXPR.contains(node.op()))continue;
                    seen[id]=true;
                    total++;
                    int[] info=walk.describe(g.rev,key,null);
                    if(view!=0 && (info[1]&4)!=0)throw new IllegalStateException("invalid alternative");
                    var method=g.methods.get(id);
                    if(view==0 && (method.best[1]!=(info[0]>Whole.CAP?-1:info[0]) ||
                        method.witness[1]!=(info[0]>Whole.CAP?0:v)))throw new IllegalStateException("legacy");
                    StringBuilder b=new StringBuilder("PATH\t"+view+"\t"+id+"\t"+info[0]+"\t"+info[1]);
                    for(int t=key;t!=-1;t=walk.parent[t]) {
                        int e=walk.edge[t],site=g.siteByEdge.getOrDefault(e,0);
                        var current=g.nodes.get(t>>1);
                        b.append('\t').append(t>>1).append(':').append(current.owner()).append(':')
                            .append(current.line()).append(':').append(e==0?"seed":g.rev.rel[e]).append(':')
                            .append(site).append(':').append(site>0?g.nodes.get(site).owner():0).append(':')
                            .append(site>0?g.nodes.get(site).line():0);
                    }
                    out.println(b);
                }
                if(view==0)for(int j=1;j<seen.length;j++)
                    if(!seen[j] && g.methods.get(j).best[1]>=0)throw new IllegalStateException("missing");
                out.println("END\t"+view+"\t"+walk.tail+"\t"+total);
            }
            if(out.checkError())throw new IOException("side output");
        } catch(IOException e) {throw new UncheckedIOException(e);}
    }
}
