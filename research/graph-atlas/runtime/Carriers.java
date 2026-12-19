import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.*;
import java.util.*;
import java.io.PrintStream;

final class Carriers extends Overlay {
    record Insert(int site,int value,boolean bulk) {}
    record Consumer(int source,int sink) {}
    record Publication(int owner,int site,Element parameter) {}
    record Read(int site,String name,Element resolved) {}
    record Init(int owner,int after,Element field) {}
    final Map<Integer,List<Insert>> additions=new HashMap<>();
    final List<Consumer> consumers=new ArrayList<>();
    final List<Publication> leaked=new ArrayList<>();
    final Map<Element,List<Read>> readsInCtor=new IdentityHashMap<>();
    final List<Init> writesInCtor=new ArrayList<>();
    final Edges items=new Edges(),early=new Edges();
    private TypeMirror collections;
    final Set<String> copy=Set.of("return","yield","use","load","store","assign","argument","overrideResult","overrideArgument");

    Carriers(JavacTask task,Seeds seeds,PrintStream out,boolean dump) throws Exception {
        super(task,seeds,out,dump);
    }

    boolean collection(TypeMirror t) {
        // Resolving a symbol in the constructor implicitly parses the task on JDK 21.
        // Delay it until after Whole has parsed, inventoried and attributed the units.
        if (t==null || t.getKind()!=TypeKind.DECLARED) return false;
        if (collections==null) collections=types.erasure(elements.getTypeElement("java.util.Collection").asType());
        return types.isSubtype(types.erasure(t),collections);
    }
    boolean inConstructor;
    public Integer visitMethod(MethodTree t,Void v) {
        boolean previous=inConstructor;
        inConstructor=t.getReturnType()==null;
        try {return super.visitMethod(t,v);}
        finally {inConstructor=previous;}
    }
    int input(int id,String kind) {
        for(int p=rev.first(id);p!=0;p=rev.link[p])if(rev.rel[p].equals(kind))return rev.to[p];
        return 0;
    }
    public Integer visitEnhancedForLoop(EnhancedForLoopTree t,Void v) {
        Integer variable=scan(t.getVariable(),v);
        Integer source=scan(t.getExpression(),v);
        if(variable!=null && source!=null && collection(trees.getTypeMirror(new TreePath(getCurrentPath(),t.getExpression()))))
            consumers.add(new Consumer(source,variable));
        return scan(t.getStatement(),v);
    }
    public Integer visitMethodInvocation(MethodInvocationTree t,Void v) {
        int site=super.visitMethodInvocation(t,v);
        if(!(t.getMethodSelect() instanceof MemberSelectTree m))return site;
        String name=m.getIdentifier().toString();
        int n=t.getArguments().size();
        if(n==1 && (name.equals("get") || name.equals("add") || name.equals("addAll")) &&
            at(t) instanceof ExecutableElement method && collection(method.getEnclosingElement().asType())) {
            int receiver=input(site,"receiver");
            if(receiver<=0)return site;
            if(name.equals("get"))consumers.add(new Consumer(receiver,site));
            else {
                int value=input(site,"operand");
                if(value==0)return site;
                for(int p=rev.first(receiver);p!=0;p=rev.link[p]) {
                    if(!rev.rel[p].equals("use") && !rev.rel[p].equals("load"))continue;
                    additions.computeIfAbsent(rev.to[p],k->new ArrayList<>()).add(new Insert(site,value,name.equals("addAll")));
                }
            }
        }
        if(inConstructor && current!=0 && n==0 && name.startsWith("get") && name.length()>3) {
            var receiver=trees.getElement(new TreePath(new TreePath(getCurrentPath(),m),m.getExpression()));
            if(receiver!=null && receiver.getKind()==ElementKind.PARAMETER && methodElements.getOrDefault(receiver.getEnclosingElement(),0)==current)
                readsInCtor.computeIfAbsent(receiver,k->new ArrayList<>()).add(new Read(site,name,at(t)));
        }
        return site;
    }
    public Integer visitNewClass(NewClassTree t,Void v) {
        Integer site=super.visitNewClass(t,v);
        if(inConstructor && current!=0 && at(t) instanceof ExecutableElement ctor && methodElements.containsKey(ctor)) {
            var params=ctor.getParameters();
            for(int i=0;i<Math.min(params.size(),t.getArguments().size());i++) {
                if(t.getArguments().get(i) instanceof IdentifierTree id && id.getName().contentEquals("this"))
                    leaked.add(new Publication(current,site,params.get(i)));
            }
        }
        return site;
    }
    public Integer visitAssignment(AssignmentTree t,Void v) {
        Integer id=super.visitAssignment(t,v);
        if(inConstructor && current!=0 && id!=null && at(t.getVariable()) instanceof VariableElement f && f.getKind()==ElementKind.FIELD &&
           f.getModifiers().contains(Modifier.FINAL) && !f.getModifiers().contains(Modifier.STATIC) &&
           !f.asType().getKind().isPrimitive() && declarations.containsKey(f) &&
           declarations.get(f).getLeaf() instanceof VariableTree decl && decl.getInitializer()==null)
            writesInCtor.add(new Init(current,id,f));
        return id;
    }
    boolean accessor(Read read,Element field) {
        String s=field.getSimpleName().toString();
        if(!read.name().equals("get"+Character.toUpperCase(s.charAt(0))+s.substring(1)))return false;
        TreePath method=declarations.get(read.resolved());
        if(method!=null && method.getLeaf() instanceof MethodTree m && m.getBody()!=null) {
            var statements=m.getBody().getStatements();
            if(statements.size()!=1 || !(statements.get(0) instanceof ReturnTree r) || r.getExpression()==null)return false;
            return trees.getElement(new TreePath(new TreePath(new TreePath(method,m.getBody()),r),r.getExpression()))==field;
        }
        var decl=declarations.get(field);
        var annotations=((VariableTree)decl.getLeaf()).getModifiers().getAnnotations();
        boolean imported=decl.getCompilationUnit().getImports().stream()
            .anyMatch(i->Set.of("lombok.Getter","lombok.*").contains(i.getQualifiedIdentifier().toString()));
        return annotations.stream().anyMatch(a->a.getArguments().isEmpty() && (a.getAnnotationType().toString().equals("lombok.Getter") ||
            (imported && a.getAnnotationType().toString().equals("Getter"))));
    }
    void capture() {
        for(Publication p:leaked)for(Init w:writesInCtor) {
            if(p.owner()!=w.owner() || p.site()>=w.after())continue;
            for(Read r:readsInCtor.getOrDefault(p.parameter(),List.of()))if(accessor(r,w.field())) {
                link(early,p.site(),r.site(),"beforeInit");
                outStream.println("EARLY\t"+p.owner()+"\t"+p.site()+"\t"+r.site()+"\t"+w.after());
            }
        }
    }
    void elements() {
        int[] seen=new int[nodes.size()];
        int token=0;
        var q=new ArrayDeque<Integer>();
        for(Consumer sink:consumers) {
            token++;
            q.add(sink.source());
            while(!q.isEmpty()) {
                int i=q.remove();
                if(seen[i]==token)continue;
                seen[i]=token;
                for(Insert add:additions.getOrDefault(i,List.of())) {
                    if(nodes.get(add.site()).owner()==nodes.get(sink.sink()).owner() && add.site()>=sink.sink())continue;
                    if(add.bulk())q.add(add.value());
                    else link(items,add.value(),sink.sink(),"element");
                }
                for(Edges e:List.of(rev,virtual))for(int p=e.first(i);p!=0;p=e.link[p])
                    if(copy.contains(e.rel[p]))q.add(e.to[p]);
            }
        }
    }
    // Emit explicit endpoint coordinates. Compiler detail already uses H and U.
    void witnesses(Edges overlay, String relation) {
        for(int to=1;to<nodes.size();to++) {
            for(int p=overlay.first(to);p!=0;p=overlay.link[p]) {
                int from=overlay.to[p];
                Node a=nodes.get(from), b=nodes.get(to);
                outStream.println("LINK\t"+relation+"\t"+from+"\t"+a.owner()+"\t"+a.line()+
                    "\t"+to+"\t"+b.owner()+"\t"+b.line());
            }
        }
        if(overlay.count!=totals.getOrDefault("overlay_"+relation,0L))
            throw new IllegalStateException("mismatched carrier count");
    }
    void connectOverrides() {
        super.connectOverrides();
        capture();
        elements();
        witnesses(items,"element");
        witnesses(early,"beforeInit");
        int[][] best={walk(rev),walk(rev,virtual),walk(rev,virtual,items),walk(rev,virtual,early),walk(rev,virtual,items,early)};
        for(int i=1;i<methods.size();i++) {
            if(best[4][i]<0 && best[0][i]<0)continue;
            var line=new StringBuilder("DIST\t"+i);
            for(int[] d:best) {
                if(d[i]>0 && (best[4][i]<0 || best[4][i]>d[i]))throw new IllegalStateException("lost route");
                line.append('\t').append(d[i]);
            }
            outStream.println(line);
        }
    }
}
