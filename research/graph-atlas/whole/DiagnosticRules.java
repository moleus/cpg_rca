import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.*;
import javax.lang.model.util.*;
import javax.tools.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.regex.Pattern;

/** Additional observations only. Never change Whole's graph or consume edit locations. */
final class DiagnosticRules extends TreePathScanner<Void,Integer> {
    final Whole graph;
    final Trees trees;
    final Elements elements;
    final Types types;
    final Set<String> frames, clauses, messages;
    final Map<Element,Integer> methods = new HashMap<>();
    final Map<Integer,TreePath> sites = new TreeMap<>();
    final Map<String,Integer> counters = new TreeMap<>();
    final Set<Element> writes = new HashSet<>();
    final Map<Element,TreePath> fields = new LinkedHashMap<>();
    final List<TreePath> suspect = new ArrayList<>();
    final List<TreePath> throwsFound = new ArrayList<>();
    final List<TreePath> chains = new ArrayList<>();
    final PrintStream out;

    DiagnosticRules(Whole graph, JavacTask task, Set<String> frames,
                    Set<String> clauses, Set<String> messages, PrintStream out) {
        this.graph = graph;
        this.trees = graph.trees;
        this.elements = task.getElements();
        this.types = task.getTypes();
        this.frames = frames;
        this.clauses = clauses;
        this.messages = messages;
        this.out = out;
    }
    void count(String key) { counters.merge(key,1,Integer::sum); }
    int line(TreePath p) { return graph.line(p.getCompilationUnit(),p.getLeaf()); }
    static TreePath child(TreePath p, Tree node) { return new TreePath(p,node); }
    static TreePath strip(TreePath p) {
        while (p.getLeaf() instanceof ParenthesizedTree t) p = child(p,t.getExpression());
        return p;
    }
    static TreePath ancestor(TreePath p, Class<?> cls) {
        for (; p!=null; p=p.getParentPath()) if (cls.isInstance(p.getLeaf())) return p;
        return null;
    }
    int owner(TreePath p) {
        TreePath scope=ancestor(p,MethodTree.class);
        return scope == null ? 0 : graph.methodIds.getOrDefault(scope.getLeaf(),0);
    }
    boolean product(int id) { return id>0 && graph.methods.get(id).production; }
    void mark(String kind,int tier,int id,int related,int at,int from,int detail,int code) {
        // IDs refer only to pre-attribution declaration order. No source text is emitted.
        if (id>0) out.printf(Locale.ROOT,"W\t%s\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d%n",
            kind,tier,id,related,at,from,detail,code,product(id)?1:0);
    }
    @Override public Void visitClass(ClassTree c,Integer id) {
        return super.visitClass(c,0);
    }
    @Override public Void visitMethod(MethodTree t,Integer ignored) {
        int id=graph.methodIds.getOrDefault(t,0);
        if(id!=0) {
            sites.put(id,getCurrentPath());
            Element m=trees.getElement(getCurrentPath());
            if(m instanceof ExecutableElement) methods.put(m,id);
        }
        return super.visitMethod(t,id);
    }

