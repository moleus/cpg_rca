import java.util.*;

/** Factorial relation switches and endpoint permutations, isolated from the main replay. */
final class Factor {
    static final int RUNS=99, FIRST=16, DIM=FIRST+2*RUNS;
    final Whole g;
    final Whole.Edges a;
    final int[] producer,queue;
    final byte[] bits,d;
    final byte[][] table;
    final long seed;
    int roots;
    Factor(Whole graph) {
        this.g=graph; a=g.rev;
        table=new byte[g.methods.size()][];
        producer=Arrays.copyOf(a.to,a.count+1);
        bits=new byte[a.count+1];
        for(int i=1;i<=a.count;i++) bits[i]=bit(a.rel[i]);
        queue=new int[g.nodes.size()]; d=new byte[queue.length];
        var from=new TreeSet<Integer>(g.logRoots);
        from.addAll(g.frameRoots);
        for(int id:from)queue[roots++]=id;
        seed=g.randomSeed ^ 0x7ab5e4d7b40eaa12L;
    }
    static byte bit(String kind) {
        return switch(kind) {
            case "argument","return","yield" -> 1;
            case "load","store" -> 2;
            case "control","condition" -> 4;
            case "receiver","unresolvedReceiver" -> 8;
            case "voidReceiver","indexedBuffer" -> 16;
            case "assign","dimension","element","exception","index","operand","option","transform","use" -> 0;
            default -> throw new IllegalStateException(kind);
        };
    }
    void traverse(int col,int mask,int changed) {
        int head=0,tail=roots,hits=0;
        for(int i=0;i<roots;i++)d[queue[i]]=1;
        while(head<tail) {
            int v=queue[head++];
            var item=g.nodes.get(v);
            int k=item.owner();
            if(d[v]>1 && k>0 && Whole.EXPR.contains(item.op())) {
                if(table[k]==null)table[k]=new byte[DIM];
                if(table[k][col]==0) {
                    table[k][col]=(byte)(d[v]-1);
                    hits++;
                }
            }
            if(d[v]>Whole.CAP)continue;
            for(int e=a.first(v);e!=0;e=a.link[e]) {
                int w=producer[e];
                if(d[w]!=0 || (bits[e]&mask)!=bits[e])continue;
                queue[tail++]=w;
                d[w]=(byte)(d[v]+1);
            }
        }
        for(int j=0;j<tail;j++)d[queue[j]]=0;
        g.outStream.println("I\t"+col+"\t"+changed+"\t"+tail+"\t"+hits);
    }
    String key(Whole.Node n,boolean files) {
        return files?n.path():String.valueOf(g.production.get(n.path()));
    }
    record Stratum(String kind,String fromOp,String toOp,String fromScope,String toScope) {}
    static final class Slots {
        int n=0;
        int[] edge=new int[4];
        void append(int value) {
            if(n==edge.length)edge=Arrays.copyOf(edge,2*n);
            edge[n++]=value;
        }
    }
    void shuffled(boolean files) {
        int count=0,movable=0;
        var groups=new LinkedHashMap<Stratum,Slots>();
        for(int v=1;v<queue.length;v++) {
            for(int e=a.first(v);e!=0;e=a.link[e]) {
                String kind=a.rel[e];
                if(bits[e]!=1 && bits[e]!=2 || kind.equals("yield"))continue;
                var src=g.nodes.get(a.to[e]);
                var dst=g.nodes.get(v);
                var group=new Stratum(kind,src.op(),dst.op(),key(src,files),key(dst,files));
                groups.computeIfAbsent(group,k->new Slots()).append(e);
                count++;
            }
        }
        var batches=new ArrayList<Slots>();
        for(var s:groups.values()) {
            for(int i=1;i<s.n;i++) if(a.to[s.edge[0]]!=a.to[s.edge[i]]) {
                batches.add(s);
                movable+=s.n;
                break;
            }
        }
        int start=FIRST+(files?0:RUNS);
        var random=new SplittableRandom(seed+start);
        for(int col=start;col<start+RUNS;col++) {
            int changes=0;
            for(var s:batches) {
                for(int i=0;i<s.n;i++) {
                    int j=random.nextInt(i+1);
                    int ei=s.edge[i],ej=s.edge[j];
                    producer[ei]=producer[ej];
                    producer[ej]=a.to[ei];
                }
                for(int i=0;i<s.n;i++) {
                    int e=s.edge[i];
                    if(a.to[e]!=producer[e])changes++;
                }
            }
            traverse(col,15,changes);
        }
        for(var s:batches)for(int j=0;j<s.n;j++)producer[s.edge[j]]=a.to[s.edge[j]];
        g.outStream.println("J\t"+start+"\t"+count+"\t"+movable+"\t"+roots+"\t"+seed);
    }
    void run() {
        for(int i=0;i<FIRST;i++)traverse(i,i,0);
        for(int i=1;i<table.length;i++) {
            for(int mode=0;mode<2;mode++) {
                int actual=table[i]==null?0:table[i][7+8*mode];
                if(actual!=Math.max(0,g.methods.get(i).best[mode]))throw new IllegalStateException("mismatch");
            }
        }
        shuffled(true);
        shuffled(false);
        for(int i=1;i<table.length;i++)if(table[i]!=null) {
            for(int j=0;j<16;j++)if(table[i][j]>0)
                for(int b=1;b<=8;b*=2) {
                    int larger=table[i][j|b];
                    if(larger==0||larger>table[i][j])throw new IllegalStateException("non-monotone path");
                }
            g.outStream.println("U\t"+i+"\t"+HexFormat.of().formatHex(table[i]));
        }
    }
}
