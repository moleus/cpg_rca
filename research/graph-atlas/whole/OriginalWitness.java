import com.sun.source.tree.*;
import com.sun.source.util.Trees;
import java.io.*;
import java.util.*;
import javax.lang.model.element.ExecutableElement;

/** Read-only projection. A method key selects output rows, never graph edges or BFS roots. */
final class OriginalWitness extends VariableCoverage {
    static final Set<String> requested = new HashSet<>();
    static {
        try (var in = new BufferedReader(new InputStreamReader(
                OriginalWitness.class.getResourceAsStream("/keys.txt"), java.nio.charset.StandardCharsets.UTF_8))) {
            in.lines().forEach(requested::add);
        } catch (IOException e) { throw new UncheckedIOException(e); }
    }

    OriginalWitness(Trees trees, Seeds s, PrintStream out, boolean dump) throws Exception {
        super(trees, s, out, dump);
    }

    int site;
    final BitSet uncertain = new BitSet(), external = new BitSet();
    int[] argSite = new int[1024];

    @Override Integer invoke(Tree t, List<? extends ExpressionTree> args, String name) {
        int enclosing = site;
        // VariableGraph.invoke creates the call node before visiting arguments.
        site = next + 1;
        int call = super.invoke(t, args, name);
        if (site != call) throw new IllegalStateException("call id");
        var target = at(t);
        if (methodElements.getOrDefault(target, 0) == 0) {
            if (target instanceof ExecutableElement) external.set(call);
            else uncertain.set(call);
        }
        site = enclosing;
        return call;
    }

    @Override void edge(Integer a, Integer b, String label) {
        int before = rev.count;
        super.edge(a,b,label);
        if (rev.count != before && label.equals("argument")) {
            if (site <= 0 || !nodes.get(site).op().equals("call"))
                throw new IllegalStateException("argument without call");
            if (rev.count >= argSite.length) argSite = Arrays.copyOf(argSite, rev.to.length);
            argSite[rev.count] = site;
        }
    }

    boolean allowed(int mode, String rel) {
        return !rel.equals("voidReceiver") && !rel.equals("indexedBuffer") &&
            (mode == 1 || !(rel.equals("receiver") || rel.equals("unresolvedReceiver")));
    }

    record Route(int[] states) {
        int distance() { return states.length-1; }
        int[] duplicate() {
            for (int i=0; i<states.length; ++i)
                for (int j=0; j<i; ++j)
                    if (states[i]/3 == states[j]/3) return new int[]{states[i], states[j]};
            return null;
        }
    }

    Route normal(Method m, int mode, Search s) {
        int v = m.witness[mode];
        if (v == 0) return null;
        int[] path = new int[m.best[mode]+1];
        for (int i=0; i<path.length; i++) {
            if (s.dist()[v] != path.length-1-i) throw new IllegalStateException("distance");
            path[i] = 3*v;
            v = s.prev()[v];
        }
        if (v != 0) throw new IllegalStateException("missing root");
        return new Route(path);
    }

    // Traverse reverse edges. State 0 is unrestricted, 1 has just consumed a
    // load, 2 has consumed the corresponding store too. One edge costs one hop.
    final class Product {
        int[] parent = new int[3*nodes.size()];
        ArrayDeque<Integer> queue = new ArrayDeque<>();
        final Set<Integer> banned;
        Product(Set<Integer> banned) { this.banned = banned; }
        void add(int v, int state, int from) {
            int key = 3*v + state;
            if (parent[key] == 0 && !banned.contains(key)) {
                parent[key] = from;
                queue.add(key);
            }
        }
        Route route(int k, int d) {
            int[] path = new int[d+1];
            for (int i=0; i<=d; ++i) {
                path[i] = k;
                k = parent[k];
            }
            if (k != -1) throw new IllegalStateException("product predecessor");
            return new Route(path);
        }
        Map<Integer,Route> run(int mode, String kind, Set<Integer> owners, int cap) {
            var result = new TreeMap<Integer,Route>();
            var roots = new TreeSet<>(logRoots);
            roots.addAll(frameRoots);
            for (int r : roots) add(r,0,-1);
            for (int d=0; d<=cap && !queue.isEmpty(); d++) {
                for (int left=queue.size(); left>0; --left) {
                    int k=queue.remove(), v=k/3, state=k%3;
                    var n=nodes.get(v);
                    if (state==2 && owners.contains(n.owner()) && EXPR.contains(n.op()) &&
                            !result.containsKey(n.owner())) {
                        result.put(n.owner(), route(k,d));
                        if (result.size()==owners.size()) return result;
                    }
                    if (d==cap) continue;
                    for (int e=rev.first(v); e!=0; e=rev.link[e]) {
                        int w=rev.to[e];
                        String how=rev.rel[e];
                        if (!allowed(mode,how)) continue;
                        if (state==1) {
                            if (how.equals("store") && nodes.get(w).op().equals("write") &&
                                    nodes.get(w).decl()==v) add(w,2,k);
                        } else {
                            add(w,state,k);
                            if (state==0 && how.equals("load") && n.op().equals("read") &&
                                    n.decl()==w && nodes.get(w).op().equals(kind)) add(w,1,k);
                        }
                    }
                }
            }
            return result;
        }
    }