    // Only the element of the receiver counts, never another occurrence of its spelling.
    @Override public Void visitVariable(VariableTree t,Integer id) {
        if(!frames.isEmpty() && getCurrentPath().getParentPath().getLeaf() instanceof ClassTree) {
            Element field=trees.getElement(getCurrentPath());
            if(field!=null && field.getKind()==ElementKind.FIELD && !field.getModifiers().contains(Modifier.STATIC)
                    && !field.asType().getKind().isPrimitive()) fields.put(field,getCurrentPath());
        }
        return super.visitVariable(t,id);
    }
    void written(ExpressionTree lhs) {
        if(!frames.isEmpty()) writes.add(trees.getElement(strip(child(getCurrentPath(),lhs))));
    }
    @Override public Void visitAssignment(AssignmentTree t,Integer id) {
        written(t.getVariable());
        return super.visitAssignment(t,id);
    }
    @Override public Void visitCompoundAssignment(CompoundAssignmentTree t,Integer id) {
        written(t.getVariable());
        return super.visitCompoundAssignment(t,id);
    }
    @Override public Void visitMemberSelect(MemberSelectTree t,Integer id) {
        if(id!=0 && !frames.isEmpty() && frames.contains(Integer.toString(line(getCurrentPath())))) {
            TreePath m=sites.get(id);
            Element e=trees.getElement(m);
            if(e instanceof ExecutableElement exec && e.getEnclosingElement() instanceof TypeElement type) {
                String cls=elements.getBinaryName(type).toString();
                String file=graph.methods.get(id).key.path();
                file=file.substring(file.lastIndexOf('/')+1);
                int ln=line(getCurrentPath());
                if(frames.contains(cls+"."+exec.getSimpleName()+"("+file+":"+ln+")")) {
                    count("dereferences");
                    TreePath recv=strip(child(getCurrentPath(),t.getExpression()));
                    Element f=trees.getElement(recv);
                    if(f!=null && f.getKind()==ElementKind.FIELD && f.getEnclosingElement().equals(type)
                            && (recv.getLeaf() instanceof IdentifierTree ||
                                recv.getLeaf() instanceof MemberSelectTree sel && sel.getExpression().toString().equals("this")))
                        suspect.add(getCurrentPath());
                }
            }
        }
        return super.visitMemberSelect(t,id);
    }
    boolean delegates(MethodTree ctor) {
        var list=ctor.getBody().getStatements();
        return !list.isEmpty() && list.get(0) instanceof ExpressionStatementTree s &&
            s.getExpression() instanceof MethodInvocationTree c && c.getMethodSelect().toString().equals("this");
    }
    void constructors() {
        for(TreePath p:suspect) {
            var access=(MemberSelectTree)p.getLeaf();
            var field=trees.getElement(strip(child(p,access.getExpression())));
            TreePath decl=fields.get(field);
            if(decl==null) continue;
            count("fieldReads");
            VariableTree f=(VariableTree)decl.getLeaf();
            if(f.getInitializer()!=null || writes.contains(field)) {count("initialized");continue;}
            for(Tree t:((ClassTree)decl.getParentPath().getLeaf()).getMembers()) {
                if(!(t instanceof MethodTree ctor) || ctor.getReturnType()!=null || ctor.getBody()==null) continue;
                int id=graph.methodIds.getOrDefault(t,0);
                if(id==0) continue;
                if(delegates(ctor)) {count("delegated");continue;}
                for(VariableTree param:ctor.getParameters()) {
                    if(!param.getName().contentEquals(f.getName())) continue;
                    Element arg=trees.getElement(child(sites.get(id),param));
                    if(arg==null) continue;
                    boolean resolved=field.asType().getKind()!=TypeKind.ERROR && arg.asType().getKind()!=TypeKind.ERROR;
                    boolean same=resolved ? types.isSameType(field.asType(),arg.asType())
                        : param.getType().toString().equals(f.getType().toString());
                    if(!same) { count("wrongType");continue; }
                    mark("field",2,id,owner(p),line(p),line(decl),line(child(sites.get(id),param)),resolved?1:0);
                }
            }
        }
    }

