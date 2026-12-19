import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.*;
import javax.lang.model.util.*;
import java.util.*;
import java.io.PrintStream;

final class Overlay extends Whole {
    final Types types;
    final Elements elements;
    final Edges arrays = new Edges(), thrown = new Edges(), virtual = new Edges();
    record Cell(Integer index, int node) {}
    record Failure(TypeMirror type, int node) {}
    final Map<Element,List<Cell>> writes = new IdentityHashMap<>(), reads = new IdentityHashMap<>();
    final Map<Integer,List<Failure>> exits = new HashMap<>();
    final Map<TryTree,Set<Integer>> protectedCalls = new IdentityHashMap<>();
    final Map<CatchTree,List<Integer>> handlerCalls = new IdentityHashMap<>();
    final Map<CatchTree,Element> handlers = new IdentityHashMap<>();
    int protectedDepth;

    Overlay(JavacTask task, Seeds seeds, PrintStream out, boolean dump) throws Exception {
        super(Trees.instance(task),seeds,out,dump);
        types=task.getTypes();
        elements=task.getElements();
    }
    void link(Edges extra,Integer from,Integer dest,String type) {
        if(from==null || dest==null || from<=0 || dest<=0 || from.equals(dest))return;
        if(from>next || dest>next)throw new IllegalStateException("unknown endpoint");
        extra.add(dest,from,type);
        if(dump)outStream.println("L\t"+from+"\t"+dest+"\t"+type);
        count("overlay_"+type);
    }
    void cell(ArrayAccessTree t,TreePath path,Integer id,Map<Element,List<Cell>> into) {
        if(id==null)return;
        var array=trees.getElement(new TreePath(path,t.getExpression()));
        if(!(array instanceof VariableElement) || !declarations.containsKey(array))return;
        Integer slot=t.getIndex() instanceof LiteralTree n && n.getValue() instanceof Integer i ? i : null;
        into.computeIfAbsent(array,k->new ArrayList<>()).add(new Cell(slot,id));
    }
    public Integer visitArrayAccess(ArrayAccessTree t,Void v) {
        Integer n=super.visitArrayAccess(t,v);
        Tree parent=getCurrentPath().getParentPath().getLeaf();
        if(!(parent instanceof AssignmentTree a && a.getVariable()==t))cell(t,getCurrentPath(),n,reads);
        return n;
    }
    public Integer visitAssignment(AssignmentTree t,Void v) {
        Integer value=super.visitAssignment(t,v);
        if(t.getVariable() instanceof ArrayAccessTree a)
            cell(a,new TreePath(getCurrentPath(),a),value,writes);
        return value;
    }
    void connectArrays() {
        for(var e:writes.entrySet())for(Cell w:e.getValue())for(Cell r:reads.getOrDefault(e.getKey(),List.of())) {
            if(w.index()!=null && r.index()!=null && !w.index().equals(r.index()))continue;
            link(arrays,w.node(),r.node(),"cell");
        }
    }
    public Integer visitTry(TryTree t,Void v) {
        protectedDepth++;
        try {return super.visitTry(t,v);} finally {protectedDepth--;}
    }
    public Integer visitCatch(CatchTree t,Void v) {
        Element p=trees.getElement(new TreePath(getCurrentPath(),t.getParameter()));
        if(p instanceof VariableElement)handlers.put(t,p);
        return super.visitCatch(t,v);
    }
    public Integer visitThrow(ThrowTree t,Void v) {
        int n=next+1;
        var type=trees.getTypeMirror(new TreePath(getCurrentPath(),t.getExpression()));
        Integer result=super.visitThrow(t,v);
        if(!nodes.get(n).op().equals("throw"))throw new IllegalStateException("throw id");
        if(current>0 && type!=null && type.getKind()==TypeKind.DECLARED)
            exits.computeIfAbsent(current,k->new ArrayList<>()).add(new Failure(type,n));
        return result;
    }
    Integer invoke(Tree t,List<? extends ExpressionTree> args,String name) {
        int n=super.invoke(t,args,name);
        if(protectedDepth==0)return n;
        Integer target=methodElements.get(at(t));
        for(TreePath p=getCurrentPath();p!=null && p.getParentPath()!=null;p=p.getParentPath()) {
            Tree up=p.getParentPath().getLeaf();
            if(up instanceof MethodTree || up instanceof LambdaExpressionTree || up instanceof ClassTree)break;
            if(target!=null && up instanceof TryTree tr && tr.getBlock()==p.getLeaf())
                protectedCalls.computeIfAbsent(tr,k->new TreeSet<>()).add(target);
            if(up instanceof CatchTree c && c.getBlock()==p.getLeaf())
                handlerCalls.computeIfAbsent(c,k->new ArrayList<>()).add(n);
        }
        return n;
    }
    void connectExceptions() {
        for(var e:protectedCalls.entrySet())for(int id:e.getValue())for(Failure f:exits.getOrDefault(id,List.of())) {
            for(CatchTree c:e.getKey().getCatches()) {
                Element p=handlers.get(c);
                if(p==null)continue;
                TypeMirror t=p.asType();
                List<? extends TypeMirror> alternatives=t instanceof UnionType u?u.getAlternatives():List.of(t);
                if(alternatives.stream().noneMatch(a->a.getKind()==TypeKind.DECLARED && types.isSubtype(f.type(),a)))continue;
                link(thrown,f.node(),symbols.get(p),"catchValue");
                for(int call:handlerCalls.getOrDefault(c,List.of()))link(thrown,f.node(),call,"catchControl");
                break;
            }
        }
    }
    void ancestors(TypeElement child,Set<TypeElement> seen) {
        for(TypeMirror type:types.directSupertypes(child.asType())) {
            if(type.getKind()!=TypeKind.DECLARED || !(types.asElement(type) instanceof TypeElement a) || !seen.add(a))continue;
            ancestors(a,seen);
        }
    }
    void connectOverrides() {
        var index=new LinkedHashMap<TypeElement,Map<String,List<ExecutableElement>>>();
        var declarationsById=new TreeMap<Integer,ExecutableElement>();
        for(var e:methodElements.entrySet())if(e.getKey() instanceof ExecutableElement m &&
            m.getKind()==ElementKind.METHOD && !m.getModifiers().contains(Modifier.STATIC) &&
            !m.getModifiers().contains(Modifier.PRIVATE))declarationsById.put(e.getValue(),m);
        for(ExecutableElement m:declarationsById.values())if(m.getEnclosingElement() instanceof TypeElement owner) {
            String key=m.getSimpleName()+"/"+m.getParameters().size();
            index.computeIfAbsent(owner,k->new HashMap<>()).computeIfAbsent(key,k->new ArrayList<>()).add(m);
        }
        for(var e:index.entrySet()) {
            var owner=e.getKey();
            var parents=new LinkedHashSet<TypeElement>();
            ancestors(owner,parents);
            for(TypeElement parent:parents)if(index.containsKey(parent)) {
                for(var group:e.getValue().entrySet()) {
                    var candidates=index.get(parent).get(group.getKey());
                    if(candidates==null)continue;
                    for(var m:group.getValue())for(var base:candidates)if(elements.overrides(m,base,owner)) {
                        if(m.getReturnType().getKind()!=TypeKind.VOID)
                            link(virtual,symbols.get(m),symbols.get(base),"overrideResult");
                        for(int i=0;i<m.getParameters().size();i++)
                            link(virtual,symbols.get(base.getParameters().get(i)),symbols.get(m.getParameters().get(i)),"overrideArgument");
                    }
                }
            }
        }
    }
    int[] walk(Edges... relations) {
        int[] dist=new int[nodes.size()],queue=new int[nodes.size()],best=new int[methods.size()];
        Arrays.fill(dist,-1);
        Arrays.fill(best,-1);
        int start=0,end=0;
        for(var roots:List.of(logRoots,frameRoots))for(int n:roots)if(dist[n]<0) {
            dist[n]=0;
            queue[end++]=n;
        }
        while(start<end) {
            int v=queue[start++];
            Node node=nodes.get(v);
            if(dist[v]>0 && node.owner()!=0 && best[node.owner()]<0 && EXPR.contains(node.op()))
                best[node.owner()]=dist[v];
            for(Edges a:relations)for(int e=a.first(v);e!=0;e=a.link[e]) {
                int w=a.to[e];
                String how=a.rel[e];
                if(dist[w]>=0 || how.equals("voidReceiver") || how.equals("indexedBuffer"))continue;
                dist[w]=dist[v]+1;
                queue[end++]=w;
            }
        }
        return best;
    }
    void output() {
        connectArrays();
        connectExceptions();
        connectOverrides();
        int[][] best={walk(rev),walk(rev,arrays),walk(rev,thrown),walk(rev,virtual),walk(rev,arrays,thrown,virtual)};
        outStream.println("V\t0\tbase\tcell\thandler\tdispatch\tunion");
        for(int i=1;i<methods.size();i++) {
            if(best[4][i]<0 && best[0][i]<0)continue;
            var line=new StringBuilder("V\t"+i);
            for(int[] d:best) {
                if(d[i]>0 && (best[4][i]<0 || best[4][i]>d[i]))throw new IllegalStateException("lost route");
                line.append('\t').append(d[i]);
            }
            outStream.println(line);
        }
        super.output();
    }
}