    // A simple solution must omit at least one of the two product states
    // projecting to the same original node. Branch on that disjunction.
    Route simple(int mode, String kind, int owner, Route first) {
        if (first==null || first.duplicate()==null) return first;
        var pending = new ArrayDeque<Set<Integer>>();
        pending.add(Set.of());
        Route best=null;
        while (!pending.isEmpty()) {
            var deny=pending.removeLast();
            int cap=best==null ? CAP : best.distance()-1;
            var route=deny.isEmpty() ? first :
                new Product(deny).run(mode,kind,Set.of(owner),cap).get(owner);
            if (route==null) continue;
            var dup=route.duplicate();
            if (dup==null) {
                best=route;
                if (best.distance()==first.distance()) break;
            } else {
                if (dup[0]==dup[1]) throw new IllegalStateException("repeated state");
                for (int key : dup) {
                    var more=new HashSet<>(deny);
                    more.add(key);
                    pending.add(more);
                }
            }
        }
        return best;
    }

    void report(int m, int mode, String rule, Route path, Search s) {
        outStream.println("W\t"+m+"\t"+mode+"\t"+rule+"\t"+(path==null ? -1 : path.distance()));
        if (path==null) return;
        int[] ids=path.states();
        for (int i=0;i<ids.length;i++) {
            int u=ids[i]/3;
            Node n=nodes.get(u), decl=n.decl()==0 ? null : nodes.get(n.decl());
            String rel="";
            int call=0, alternatives=0;
            if (i+1<ids.length) {
                int v=ids[i+1]/3;
                for (int e=rev.first(v);e!=0;e=rev.link[e]) {
                    if (rev.to[e]!=u || !allowed(mode,rev.rel[e])) continue;
                    if (alternatives++==0) {
                        rel=rev.rel[e];
                        if (rel.equals("argument")) call=argSite[e];
                    }
                }
                if (alternatives==0 || rule.equals("shortest") && !rel.equals(s.how()[u]))
                    throw new IllegalStateException("unverified edge");
            }
            String origin=n.op().equals("call") ?
                (uncertain.get(u) ? "uncertain" : external.get(u) ? "other" : "source") : "";
            int root=(logRoots.contains(u)?1:0) | (frameRoots.contains(u)?2:0);
            outStream.println("J\t"+u+"\t"+n.path()+"\t"+n.line()+"\t"+n.owner()+"\t"+
                n.op()+"\t"+n.name()+"\t"+n.decl()+"\t"+(decl==null?"":decl.op())+"\t"+
                (decl==null?"":decl.path())+"\t"+(decl==null?0:decl.line())+"\t"+rel+"\t"+
                call+"\t"+alternatives+"\t"+origin+"\t"+root+"\t"+ids[i]%3);
        }
    }

    @Override Search search(int mode) {
        Search s=super.search(mode);
        if (mode>1) return s;
        Set<Integer> targets=new TreeSet<>();
        for (int i=1;i<methods.size();++i) {
            var m=methods.get(i);
            if (requested.contains(m.key.toString())) {
                targets.add(i);
                report(i,mode,"shortest",normal(m,mode,s),s);
            }
        }
        for (String kind : List.of("static","instance")) {
            var paths=new Product(Set.of()).run(mode,kind,targets,CAP);
            for (int id : targets) {
                var route=paths.get(id);
                report(id,mode,kind,route,s);
                report(id,mode,kind+"_simple",simple(mode,kind,id,route),s);
            }
        }
        return s;
    }
}