    static String normalize(String s) {
        return s.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]+"," ").strip();
    }
    static String literalStart(ExpressionTree expression) {
        while(expression instanceof ParenthesizedTree p) expression=p.getExpression();
        if(!(expression instanceof BinaryTree b) || b.getKind()!=Tree.Kind.PLUS) return "";
        ExpressionTree first=b.getLeftOperand();
        while(first instanceof BinaryTree part && part.getKind()==Tree.Kind.PLUS) first=part.getLeftOperand();
        return first instanceof LiteralTree lit && lit.getValue() instanceof String s ? normalize(s) : "";
    }
    @Override public Void visitThrow(ThrowTree t,Integer id) {
        if(!messages.isEmpty() && t.getExpression() instanceof NewClassTree ex && !ex.getArguments().isEmpty()) {
            String prefix=literalStart(ex.getArguments().get(0));
            if(prefix.length()>=20 && prefix.split(" ").length>=4) {
                count("prefixes");
                for(String msg:messages) if((" "+normalize(msg)+" ").contains(" "+prefix+" ")) {
                    throwsFound.add(getCurrentPath());
                    break;
                }
            }
        }
        return super.visitThrow(t,id);
    }
    static boolean intSignature(ExecutableElement m) {
        return m.getParameters().size()==1 && m.getParameters().get(0).asType().getKind()==TypeKind.INT;
    }
    boolean integerConstant(TreePath value) {
        var p=strip(value);
        if(p.getLeaf() instanceof LiteralTree lit) return lit.getValue() instanceof Integer;
        return trees.getElement(p) instanceof VariableElement v && v.getConstantValue() instanceof Integer;
    }
    boolean guard(TreePath call,Element recv) {
        if(recv==null) return false;
        for(TreePath p=call.getParentPath(); p!=null && !(p.getLeaf() instanceof MethodTree); p=p.getParentPath()) {
            ExpressionTree condition=p.getLeaf() instanceof IfTree branch ? branch.getCondition()
                : p.getLeaf() instanceof ConditionalExpressionTree ternary ? ternary.getCondition() : null;
            if(condition==null) continue;
            boolean[] found={false};
            new TreePathScanner<Void,Void>() {
                @Override public Void visitInstanceOf(InstanceOfTree t,Void v) {
                    if(recv.equals(trees.getElement(strip(child(getCurrentPath(),t.getExpression()))))) found[0]=true;
                    return super.visitInstanceOf(t,v);
                }
                @Override public Void visitMethodInvocation(MethodInvocationTree t,Void v) {
                    if(t.getMethodSelect() instanceof MemberSelectTree sel &&
                            sel.getIdentifier().toString().toLowerCase(Locale.ROOT).matches(".*(support|can|allow|index|randomaccess).*")) {
                        var base=strip(child(child(getCurrentPath(),sel),sel.getExpression()));
                        if(recv.equals(trees.getElement(base))) found[0]=true;
                    }
                    return super.visitMethodInvocation(t,v);
                }
            }.scan(child(p,condition),null);
            if(found[0]) return true;
        }
        return false;
    }
    void indexedCalls(List<CompilationUnitTree> units) {
        counters.put("throwSites",throwsFound.size());
        if(throwsFound.size()!=1) return;
        var site=throwsFound.get(0);
        int target=owner(site);
        if(!product(target) || !(trees.getElement(sites.get(target)) instanceof ExecutableElement impl)
                || !intSignature(impl) || !(impl.getEnclosingElement() instanceof TypeElement type)) return;
        Set<ExecutableElement> api=new HashSet<>();
        Set<Element> seen=new HashSet<>();
        Deque<TypeMirror> next=new ArrayDeque<>(types.directSupertypes(type.asType()));
        while(!next.isEmpty()) {
            var parent=next.pop();
            if(parent.getKind()!=TypeKind.DECLARED || !(types.asElement(parent) instanceof TypeElement decl)
                    || !seen.add(decl)) continue;
            if(decl.getKind()==ElementKind.INTERFACE) for(Element e:decl.getEnclosedElements()) {
                if(e instanceof ExecutableElement method && intSignature(method)
                        && elements.overrides(impl,method,type)) api.add(method);
            }
            next.addAll(types.directSupertypes(parent));
        }
        counters.put("interfaces",api.size());
        if(api.isEmpty()) return;
        for(Element e:methods.keySet()) if(e instanceof ExecutableElement candidate && intSignature(candidate)
                && candidate.getSimpleName().equals(impl.getSimpleName())
                && !candidate.getModifiers().contains(Modifier.ABSTRACT)
                && candidate.getEnclosingElement() instanceof TypeElement t
                && api.stream().anyMatch(a->elements.overrides(candidate,a,t))) count("implementations");
        var scan=new TreePathScanner<Void,Integer>() {
            @Override public Void visitClass(ClassTree t,Integer d) {return super.visitClass(t,0);}
            @Override public Void visitMethod(MethodTree t,Integer d) {
                return super.visitMethod(t,graph.methodIds.getOrDefault(t,0));
            }
            @Override public Void visitMethodInvocation(MethodInvocationTree t,Integer id) {
                if(id>0 && t.getMethodSelect() instanceof MemberSelectTree sel &&
                        sel.getIdentifier().equals(impl.getSimpleName()) && t.getArguments().size()==1) {
                    count("sameNameArity");
                    var p=getCurrentPath();
                    var called=trees.getElement(p);
                    var arg=strip(child(p,t.getArguments().get(0)));
                    var actual=trees.getTypeMirror(arg);
                    if((api.contains(called) || impl.equals(called)) && actual!=null &&
                            actual.getKind()!=TypeKind.ERROR && types.isAssignable(actual,impl.getParameters().get(0).asType())) {
                        var recv=strip(child(child(p,sel),sel.getExpression()));
                        var receiverType=trees.getTypeMirror(recv);
                        // A sibling implementation cannot be the failed receiver.
                        if(receiverType!=null && receiverType.getKind()==TypeKind.DECLARED &&
                                types.isSubtype(types.erasure(type.asType()),types.erasure(receiverType))) {
                            boolean constant=integerConstant(arg);
                            boolean guarded=guard(p,trees.getElement(recv));
                            int flags=(constant?1:0)+(guarded?2:0)+(impl.equals(called)?4:0);
                            mark("dispatch",constant&&!guarded?2:1,id,target,line(p),line(site),
                                methods.getOrDefault(called,0),flags);
                        } else count("incompatibleReceiver");
                    } else count("incompatibleCall");
                }
                return super.visitMethodInvocation(t,id);
            }
        };
        for(var unit:units) scan.scan(unit,0);
    }

    boolean builder(TreePath p) {
        if(!(p.getLeaf() instanceof MethodInvocationTree c) || c.getArguments().size()!=1
                || !(c.getMethodSelect() instanceof MemberSelectTree m)
                || !m.getIdentifier().contentEquals("append")) return false;
        Element target=trees.getElement(p);
        if(!(target instanceof ExecutableElement method)) return false;
        String cls=method.getEnclosingElement().toString();
        return cls.equals("java.lang.StringBuilder") || cls.equals("java.lang.StringBuffer");
    }
    @Override public Void visitMethodInvocation(MethodInvocationTree t,Integer id) {
        if(id!=0 && !clauses.isEmpty() && t.getMethodSelect() instanceof MemberSelectTree m &&
                m.getExpression() instanceof MethodInvocationTree before &&
                before.getArguments().size()==1 && before.getArguments().get(0) instanceof LiteralTree lit
                && lit.getValue() instanceof String s &&
                clauses.contains(s.strip().toUpperCase(Locale.ROOT).replaceAll("\\s+"," "))) {
            var p=getCurrentPath();
            TreePath head=child(child(p,m),before);
            if(builder(p) && builder(head)) chains.add(p);
        }
        return super.visitMethodInvocation(t,id);
    }
    TreePath definition(TreePath use) {
        var local=trees.getElement(use);
        if(local==null || local.getKind()!=ElementKind.LOCAL_VARIABLE) return null;
        List<TreePath> defs=new ArrayList<>();
        boolean[] unsafe={false};
        new TreePathScanner<Void,Void>() {
            @Override public Void visitVariable(VariableTree t,Void v) {
                if(t.getInitializer()!=null && local.equals(trees.getElement(getCurrentPath())))
                    defs.add(child(getCurrentPath(),t.getInitializer()));
                return super.visitVariable(t,v);
            }
            @Override public Void visitAssignment(AssignmentTree t,Void v) {
                if(local.equals(trees.getElement(strip(child(getCurrentPath(),t.getVariable())))))
                    defs.add(child(getCurrentPath(),t.getExpression()));
                return super.visitAssignment(t,v);
            }
            @Override public Void visitCompoundAssignment(CompoundAssignmentTree t,Void v) {
                if(local.equals(trees.getElement(strip(child(getCurrentPath(),t.getVariable()))))) unsafe[0]=true;
                return super.visitCompoundAssignment(t,v);
            }
        }.scan(ancestor(use,MethodTree.class),null);
        if(unsafe[0] || defs.size()!=1) { count("ambiguousLocal");return null; }
        var def=defs.get(0);
        TreePath statement=def.getParentPath();
        if(statement.getLeaf() instanceof AssignmentTree) {
            statement=statement.getParentPath();
            if(!(statement.getLeaf() instanceof ExpressionStatementTree)) return null;
        }
        Tree block=statement.getParentPath().getLeaf();
        if(!(block instanceof BlockTree)) return null;
        for(var p=use;p!=null;p=p.getParentPath()) {
            if(p.getLeaf()==block && trees.getSourcePositions().getEndPosition(def.getCompilationUnit(),statement.getLeaf())
                < trees.getSourcePositions().getStartPosition(use.getCompilationUnit(),use.getLeaf())) return strip(def);
            if(p.getLeaf() instanceof LambdaExpressionTree || p.getLeaf() instanceof MethodTree) break;
        }
        return null;
    }
    void producers() {
        counters.put("chains",chains.size());
        for(var p:chains) {
            var call=(MethodInvocationTree)p.getLeaf();
            TreePath value=strip(child(p,call.getArguments().get(0)));
            boolean local=value.getLeaf() instanceof IdentifierTree;
            TreePath rhs=local ? definition(value) : value;
            if(rhs==null || !(rhs.getLeaf() instanceof MethodInvocationTree)) {count("unresolvedValue");continue;}
            Element producer=trees.getElement(rhs);
            int src=methods.getOrDefault(producer,0);
            int dest=owner(p);
            if(src==0 || src==dest || ((MethodTree)sites.get(src).getLeaf()).getBody()==null) {
                count("unresolvedProducer");continue;
            }
            if(product(dest)) {
                mark("producer",2,src,dest,line(rhs),line(p),line(sites.get(src)),local?1:0);
                mark("assembly",1,dest,src,line(p),line(rhs),line(sites.get(src)),local?1:0);
            }
        }
    }

    static Set<String> strings(DataInputStream in) throws IOException {
        var result=new LinkedHashSet<String>();
        for(int i=in.readInt();i>0;i--) result.add(Whole.text(in));
        return result;
    }
    public static void main(String[] args) throws Exception {
        var in=new DataInputStream(new BufferedInputStream(System.in,1<<20));
        var frames=strings(in);
        var clauses=strings(in);
        var messages=strings(in);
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
            var scan=new DiagnosticRules(graph,task,frames,clauses,messages,out);
            for(var u:units) scan.scan(u,0);
            scan.constructors();
            if(!messages.isEmpty()) scan.indexedCalls(units);
            scan.producers();
            for(var entry:scan.counters.entrySet()) out.println("C\t"+entry.getKey()+"\t"+entry.getValue());
            out.printf(Locale.ROOT,"D\t%d\t%d\t%d\t%d\t%d\t%s%n",
                    all.size(),graph.methods.size()-1,scan.sites.size(),errors.syntax,errors.attribution,
                    HexFormat.of().formatHex(digest.digest()));
        }
    }
}
