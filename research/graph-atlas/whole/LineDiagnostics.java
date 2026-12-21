import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.lang.model.util.Elements;
import javax.tools.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;

/** Binary, method-level evidence only. No project names, edits or issue identifiers. */
final class LineDiagnostics extends TreePathScanner<Void,Integer> {
    final Whole g;
    final Trees trees;
    final Elements elements;
    final Set<String> frames, pairs;
    final Map<Integer,TreePath> methods = new TreeMap<>();
    final Map<Element,TreePath> fields = new HashMap<>();
    final Map<String,Integer> counts = new TreeMap<>();
    final Map<String,Set<Integer>> locations = new HashMap<>();
    record Loop(String frame, int method, int line, Element field) {}
    record Store(int method, int line, Element field, Element parameter, Tree statement) {}
    final List<Loop> loops = new ArrayList<>();
    final List<Store> stores = new ArrayList<>();
    static final List<String> TYPES = List.of("Byte","Short","Integer","Long","Float","Double");

    LineDiagnostics(Whole g, JavacTask task, Set<String> frames, Set<String> pairs) {
        this.g=g; this.trees=g.trees; this.elements=task.getElements();
        this.frames=frames; this.pairs=pairs;
    }
    void count(String key) {counts.merge(key,1,Integer::sum);}
    int line(TreePath p) {return g.line(p.getCompilationUnit(),p.getLeaf());}
    static TreePath child(TreePath p,Tree t) {return new TreePath(p,t);}
    static TreePath unbox(TreePath p) {
        while(true) {
            if(p.getLeaf() instanceof ParenthesizedTree t) p=child(p,t.getExpression());
            else if(p.getLeaf() instanceof TypeCastTree t) p=child(p,t.getExpression());
            else return p;
        }
    }
    void mark(String kind, int id, int other, int at, int source, int decl, int type) {
        System.out.printf(Locale.ROOT,"W\t%s\t1\t%d\t%d\t%d\t%d\t%d\t%d\t%d%n",
            kind,id,other,at,source,decl,type,g.methods.get(id).production?1:0);
    }
    @Override public Void visitClass(ClassTree t,Integer ignored) {return super.visitClass(t,0);}
    @Override public Void visitLambdaExpression(LambdaExpressionTree t,Integer ignored) {
        return super.visitLambdaExpression(t,0);
    }
    @Override public Void visitMethod(MethodTree t,Integer ignored) {
        int id=g.methodIds.getOrDefault(t,0);
        if(id!=0) {
            methods.put(id,getCurrentPath());
            Element e=trees.getElement(getCurrentPath());
            if(!frames.isEmpty() && e instanceof ExecutableElement m && m.getEnclosingElement() instanceof TypeElement type) {
                var key=g.methods.get(id).key;
                String file=key.path().substring(key.path().lastIndexOf('/')+1);
                String prefix=elements.getBinaryName(type)+"."+m.getSimpleName()+"("+file+":";
                for(String f:frames) if(f.startsWith(prefix)) {
                    int n=Integer.parseInt(f.substring(prefix.length(), f.length()-1));
                    if(n>=key.lo() && n<=key.hi()) locations.computeIfAbsent(f,x->new TreeSet<>()).add(id);
                }
            }
        }
        return super.visitMethod(t,id);
    }
    @Override public Void visitVariable(VariableTree t,Integer id) {
        if(!frames.isEmpty() && getCurrentPath().getParentPath().getLeaf() instanceof ClassTree) {
            Element e=trees.getElement(getCurrentPath());
            if(e!=null && e.getKind()==ElementKind.FIELD && !e.getModifiers().contains(Modifier.STATIC)
                    && !e.asType().getKind().isPrimitive()) fields.put(e,getCurrentPath());
        }
        return super.visitVariable(t,id);
    }
    Element ownField(TreePath path,int id) {
        TreePath p=unbox(path);
        if(!(p.getLeaf() instanceof IdentifierTree) && !(p.getLeaf() instanceof MemberSelectTree m
                && m.getExpression() instanceof IdentifierTree q && q.getName().contentEquals("this"))) return null;
        Element f=trees.getElement(p), m=trees.getElement(methods.get(id));
        if(f==null || m==null || f.getKind()!=ElementKind.FIELD || !f.getEnclosingElement().equals(m.getEnclosingElement()))
            return null;
        return f;
    }
    @Override public Void visitEnhancedForLoop(EnhancedForLoopTree t,Integer id) {
        if(id!=0 && !frames.isEmpty()) {
            var p=getCurrentPath();
            var u=p.getCompilationUnit();
            long end=trees.getSourcePositions().getEndPosition(u,t.getExpression());
            int lo=line(p), hi=end<0?lo:(int)u.getLineMap().getLineNumber(end-1);
            for(String f:frames) if(locations.getOrDefault(f,Set.of()).contains(id)) {
                int n=Integer.parseInt(f.substring(f.lastIndexOf(':')+1,f.length()-1));
                if(n>=lo && n<=hi)
                    loops.add(new Loop(f,id,n,ownField(child(p,t.getExpression()),id)));
            }
        }
        return super.visitEnhancedForLoop(t,id);
    }
    @Override public Void visitAssignment(AssignmentTree t,Integer id) {
        if(!frames.isEmpty() && id!=0 && ((MethodTree)methods.get(id).getLeaf()).getReturnType()==null) {
            var p=getCurrentPath();
            Element f=ownField(child(p,t.getVariable()),id);
            Element a=trees.getElement(unbox(child(p,t.getExpression())));
            Element e=trees.getElement(methods.get(id));
            if(f!=null && a!=null && a.getKind()==ElementKind.PARAMETER && a.getEnclosingElement().equals(e)) {
                var s=p.getParentPath();
                boolean direct=s.getLeaf() instanceof ExpressionStatementTree &&
                    s.getParentPath().getLeaf()==((MethodTree)methods.get(id).getLeaf()).getBody();
                stores.add(new Store(id,line(p),f,a,direct?s.getLeaf():null));
            }
        }
        return super.visitAssignment(t,id);
    }
    boolean guarded(Store s) {
        if(s.statement==null) return true;
        var method=(MethodTree)methods.get(s.method).getLeaf();
        var parameter=(VariableTree)trees.getTree(s.parameter);
        if(parameter==null || parameter.getModifiers().getAnnotations().stream().anyMatch(a->
                a.getAnnotationType().toString().matches("(?i)(.*\\.)?(NonNull|NotNull)"))) return true;
        // Conservative filter for checks, parameter reassignment, early exits and null assertions.
        String token="(?s).*\\b"+java.util.regex.Pattern.quote(s.parameter.getSimpleName().toString())+"\\b.*";
        for(var st:method.getBody().getStatements()) {
            if(st==s.statement) return false;
            String text=st.toString();
            if(text.matches(token) && (text.matches("(?s).*\\b(if|assert|return|throw|null|switch)\\b.*")
               || text.matches("(?is).*(nonnull|notnull|checkargument|checkstate).*")
               || st instanceof ExpressionStatementTree e && e.getExpression() instanceof AssignmentTree)) return true;
        }
        return true;
    }
    void finishLoops() {
        for(var set:locations.values()) count(set.size()==1?"frame":"ambiguousFrame");
        for(var l:loops) {
            if(locations.get(l.frame).size()!=1) continue;
            count("loop");
            if(l.field==null || !fields.containsKey(l.field)) {count("notField");continue;}
            count("field");
            TreePath p=fields.get(l.field);
            var init=((VariableTree)p.getLeaf()).getInitializer();
            if(init==null) continue;
            Tree v=unbox(child(p,init)).getLeaf();
            if(!(v instanceof NewClassTree || v instanceof NewArrayTree ||
                    v instanceof LiteralTree lit && lit.getValue()!=null)) continue;
            count("initialized");
            for(var s:stores) if(s.field.equals(l.field)) {
                count("assignment");
                if(guarded(s)) {count("guarded");continue;}
                mark("loop",s.method,l.method,s.line,l.line,line(p),0);
            }
        }
    }

