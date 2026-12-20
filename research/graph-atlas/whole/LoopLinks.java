import com.sun.source.tree.*;
import java.util.*;
import javax.lang.model.element.Element;

final class LoopLinks {
    final Whole g;
    record Exit(int last, Set<Integer> earlier) {}
    final Map<Integer,List<Exit>> exits=new HashMap<>();
    final Whole.Edges extra=new Whole.Edges();

    LoopLinks(Whole g) { this.g=g; }

    boolean body(Tree parent, Tree t) {
        return parent instanceof WhileLoopTree w && t==w.getStatement()
            || parent instanceof EnhancedForLoopTree e && t==e.getStatement()
            || parent instanceof ForLoopTree f && f.getCondition()!=null && f.getUpdate().isEmpty() && t==f.getStatement();
    }

    void add(int read, int source, String kind) {
        var n=g.nodes.get(read);
        var s=g.nodes.get(source);
        if (!n.op().equals("read") || n.owner()==0 || n.owner()!=s.owner() ||
            n.decl()==0 || source!=n.decl() && s.decl()!=n.decl()) return;
        for (var table:List.of(g.rev,extra))
            for (int i=table.first(read); i!=0; i=table.link[i]) if (table.to[i]==source) return;
        extra.add(read,source,kind);
        g.count(kind);
    }

    void finish(int before, Map<Element,Set<Integer>> entry) {
        g.count("loopBodies");
        var carry=new HashMap<Integer,Set<Integer>>();
        for (var change:g.definitions.entrySet()) {
            Integer id=g.symbols.get(change.getKey());
            if (id==null || id<=0 || id>before) continue;
            var def=g.nodes.get(id);
            if (!def.op().equals("local") && !def.op().equals("parameter")) continue;
            var start=entry.getOrDefault(change.getKey(),Set.of(id));
            for (int write:change.getValue()) {
                if (write<=before || write>g.next) continue;
                var w=g.nodes.get(write);
                if (!w.op().equals("write") || w.decl()!=id || w.owner()!=def.owner()) continue;
                exits.computeIfAbsent(write,k->new ArrayList<>()).add(new Exit(g.next,start));
                carry.computeIfAbsent(id,k->new TreeSet<>()).add(write);
            }
        }
        if (carry.isEmpty()) return;
        for (int read=before+1;read<=g.next;read++) {
            var n=g.nodes.get(read);
            if (!n.op().equals("read") || !carry.containsKey(n.decl())) continue;
            for (int e=g.rev.first(read);e!=0;e=g.rev.link[e]) {
                if (!g.rev.rel[e].equals("use") || g.rev.to[e]>before) continue;
                for (int w:carry.get(n.decl())) add(read,w,"loopCarry");
                break;
            }
        }
    }

    void exits() {
        for (int read=1;read<g.nodes.size();read++) {
            if (!g.nodes.get(read).op().equals("read")) continue;
            for (int e=g.rev.first(read);e!=0;e=g.rev.link[e]) {
                if (!g.rev.rel[e].equals("use")) continue;
                var sources=exits.get(g.rev.to[e]);
                if (sources==null) continue;
                for (var exit:sources) if (read>exit.last)
                    for (int source:exit.earlier) if (source>0) add(read,source,"loopSkip");
            }
        }
    }

    int[] walk(boolean augment) {
        int[] depth=new int[g.nodes.size()], queue=new int[g.nodes.size()], best=new int[g.methods.size()];
        Arrays.fill(depth,-1);
        Arrays.fill(best,-1);
        int head=0,tail=0;
        for (var seeds:List.of(g.logRoots,g.frameRoots)) for (int root:seeds)
            if (depth[root]<0) { depth[root]=0; queue[tail++]=root; }
        var graphs=augment?List.of(g.rev,extra):List.of(g.rev);
        while (head<tail) {
            int id=queue[head++];
            var v=g.nodes.get(id);
            if (depth[id]>0 && v.owner()!=0 && best[v.owner()]<0 && Whole.EXPR.contains(v.op()))
                best[v.owner()]=depth[id];
            if (depth[id]>=Whole.CAP) continue;
            for (var graph:graphs) for (int e=graph.first(id);e!=0;e=graph.link[e]) {
                int next=graph.to[e];
                String how=graph.rel[e];
                if (depth[next]>=0 || how.equals("voidReceiver") || how.equals("indexedBuffer")) continue;
                depth[next]=depth[id]+1;
                queue[tail++]=next;
            }
        }
        return best;
    }

    void report() {
        exits();
        int[] original=walk(false), augmented=walk(true);
        g.totals.put("loopLinks",(long)extra.count);
        for (int i=1;i<original.length;i++) {
            if (original[i]>0 && (augmented[i]<1 || augmented[i]>original[i]))
                throw new IllegalStateException("loop overlay lost a path");
            if (augmented[i]<0) continue;
            if (original[i]!=augmented[i]) g.count(original[i]<0?"loopGained":"loopCloser");
            g.outStream.println("L\t"+i+"\t"+original[i]+"\t"+augmented[i]);
        }
    }
}
