import com.sun.source.tree.*;
import com.sun.source.util.TreePath;
import javax.lang.model.type.*;
import javax.lang.model.util.Types;
import java.util.*;

final class Handler {
    record Site(int owner, int dest, List<CatchTree> scope) {}
    record Step(int node, int depth) {}
    final Whole g;
    final Types types;
    final Map<CatchTree,List<? extends TypeMirror>> clauses = new IdentityHashMap<>();
    final Set<CatchTree> observed = Collections.newSetFromMap(new IdentityHashMap<>());
    final List<Site> calls = new ArrayList<>();
    final BitSet possible = new BitSet();
    final Map<String,List<Site>> throwsByType = new TreeMap<>();
    final Map<String,TypeMirror> typesByName = new HashMap<>();
    int unresolved, skipped;

    Handler(Whole graph, Types types) { this.g=graph; this.types=types; }

    List<CatchTree> scope(boolean log) {
        List<CatchTree> out=null, handlers=null;
        Tree child=null;
        for (TreePath p=g.getCurrentPath();p!=null;p=p.getParentPath()) {
            Tree t=p.getLeaf();
            if (t instanceof LambdaExpressionTree || t instanceof ClassTree) {
                skipped++;
                return null;
            }
            if (t instanceof MethodTree) {
                if (handlers!=null) observed.addAll(handlers);
                return out==null ? List.of() : out;
            }
            if (log && t instanceof CatchTree c && child==c.getBlock()) {
                if (handlers==null) handlers=new ArrayList<>();
                handlers.add(c);
            }
            if (!log && t instanceof TryTree tr && (child==tr.getBlock() || tr.getResources().contains(child))) {
                if (out==null) out=new ArrayList<>();
                for (CatchTree c:tr.getCatches()) {
                    if (!clauses.containsKey(c)) {
                        TreePath param=new TreePath(new TreePath(p,c),c.getParameter());
                        TypeMirror type=g.trees.getTypeMirror(new TreePath(param,c.getParameter().getType()));
                        List<? extends TypeMirror> alternatives=type==null ? List.of() :
                            type instanceof UnionType u ? u.getAlternatives() : List.of(type);
                        clauses.put(c,alternatives);
                    }
                    out.add(c);
                }
            }
            child=t;
        }
        return null;
    }

    void call(int caller,int target) {
        var scope=scope(false);
        if (scope!=null) calls.add(new Site(caller,target,scope));
    }

    void thrown(ThrowTree t,int node) {
        if (g.current==0) return;
        var scope=scope(false);
        if (scope==null) return;
        TypeMirror type=g.trees.getTypeMirror(new TreePath(g.getCurrentPath(),t.getExpression()));
        if (type==null || type.getKind()!=TypeKind.DECLARED) {unresolved++;return;}
        String name=types.erasure(type).toString();
        typesByName.putIfAbsent(name,type);
        throwsByType.computeIfAbsent(name,k->new ArrayList<>()).add(new Site(g.current,node,scope));
    }

    int catches(Site s,TypeMirror type) {
        for (CatchTree c:s.scope()) {
            if (type==null) {
                if (observed.contains(c)) return 1;
                continue;
            }
            var alternatives=clauses.get(c);
            if (alternatives.isEmpty()) return -1;
            for (TypeMirror a:alternatives) {
                if (a.getKind()!=TypeKind.DECLARED) return -1;
                if (types.isSubtype(type,a)) return observed.contains(c) ? 1 : -1;
            }
        }
        return 0;
    }

    Map<Integer,Integer> routes(TypeMirror type) {
        Map<Integer,List<Integer>> next=new HashMap<>();
        Map<Integer,Integer> distance=new HashMap<>();
        var queue=new ArrayDeque<Integer>();
        for (Site s:calls) {
            int match=catches(s,type);
            if (match==1 && distance.put(s.dest(),2)==null) queue.add(s.dest());
            if (match==0 || type==null)
                next.computeIfAbsent(s.owner(),k->new ArrayList<>()).add(s.dest());
        }
        while (!queue.isEmpty()) {
            int m=queue.remove();
            for (int n:next.getOrDefault(m,List.of())) {
                if (distance.putIfAbsent(n,distance.get(m)+1)==null) queue.add(n);
            }
        }
        return distance;
    }

    void walk(boolean typed) {
        var queue=new PriorityQueue<Step>(Comparator.comparingInt(Step::depth).thenComparingInt(Step::node));
        var raw=typed ? null : routes(null);
        int linked=0;
        for (var entry:throwsByType.entrySet()) {
            if (typed && entry.getValue().stream().noneMatch(s->possible.get(s.dest()))) continue;
            TypeMirror type=typed ? typesByName.get(entry.getKey()) : null;
            var routes=typed ? routes(type) : raw;
            for (Site s:entry.getValue()) {
                int match=catches(s,type);
                int depth=match==1 ? 1 : match==0 ? routes.getOrDefault(s.owner(),0) : 0;
                if (depth>0) {
                    if (typed && !possible.get(s.dest())) throw new IllegalStateException("lost lexical route");
                    if (!typed) possible.set(s.dest());
                    queue.add(new Step(s.dest(),depth));
                    linked++;
                }
            }
        }
        BitSet visited=new BitSet();
        Map<Integer,Integer> best=new TreeMap<>(), direct=new TreeMap<>();
        var a=g.rev;
        while (!queue.isEmpty()) {
            Step s=queue.remove();
            int id=s.node();
            if (visited.get(id)) continue;
            visited.set(id);
            var n=g.nodes.get(id);
            if (n.owner()>0 && (Whole.EXPR.contains(n.op()) || n.op().equals("throw"))) {
                best.putIfAbsent(n.owner(),s.depth());
                if (n.op().equals("throw")) direct.putIfAbsent(n.owner(),s.depth());
            }
            for (int i=a.first(id);i!=0;i=a.link[i]) {
                if (visited.get(a.to[i]) || a.rel[i].equals("voidReceiver") || a.rel[i].equals("indexedBuffer")) continue;
                queue.add(new Step(a.to[i],s.depth()+1));
            }
        }
        String tag=typed ? "typed" : "raw";
        for (var e:best.entrySet()) g.outStream.println("J\t"+tag+"\t"+e.getKey()+"\t"+e.getValue()+"\t"+direct.getOrDefault(e.getKey(),0));
        g.outStream.println("H\t"+tag+"\t"+linked);
    }

    void run() {
        g.outStream.println("H\tobserved\t"+observed.size());
        g.outStream.println("H\tdeclared\t"+throwsByType.values().stream().mapToInt(List::size).sum());
        g.outStream.println("H\tunknown\t"+unresolved);
        g.outStream.println("H\tskipped\t"+skipped);
        if (!observed.isEmpty()) {
            walk(false);
            walk(true);
        }
    }
}
