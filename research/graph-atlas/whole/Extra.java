import java.util.*;

/** Additional traversals only. No changes to the graph or the original distances. */
final class Extra {
    final Whole g;
    final Whole.Seeds seeds;
    final List<int[]> columns=new ArrayList<>();
    final List<String> names=new ArrayList<>();
    final Set<Integer> rawCalls=new HashSet<>(), rawLines=new HashSet<>();

    Extra(Whole g,Whole.Seeds seeds) {this.g=g;this.seeds=seeds;}

    static String stem(String path) {return path.substring(path.lastIndexOf('/')+1,path.length()-5);}
    static String key(Whole.Method m) {return stem(m.key.path())+"\t"+m.key.name();}
    void stat(String k, long value) {g.totals.put("extra_"+k,value);}

    // Resolve each distinct stem, name and line to at most one declaration.
    void observed() {
        var index=new HashMap<String,List<Whole.Method>>();
        for (Whole.Method m:g.methods) if (m!=null)
            index.computeIfAbsent(key(m),k->new ArrayList<>()).add(m);
        var sites=new HashMap<Integer,Set<Integer>>();
        int ambiguous=0, absent=0, unique=0;
        for (String line:g.observed) {
            int sep=line.lastIndexOf('\t');
            int ln=Integer.parseInt(line.substring(sep+1));
            String identity=line.substring(0,sep);
            var matches=index.getOrDefault(identity,List.of()).stream()
                .filter(m -> m.key.lo()<=ln && ln<=m.key.hi()).toList();
            if(matches.isEmpty()) {absent++;continue;}
            if(matches.size()!=1) {ambiguous++;continue;}
            sites.computeIfAbsent(matches.getFirst().id,k->new HashSet<>()).add(ln);
            unique++;
        }
        var matched=new HashSet<String>();
        for(int i=1;i<g.nodes.size();i++) {
            var n=g.nodes.get(i);
            Set<Integer> lines=sites.get(n.owner());
            if (lines==null) continue;
            if(n.op().equals("call")||n.op().equals("throw"))rawCalls.add(i);
            if(lines.contains(n.line()) && Whole.OBS.contains(n.op())) {
                rawLines.add(i);
                matched.add(n.owner()+"/"+n.line());
            }
        }
        stat("observed",g.observed.size()); stat("absent",absent); stat("ambiguous",ambiguous);
        stat("unique",unique); stat("matchedLines",matched.size()); stat("matchedMethods",sites.size());
        stat("additionalMethods",sites.keySet().stream().filter(i->(g.methods.get(i).role&2)==0).count());
        stat("rawCalls",rawCalls.size()); stat("rawLines",rawLines.size());
    }

    Collection<Integer> first(List<Whole.Key> keys,List<Integer> roots) {
        var hits=new ArrayList<Integer>();
        if(!keys.isEmpty()) {
            Whole.Key k=keys.getFirst();
            for(int i:roots) {
                Whole.Key m=g.methods.get(g.nodes.get(i).owner()).key;
                if(k.contains(m.path(),m.lo(),m.name(),m.lo()))hits.add(i);
            }
        }
        return hits;
    }
    boolean production(int node) {return g.production.get(g.nodes.get(node).path());}
    void walk(String name, Collection<Integer> a, Collection<Integer> b,int ref,boolean prod) {
        boolean calls=ref==7, extended=ref>=0;
        int n=calls?g.methods.size():g.nodes.size();
        int[] d=new int[n], q=new int[n], best=new int[g.methods.size()];
        Arrays.fill(d,-1); Arrays.fill(best,-1);
        int head=0,tail=0,maximum=0;
        for (var set:List.of(a,b)) for(int i:set) if(d[i]<0 && (!prod||production(i))) {
            d[i]=0; q[tail++]=i;
        }
        stat(name+"_roots",tail);
        Whole.Edges[] adj=calls?new Whole.Edges[]{g.forward,g.callers}:new Whole.Edges[]{g.rev};
        while(head<tail) {
            int i=q[head++];
            int owner=calls?i:g.nodes.get(i).owner();
            if(d[i]>0 && owner>0 && best[owner]<0 && (calls || Whole.EXPR.contains(g.nodes.get(i).op()))) {
                best[owner]=d[i]; maximum=Math.max(maximum,d[i]);
            }
            if(!extended && d[i]>=Whole.CAP)continue;
            for(var graph:adj)for(int e=graph.first(i);e!=0;e=graph.link[e]) {
                int w=graph.to[e]; String rel=graph.rel[e];
                if(d[w]>=0 || rel.equals("voidReceiver") || rel.equals("indexedBuffer"))continue;
                if(ref==0 && (rel.equals("receiver")||rel.equals("unresolvedReceiver")))continue;
                if(prod&&!production(w))continue;
                d[w]=d[i]+1;q[tail++]=w;
            }
        }
        if(extended) for(int i=1;i<best.length;i++) {
            int prior=g.methods.get(i).best[ref];
            if((best[i]>Whole.CAP?-1:best[i])!=prior)
                throw new IllegalStateException("mismatched short path "+name+" "+i);
        }
        stat(name+"_nodes",tail); stat(name+"_maximum",maximum);
        names.add(name);columns.add(best);
    }
    void run() {
        observed();
        Collection<Integer> log1=first(seeds.logs(),g.logRoots);
        Collection<Integer> stack1=first(seeds.frames(),g.frameRoots);
        walk("deep_values",g.logRoots,g.frameRoots,0,false);
        walk("deep_receiver",g.logRoots,g.frameRoots,1,false);
        walk("deep_bothcall",g.active,List.of(),7,false);
        walk("stack_only",g.frameRoots,List.of(),-1,false);
        walk("first_frame",stack1,List.of(),-1,false);
        walk("first_log",log1,List.of(),-1,false);
        walk("first_both",log1,stack1,-1,false);
        walk("raw_exact",g.logRoots,rawLines,-1,false);
        walk("raw_methods",g.logRoots,rawCalls,-1,false);
        walk("prod_walk",g.logRoots,g.frameRoots,-1,true);
        g.outStream.println("Z\t0\t"+String.join("\t",names));
        for (int i=1;i<g.methods.size();i++) {
            var row=new StringBuilder("Z\t"+i);
            boolean emit=false;
            for(int[] c:columns) {row.append('\t').append(c[i]); emit|=c[i]>0;}
            if (emit)g.outStream.println(row);
        }
    }
}