    static String tag(ExpressionTree t) {
        while(t instanceof ParenthesizedTree p) t=p.getExpression();
        String name=t instanceof MemberSelectTree m?m.getIdentifier().toString():
                t instanceof IdentifierTree i?i.getName().toString():
                t instanceof LiteralTree l && l.getValue() instanceof String s?s:"";
        if(name.equals("INT")) return "Integer";
        for(String type:TYPES) if(name.equals(type.toUpperCase(Locale.ROOT))) return type;
        return "";
    }
    static String equalType(ExpressionTree test) {
        while(test instanceof ParenthesizedTree p) test=p.getExpression();
        ExpressionTree a,b;
        if(test instanceof BinaryTree x && x.getKind()==Tree.Kind.EQUAL_TO) {
            a=x.getLeftOperand(); b=x.getRightOperand();
        } else if(test instanceof MethodInvocationTree c && c.getMethodSelect() instanceof MemberSelectTree m
                && m.getIdentifier().contentEquals("equals") && c.getArguments().size()==1) {
            a=m.getExpression(); b=c.getArguments().getFirst();
        } else return "";
        String x=tag(a), y=tag(b);
        return x.isEmpty()?y:y.isEmpty()?x:"";
    }
    void checkParser(MethodInvocationTree t,int id) {
        var p=getCurrentPath();
        Element e=trees.getElement(p);
        if(!(e instanceof ExecutableElement call) || !(call.getEnclosingElement() instanceof TypeElement owner)) return;
        String actual=owner.getSimpleName().toString();
        if(!TYPES.contains(actual) || !owner.getQualifiedName().contentEquals("java.lang."+actual)
                || !call.getSimpleName().contentEquals("parse"+(actual.equals("Integer")?"Int":actual))) return;
        count("parser");
        Element method=trees.getElement(methods.get(id));
        if(!(method instanceof ExecutableElement m) || !m.getReturnType().toString().equals("java.lang.Object")) return;
        count("objectParser");
        var node=p;
        while(node.getParentPath().getLeaf() instanceof ParenthesizedTree ||
                node.getParentPath().getLeaf() instanceof TypeCastTree) node=node.getParentPath();
        Tree parent=node.getParentPath().getLeaf();
        if(!(parent instanceof ReturnTree ret && ret.getExpression()==node.getLeaf()) &&
           !(parent instanceof AssignmentTree a && a.getExpression()==node.getLeaf())) return;
        count("direct");
        String expected="";
        int branch=0;
        for(var q=node.getParentPath();q!=null && q.getLeaf()!=methods.get(id).getLeaf();q=q.getParentPath()) {
            Tree up=q.getParentPath().getLeaf();
            String label;
            if(up instanceof IfTree cond) {
                if(cond.getElseStatement()==q.getLeaf() && q.getLeaf() instanceof IfTree) continue;
                label=cond.getThenStatement()==q.getLeaf()?equalType(cond.getCondition()):"";
            } else if(up instanceof CaseTree c) {
                label=c.getExpressions().size()==1?tag(c.getExpressions().getFirst()):"";
            } else if(up instanceof ConditionalExpressionTree) return;
            else continue;
            if(label.isEmpty() || !expected.isEmpty()) {count("ambiguousBranch");return;}
            expected=label;
            branch=line(q.getParentPath());
        }
        if(expected.isEmpty()) return;
        count("typedBranch");
        for(String kind:List.of("numeric","swapped")) {
            String key=kind.equals("numeric")?actual+":"+expected:expected+":"+actual;
            if(pairs.contains(key))
                mark(kind,id,0,line(p),branch,TYPES.indexOf(actual)+1,TYPES.indexOf(expected)+1);
        }
    }
    @Override public Void visitMethodInvocation(MethodInvocationTree t,Integer id) {
        if(id!=0 && !pairs.isEmpty()) checkParser(t,id);
        return super.visitMethodInvocation(t,id);
    }
    public static void main(String[] args) throws Exception {
        var in=new DataInputStream(new BufferedInputStream(System.in,1<<20));
        var frames=DiagnosticRules.strings(in);
        var pairs=DiagnosticRules.strings(in);
        if(!DiagnosticRules.strings(in).isEmpty()) throw new IOException();
        List<JavaFileObject> sources=new ArrayList<>(), modules=new ArrayList<>();
        Map<String,Whole.Source> all=new TreeMap<>();
        for(int n=in.readInt();n>0;n--) {
            String name=Whole.text(in);
            var file=new Whole.Source(name,in.readInt(),Whole.bytes(in));
            if(all.put(name,file)!=null) throw new IOException("duplicate path");
            (name.equals("module-info.java") || name.endsWith("/module-info.java")?modules:sources).add(file);
        }
        if(in.read()!=-1) throw new IOException("trailing bytes");
        var compiler=ToolProvider.getSystemJavaCompiler();
        var errors=new Whole.Errors();
        var opts=List.of("-proc:none","-implicit:none","-classpath","/nonexistent-whole-graph-empty",
                          "-sourcepath","/nonexistent-whole-graph-empty","-Xmaxerrs","1000000");
        PrintStream out=System.out;
        try(var manager=compiler.getStandardFileManager(null,Locale.ROOT,StandardCharsets.UTF_8)) {
            var task=(JavacTask)compiler.getTask(null,manager,errors,opts,null,sources);
            var graph=new Whole(Trees.instance(task),new Whole.Seeds(List.of(),List.of(),Set.of()),out,false);
            List<CompilationUnitTree> units=new ArrayList<>();
            for(var u:task.parse()) {
                units.add(u);
                graph.inventory(u,all.get(u.getSourceFile().getName()).flags==1);
            }
            if(!modules.isEmpty()) {
                var aux=(JavacTask)compiler.getTask(null,manager,errors,opts,null,modules);
                for(var u:aux.parse()) graph.parsed.add(u.getSourceFile().getName());
            }
            if(!graph.parsed.equals(all.keySet())) throw new IOException("partial inventory");
            MessageDigest digest=MessageDigest.getInstance("SHA-256");
            for(Whole.Method m:graph.methods) if(m!=null)
                digest.update((m.id+"\t"+m.key+"\n").getBytes(StandardCharsets.UTF_8));
            errors.parsed=true;
            task.analyze();
            var scan=new LineDiagnostics(graph,task,frames,pairs);
            for(var u:units) scan.scan(u,0);
            scan.finishLoops();
            for(var entry:scan.counts.entrySet()) out.println("C\t"+entry.getKey()+"\t"+entry.getValue());
            out.printf(Locale.ROOT,"D\t%d\t%d\t%d\t%d\t%d\t%s%n",
                    all.size(),graph.methods.size()-1,scan.methods.size(),errors.syntax,errors.attribution,
                    HexFormat.of().formatHex(digest.digest()));
        }
    }
}
