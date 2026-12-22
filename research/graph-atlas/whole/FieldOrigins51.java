import com.sun.source.tree.*;
import com.sun.source.util.Trees;
import java.io.PrintStream;
import java.util.*;
import javax.lang.model.element.*;

final class FieldOrigins51 extends VariableCoverage {
    final Map<Integer,String> factories=new HashMap<>();
    final Map<Integer,Integer> initializers=new TreeMap<>();
    final Set<Integer> skipped=new HashSet<>();

    FieldOrigins51(Trees trees, Seeds s, PrintStream out, boolean dump) throws Exception {
        super(trees,s,out,dump);
    }

    @Override int node(Tree t,String op,String name,int decl) {
        int id=super.node(t,op,name,decl);
        if (op.equals("call") && t instanceof MethodInvocationTree && name.startsWith("new") &&
            at(t) instanceof ExecutableElement e && e.getEnclosingElement() instanceof TypeElement type &&
            type.getQualifiedName().contentEquals("java.util.concurrent.Executors")) factories.put(id,name);
        if (op.equals("write") && t instanceof VariableTree v && v.getInitializer()!=null &&
            at(t) instanceof VariableElement e && field(e)) {
            if (decl==0 || initializers.put(decl,id)!=null) throw new IllegalStateException("field identity");
            var flags=e.getModifiers();
            if (flags.contains(Modifier.STATIC) || flags.contains(Modifier.TRANSIENT)) skipped.add(decl);
        }
        return id;
    }

    int[] distances() {
        int[] d=new int[nodes.size()];
        Arrays.fill(d,-1);
        var q=new ArrayDeque<Integer>();
        for (var roots:List.of(logRoots,frameRoots)) for (int root:roots)
            if (d[root]<0) {d[root]=0; q.add(root);}
        while (!q.isEmpty()) {
            int v=q.remove();
            for (int e=rev.first(v);e!=0;e=rev.link[e]) {
                int w=rev.to[e];
                if (d[w]>=0 || rev.rel[e].equals("voidReceiver") || rev.rel[e].equals("indexedBuffer")) continue;
                d[w]=d[v]+1;
                q.add(w);
            }
        }
        return d;
    }

    boolean edgeExists(int from,int to,String rel) {
        for (int e=rev.first(to);e!=0;e=rev.link[e])
            if (rev.to[e]==from && rev.rel[e].equals(rel)) return true;
        return false;
    }

    @Override void output() {
        int[] d=distances();
        totals.put("origin_seen",Arrays.stream(d).filter(x->x>=0).count());
        var readers=new HashMap<Integer,List<Integer>>();
        for (int i=1;i<nodes.size();i++) {
            Node n=nodes.get(i);
            if (!n.op().equals("read") || !initializers.containsKey(n.decl())) continue;
            if (!edgeExists(n.decl(),i,"load")) throw new IllegalStateException("load");
            readers.computeIfAbsent(n.decl(),x->new ArrayList<>()).add(i);
        }
        initializers.forEach((f,w)->{
            if (!edgeExists(w,f,"store")) throw new IllegalStateException("store");
            var field=nodes.get(f);
            String key="origin_"+field.op()+"_";
            count(key+"total");
            if (nodes.get(w).owner()==0) count(key+"outside");
            if (d[w]>=0) count(key+"observed");
            List<Integer> uses=readers.getOrDefault(f,List.of());
            if (!uses.isEmpty()) count(key+"loaded");
            if (uses.stream().anyMatch(i->nodes.get(i).owner()!=0)) count(key+"method");
            for (int e=rev.first(w);e!=0;e=rev.link[e]) {
                int a=rev.to[e];
                if (!rev.rel[e].equals("assign") || !factories.containsKey(a)) continue;
                for (int i:uses.isEmpty()?List.of(0):uses) {
                    var r=nodes.get(i);
                    outStream.println("POOL51\t"+factories.get(a)+"\t"+a+"\t"+w+"\t"+f+"\t"+i+"\t"+
                        field.line()+"\t"+(r==null?0:r.line())+"\t"+nodes.get(w).owner()+"\t"+(r==null?0:r.owner())+
                        "\t"+d[a]+"\t"+d[w]+"\t"+d[f]+"\t"+d[i]+"\t"+(skipped.contains(f)?0:1)+"\t"+
                        (production.get(field.path())?1:0)+"\t"+field.path());
                }
            }
        });
        super.output();
    }
}
