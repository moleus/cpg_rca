import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import java.util.*;
import java.nio.charset.StandardCharsets;
import java.security.*;

/** Optional auditing pass. All output is additional to the frozen graph stream. */
final class Detail {
    final Whole g;
    final MessageDigest ast;
    long occurrences, syntaxEdges, units, examined;
    final Map<Tree,TreePath> sites=new IdentityHashMap<>();
    final Map<Integer,Integer> tag=new HashMap<>();
    int call;

    Detail(Whole g) throws Exception {
        this.g=g;
        ast=MessageDigest.getInstance("SHA-256");
    }
    void syntax(CompilationUnitTree u,Trees trees) {
        String path=u.getSourceFile().getName();
        int file=(int)++units;
        ast.update(("F\t"+file+"\t"+path+"\n").getBytes(StandardCharsets.UTF_8));
        var pos=trees.getSourcePositions();
        new TreePathScanner<Void,Void>() {
            long parent;
            public Void scan(Tree t,Void v) {
                if (t==null) return null;
                long prev=parent, id=++occurrences;
                if (prev>0) syntaxEdges++;
                long start=pos.getStartPosition(u,t);
                long end=pos.getEndPosition(u,t);
                String row="A\t"+id+"\t"+prev+"\t"+file+"\t"+t.getKind()+"\t"+start+"\t"+end;
                ast.update((row+"\n").getBytes(StandardCharsets.UTF_8));
                if(g.dump)g.outStream.println(row);
                parent=id;
                try {return super.scan(t,v);} finally {parent=prev;}
            }
            void record(Tree site) {
                if (sites.put(site,getCurrentPath())!=null)
                    throw new IllegalStateException("duplicated invocation");
                examined++;
            }
            public Void visitMethodInvocation(MethodInvocationTree t,Void v) {
                record(t); return super.visitMethodInvocation(t,v);
            }
            public Void visitNewClass(NewClassTree t,Void v) {
                record(t); return super.visitNewClass(t,v);
            }
        }.scan(u,null);
    }
    void register(String kind,int edge) {
        if (kind.equals("argument") || kind.equals("return")) {
            if (call==0) throw new IllegalStateException("missing call site");
            tag.put(edge,call);
            if (g.dump)g.outStream.println("I\t"+edge+"\t"+call);
        }
    }
    void reconcile() {
        if (occurrences-syntaxEdges!=units || units!=g.parsed.size() ||
                examined!=g.totals.getOrDefault("scannedSites",0L)+g.explicitCalls.size() ||
                !sites.keySet().equals(g.explicitCalls))
            throw new IllegalStateException("syntax inventory does not reconcile");
        g.totals.put("astNodes",occurrences); g.totals.put("astEdges",syntaxEdges);
        g.totals.put("astRoots",units); g.totals.put("astSites",examined);
        g.totals.put("tagged",(long)tag.size());
        g.outStream.println("H\t"+HexFormat.of().formatHex(ast.digest()));
        List<String> rows=new ArrayList<>();
        for (var entry:sites.entrySet()) {
            Tree t=entry.getKey();
            TreePath p=entry.getValue();
            CompilationUnitTree u=p.getCompilationUnit();
            int owner=0;
            for (TreePath q=p;q!=null;q=q.getParentPath()) {
                if(q.getLeaf() instanceof MethodTree m) {owner=g.methodIds.getOrDefault(m,0);break;}
            }
            int arity=t instanceof NewClassTree n?n.getArguments().size():((MethodInvocationTree)t).getArguments().size();
            Element e=null;
            try {e=g.trees.getElement(p);} catch (RuntimeException ex) {g.count("lookupFailure");}
            int dst=g.methodElements.getOrDefault(e,0);
            String kind=dst!=0?"source":e instanceof ExecutableElement?"other":"unknown";
            g.count("missed_"+kind);
            if (owner!=0 && dst!=0) g.count("extraCalls");
            if (owner!=0 && g.methods.get(owner).nodes==0)g.count("missedEmptyMethod");
            if (owner==0)g.count("missedOutsideMethod");
            String path=u.getSourceFile().getName();
            if(g.production.get(path))g.count("missedProduction");
            long offset=g.trees.getSourcePositions().getStartPosition(u,t);
            rows.add("U\t"+path+"\t"+g.line(u,t)+"\t"+offset+"\t"+t.getKind()+"\t"+arity+"\t"+owner+"\t"+dst+"\t"+kind);
        }
        Collections.sort(rows);
        for(String row:rows)g.outStream.println(row);
    }
    record Stack(int site,Stack below) {}
    record State(int node,Stack pending) {}
    static final int LIMIT=500_000;
    void balance() {
        var roots=new TreeSet<Integer>(g.logRoots);
        roots.addAll(g.frameRoots);
        Map<State,Integer> seen=new HashMap<>();
        ArrayList<State> queue=new ArrayList<>();
        int[] prev=new int[LIMIT], edge=new int[LIMIT], depth=new int[LIMIT];
        int[] pick=new int[g.methods.size()];
        Arrays.fill(pick,-1);
        for (int v:roots) {
            var s=new State(v,null);
            seen.put(s,queue.size()); queue.add(s);
        }
        boolean capped=false;
        for(int i=0;i<queue.size();i++) {
            State cur=queue.get(i);
            Whole.Node n=g.nodes.get(cur.node);
            if (depth[i]>0 && n.owner()!=0 && Whole.EXPR.contains(n.op()) && !roots.contains(cur.node)
                    && pick[n.owner()]<0) pick[n.owner()]=i;
            if(depth[i]>=Whole.CAP)continue;
            for (int e=g.rev.first(cur.node);e!=0;e=g.rev.link[e]) {
                Stack stack=cur.pending;
                String how=g.rev.rel[e];
                if (how.equals("voidReceiver") || how.equals("indexedBuffer"))continue;
                if(how.equals("return"))stack=new Stack(tag.get(e),stack);
                else if(how.equals("argument") && stack!=null) {
                    if (tag.get(e)!=stack.site) {g.count("rejectedTransitions");continue;}
                    stack=stack.below;
                } else if (how.equals("load") || how.equals("store")) stack=null;
                var next=new State(g.rev.to[e],stack);
                int ix=queue.size();
                if (seen.containsKey(next))continue;
                if (ix>=LIMIT) {capped=true;continue;}
                seen.put(next,ix);
                queue.add(next);
                prev[ix]=i; edge[ix]=e; depth[ix]=depth[i]+1;
            }
        }
        g.totals.put("balancedStates",(long)queue.size());
        g.totals.put("capped",capped?1L:0L);
        for(int m=1;m<pick.length;m++) if(pick[m]>=0) {
            int v=pick[m];
            StringBuilder sb=new StringBuilder("B\t"+m+"\t"+depth[v]+"\t");
            for (int i=v;;i=prev[i]) {
                sb.append(queue.get(i).node);
                if(depth[i]==0)break;
                sb.append(':').append(g.rev.rel[edge[i]]).append(':').append(tag.getOrDefault(edge[i],0)).append(',');
            }
            g.outStream.println(sb);
        }
    }
}
