import java.util.*;
import java.util.function.IntUnaryOperator;

final class PathMass {
    static final double STEP=0.85, TOL=1e-10;
    record Result(int seeds, int reached, int owners, int steps, double residual, double saved,
                  double stopped, double[] credit) {}

    static boolean allowed(String label) {
        return !label.equals("voidReceiver") && !label.equals("indexedBuffer");
    }
    static int[] reachable(int size, Set<Integer> seeds, Whole.Edges[] adj) {
        int[] queue=new int[size];
        int n=0;
        boolean[] seen=new boolean[size];
        for (int id:seeds) {
            if (id<=0 || id>=size) throw new IllegalArgumentException("seed");
            seen[id]=true;
            queue[n++]=id;
        }
        for (int i=0;i<n;i++) {
            for (Whole.Edges a:adj) for (int e=a.first(queue[i]);e!=0;e=a.link[e]) {
                int w=a.to[e];
                if (!seen[w] && allowed(a.rel[e])) {
                    seen[w]=true;
                    queue[n++]=w;
                }
            }
        }
        return Arrays.copyOf(queue,n);
    }
    static Result walk(Whole g, boolean calls, Set<Integer> seeds) {
        Whole.Edges[] adj=calls?new Whole.Edges[]{g.forward,g.callers}:new Whole.Edges[]{g.rev};
        int size=calls?g.methods.size():g.nodes.size();
        return walk(size,g.methods.size(),v -> calls?v:
            (Whole.EXPR.contains(g.nodes.get(v).op())?g.nodes.get(v).owner():0),seeds,adj);
    }
    static Result walk(int size, int methods, IntUnaryOperator who, Set<Integer> seeds, Whole.Edges... adj) {
        int[] nodes=reachable(size,seeds,adj);
        int[] degree=new int[nodes.length], owner=new int[nodes.length];
        BitSet owners=new BitSet();
        for (int i=0;i<nodes.length;i++) {
            int v=nodes[i];
            owner[i]=who.applyAsInt(v);
            if (owner[i]>0) owners.set(owner[i]);
            for (Whole.Edges a:adj) for (int e=a.first(v);e!=0;e=a.link[e])
                if (allowed(a.rel[e])) degree[i]++;
        }
        double[] credit=new double[methods];
        double[] now=new double[size], next=new double[size];
        for (int id:seeds) now[id]=1.0/seeds.size();
        double initial=seeds.isEmpty()?0:1, left=initial, kept=0, lost=0;
        int steps=0;
        while (left>TOL) {
            left=0;
            for (int i=0;i<nodes.length;i++) {
                int v=nodes[i];
                double mass=now[v];
                if (mass==0) continue;
                now[v]=0;
                kept+=(1-STEP)*mass;
                if (owner[i]>0) credit[owner[i]]+=(1-STEP)*mass;
                if (degree[i]==0) {lost+=STEP*mass;continue;}
                double share=STEP*mass/degree[i];
                for (Whole.Edges a:adj) for (int e=a.first(v);e!=0;e=a.link[e]) {
                    if (allowed(a.rel[e])) next[a.to[e]]+=share;
                }
                left+=STEP*mass;
            }
            double[] swap=now;
            now=next;
            next=swap;
            steps++;
        }
        if (!Double.isFinite(kept+lost+left) || Math.abs(kept+lost+left-initial)>1e-8)
            throw new IllegalStateException("mass balance");
        return new Result(seeds.size(),nodes.length,owners.cardinality(),steps,left,kept,lost,credit);
    }
    static void report(Whole g, String name, boolean calls, Set<Integer> seeds) {
        Result r=walk(g,calls,seeds);
        g.outStream.println("Q\t"+name+"\t"+r.seeds()+"\t"+r.reached()+"\t"+r.owners()+
            "\t"+r.steps()+"\t"+r.residual()+"\t"+r.saved()+"\t"+r.stopped());
        for (int i=1;i<r.credit().length;i++) {
            long q=Math.round(r.credit()[i]*1e10);
            if (q>0) g.outStream.println("J\t"+name+"\t"+i+"\t"+q);
        }
    }
    static void run(Whole g) {
        Set<Integer> exact=new TreeSet<>(g.logRoots);
        exact.addAll(g.exactRoots);
        Set<Integer> wide=new TreeSet<>(g.logRoots);
        wide.addAll(g.frameRoots);
        report(g,"exact",false,exact);
        report(g,"wide",false,wide);
        report(g,"call",true,new TreeSet<>(g.active));
    }
}
