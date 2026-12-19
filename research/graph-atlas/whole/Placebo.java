import java.util.*;

/** Seed perturbations. Keeps graph edges, observation classes and ranking fixed. */
final class Placebo {
    static final int RUNS=199;
    final Whole g;
    final Set<Integer> real=new TreeSet<>();
    final byte[][] table;
    final int[] queue;
    final byte[] dist;
    final boolean[] has;
    final long seed;
    Placebo(Whole g,long seed) {
        this.g=g;this.seed=seed;
        real.addAll(g.logRoots);real.addAll(g.frameRoots);
        table=new byte[g.methods.size()][1+2*RUNS];
        queue=new int[g.nodes.size()];dist=new byte[queue.length];
        has=new boolean[table.length];
    }
    String stratum(Whole.Node n,boolean local) {
        if (n.owner()==0) return null;
        String t=n.op();
        if(t.equals("call")) {
            String name=n.name().toLowerCase(Locale.ROOT);
            if(Whole.LOG.contains(name)) t="log/"+name;
        } else if(!t.equals("throw")) return null;
        return (local?n.path():g.production.get(n.path()).toString())+"\t"+t;
    }
    void measure(int col,int roots,int same) {
        int head=0,tail=roots;
        for(int i=0;i<roots;i++) {
            if(dist[queue[i]]!=0)throw new IllegalStateException("duplicated root");
            dist[queue[i]]=1;
        }
        int reached=0;
        var adj=g.rev;
        while(head<tail) {
            int v=queue[head++];
            var item=g.nodes.get(v);
            int k=item.owner();
            if(dist[v]>1 && k>0 && Whole.EXPR.contains(item.op()) && table[k][col]==0) {
                table[k][col]=(byte)(dist[v]-1);
                has[k]=true;
                reached++;
            }
            if(dist[v]>Whole.CAP)continue;
            for(int e=adj.first(v);e!=0;e=adj.link[e]) {
                int w=adj.to[e];
                if(dist[w]!=0)continue;
                String how=adj.rel[e];
                if(how.equals("voidReceiver")||how.equals("indexedBuffer"))continue;
                queue[tail++]=w;
                dist[w]=(byte)(dist[v]+1);
            }
        }
        for(int i=0;i<tail;i++)dist[queue[i]]=0;
        g.outStream.println("Q\t"+col+"\t"+roots+"\t"+same+"\t"+tail+"\t"+reached);
    }
    void randomized(boolean local) {
        var count=new TreeMap<String,Integer>();
        var candidates=new TreeMap<String,List<Integer>>();
        for(int i:real) {
            var key=stratum(g.nodes.get(i),local);
            count.merge(key,1,Integer::sum);
            candidates.computeIfAbsent(key,unused->new ArrayList<>());
        }
        for(int i=1;i<g.nodes.size();i++) {
            var key=stratum(g.nodes.get(i),local);
            if(key==null)continue;
            var group=candidates.get(key);
            if(group!=null)group.add(i);
        }
        int offset=local?RUNS:0;
        var random=new SplittableRandom(seed+offset);
        int forced=0;
        for(var e:count.entrySet())if(e.getValue()==candidates.get(e.getKey()).size())forced+=e.getValue();
        g.totals.put(local?"forcedLocal":"forcedGlobal",(long)forced);
        for(int j=1;j<=RUNS;j++) {
            int same=0,roots=0;
            for(var entry:count.entrySet()) {
                var group=candidates.get(entry.getKey());
                for(int i=0;i<entry.getValue();i++) {
                    int swap=i+random.nextInt(group.size()-i);
                    Collections.swap(group,i,swap);
                    int k=group.get(i);
                    if(real.contains(k))same++;
                    queue[roots++]=k;
                }
            }
            if(roots!=real.size())throw new IllegalStateException("root count");
            measure(j+offset,roots,same);
        }
    }
    void run() {
        int roots=0;
        for(int i:real)queue[roots++]=i;
        measure(0,roots,roots);
        for(int i=1;i<table.length;i++) if(table[i][0]!=Math.max(0,g.methods.get(i).best[1]))
            throw new IllegalStateException("distance mismatch");
        randomized(false);
        randomized(true);
        var b64=Base64.getEncoder();
        for(int i=1;i<table.length;i++) if(has[i])
            g.outStream.println("Y\t"+i+"\t"+b64.encodeToString(table[i]));
        g.totals.put("placeboSeed",seed);
    }
}
