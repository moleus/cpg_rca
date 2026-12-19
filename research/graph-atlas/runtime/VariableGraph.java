import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.tools.*;
import java.util.*;
import java.io.*;
import java.nio.file.*;

public final class VariableGraph extends TreePathScanner<Integer, Void> {
    final boolean receivers = Boolean.getBoolean("atlas.receivers");
    final Map<Tree,Integer> objects = new IdentityHashMap<>();
    final Trees trees;
    final PrintWriter out;
    final Map<Element, TreePath> declarations = new IdentityHashMap<>();
    final Map<Element, Integer> symbols = new IdentityHashMap<>();
    final Map<Element, Set<Integer>> definitions = new IdentityHashMap<>();
    final Deque<Integer> guards = new ArrayDeque<>();
    int next, result;
    String method = "";
    int start;
    CompilationUnitTree unit;

    VariableGraph(Trees trees, PrintWriter out) {
        this.trees = trees;
        this.out = out;
    }

    long position(CompilationUnitTree u, Tree t) {
        return trees.getSourcePositions().getStartPosition(u, t);
    }

    int line(CompilationUnitTree u, Tree t) {
        long pos = position(u,t);
        return pos < 0 ? 0 : (int)u.getLineMap().getLineNumber(pos);
    }

    int node(Tree t, String op, String name, int decl) {
        int id = ++next;
        long pos = position(unit, t);
        out.println(String.join("\t", "N", ""+id, unit.getSourceFile().getName(), ""+line(unit,t),
            ""+(pos < 0 ? 0 : unit.getLineMap().getColumnNumber(pos)), method, ""+start,
            op, name, ""+decl));
        return id;
    }

    void edge(Integer a, Integer b, String kind) {
        if (a != null && b != null && a > 0 && b > 0 && !a.equals(b))
            out.println("E\t"+a+"\t"+b+"\t"+kind);
    }

    void control(int id) {
        for (int guard : guards) edge(guard, id, "control");
    }

    String kind(Element e) {
        return switch (e.getKind()) {
            case FIELD, ENUM_CONSTANT -> e.getModifiers().contains(Modifier.STATIC) ? "static" : "instance";
            case PARAMETER, EXCEPTION_PARAMETER -> "parameter";
            case LOCAL_VARIABLE, RESOURCE_VARIABLE, BINDING_VARIABLE -> "local";
            default -> "other";
        };
    }

    boolean field(Element e) {
        return e.getKind().isField();
    }

    void index(CompilationUnitTree u) {
        new TreePathScanner<Void,Void>() {
            void add() {
                Element e = trees.getElement(getCurrentPath());
                if (e != null) declarations.put(e, getCurrentPath());
            }

            public Void visitMethod(MethodTree t, Void v) {
                add();
                return super.visitMethod(t,v);
            }

            public Void visitVariable(VariableTree t, Void v) {
                add();
                return super.visitVariable(t,v);
            }
        }.scan(u,null);
    }

    int symbol(Element e) {
        if (symbols.containsKey(e)) return symbols.get(e);
        TreePath path = declarations.get(e);
        if (path == null) path = trees.getPath(e);
        if (path == null) return 0;
        var old = unit;
        String oldName = method;
        int oldStart = start;
        unit = path.getCompilationUnit();
        method = "";
        start = 0;
        for (TreePath p = path; p != null; p = p.getParentPath()) {
            if (p.getLeaf() instanceof MethodTree m) {
                method = m.getName().toString();
                start = line(unit,m);
                break;
            }
        }
        int id = node(path.getLeaf(), e instanceof ExecutableElement ? "result" : kind(e),
                      e.getSimpleName().toString(), 0);
        symbols.put(e,id);
        unit = old;
        method = oldName;
        start = oldStart;
        return id;
    }

    Element at(Tree t) {
        if (t == getCurrentPath().getLeaf()) return trees.getElement(getCurrentPath());
        return trees.getElement(new TreePath(getCurrentPath(), t));
    }

    Integer access(Tree t, boolean write, Integer value) {
        Element e = at(t);
        if (!(e instanceof VariableElement) || e.getSimpleName().contentEquals("this")
                || e.getSimpleName().contentEquals("super")) return null;
        int def = symbol(e);
        int id = node(t,write ? "write" : "read",e.getSimpleName().toString(),def);
        if (write) {
            edge(value,id,"assign");
            control(id);
            if (field(e)) edge(id,def,"store");
            else definitions.put(e,Set.of(id));
        } else if (field(e)) edge(def,id,"load");
        else for (var from : definitions.getOrDefault(e,Set.of(def))) edge(from,id,"use");
        return id;
    }

    public Integer visitCompilationUnit(CompilationUnitTree t, Void v) {
        unit = t;
        scan(t.getTypeDecls(),v);
        return null;
    }

    public Integer visitClass(ClassTree t, Void v) {
        for (var m : t.getMembers()) {
            String old = method;
            int oldStart = start;
            if (m instanceof BlockTree || m instanceof VariableTree) {
                method = (m instanceof BlockTree b && b.isStatic()) ||
                         (m instanceof VariableTree f && f.getModifiers().getFlags().contains(Modifier.STATIC))
                         ? "<clinit>" : "<init>";
                start = line(unit,m);
            }
            scan(m,v);
            method = old;
            start = oldStart;
        }
        return null;
    }

    public Integer visitMethod(MethodTree t, Void v) {
        int old = result;
        var previous = new ArrayDeque<>(guards);
        guards.clear();
        method = t.getName().toString();
        start = line(unit,t);
        var e = at(t);
        result = e == null ? 0 : symbol(e);
        scan(t.getParameters(),v);
        scan(t.getBody(),v);
        result = old;
        guards.addAll(previous);
        return null;
    }

    public Integer visitVariable(VariableTree t, Void v) {
        Element e = at(t);
        if (e == null) return null;
        int decl = symbol(e);
        if (t.getInitializer() != null) {
            var value = scan(t.getInitializer(),v);
            if (field(e)) return access(t,true,value);
            edge(value,decl,"assign");
            control(decl);
        }
        return decl;
    }

    public Integer visitIdentifier(IdentifierTree t, Void v) {
        return access(t,false,null);
    }

    public Integer visitMemberSelect(MemberSelectTree t, Void v) {
        Integer receiver = scan(t.getExpression(),v);
        if (receivers && receiver != null) objects.put(t, receiver);
        return access(t,false,null);
    }

    public Integer visitAssignment(AssignmentTree t, Void v) {
        var dest = t.getVariable();
        if (dest instanceof MemberSelectTree m) scan(m.getExpression(),v);
        var value = scan(t.getExpression(),v);
        if (dest instanceof ArrayAccessTree) { scan(dest,v); return value; }
        return access(dest,true,value);
    }

    public Integer visitCompoundAssignment(CompoundAssignmentTree t, Void v) {
        int n = node(t,"op",t.getKind().name(),0);
        edge(scan(t.getVariable(),v),n,"transform");
        edge(scan(t.getExpression(),v),n,"transform");
        return access(t.getVariable(),true,n);
    }

    public Integer visitUnary(UnaryTree t, Void v) {
        int n = node(t,"op",t.getKind().name(),0);
        var old = scan(t.getExpression(),v);
        edge(old,n,"transform");
        if (t.getKind().name().matches(".*(INCREMENT|DECREMENT)")) {
            access(t.getExpression(),true,n);
            if (t.getKind().name().startsWith("POSTFIX")) return old;
        }
        return n;
    }

    public Integer visitLiteral(LiteralTree t, Void v) {
        return node(t,"literal",t.getKind().name(),0);
    }

    public Integer visitBinary(BinaryTree t, Void v) {
        int n = node(t,"op",t.getKind().name(),0);
        edge(scan(t.getLeftOperand(),v),n,"transform");
        edge(scan(t.getRightOperand(),v),n,"transform");
        return n;
    }

    public Integer visitArrayAccess(ArrayAccessTree t, Void v) {
        int n = node(t,"op","ARRAY_ACCESS",0);
        edge(scan(t.getExpression(),v),n,"element");
        edge(scan(t.getIndex(),v),n,"index");
        return n;
    }

    public Integer visitNewArray(NewArrayTree t, Void v) {
        int n = node(t,"op","NEW_ARRAY",0);
        for (var dim : t.getDimensions()) edge(scan(dim,v),n,"dimension");
        if (t.getInitializers()!=null)
            for (var a : t.getInitializers()) edge(scan(a,v),n,"element");
        return n;
    }

    public Integer visitLambdaExpression(LambdaExpressionTree t, Void v) {
        int old = result;
        result = 0;
        var before = new IdentityHashMap<>(definitions);
        scan(t.getParameters(),v);
        scan(t.getBody(),v);
        definitions.clear();
        definitions.putAll(before);
        result = old;
        return node(t,"op","LAMBDA",0);
    }

    public Integer visitTypeCast(TypeCastTree t, Void v) {
        int n = node(t,"op","CAST",0);
        edge(scan(t.getExpression(),v),n,"transform");
        return n;
    }

    public Integer visitConditionalExpression(ConditionalExpressionTree t, Void v) {
        int n = node(t,"op","SELECT",0);
        edge(scan(t.getCondition(),v),n,"control");
        edge(scan(t.getTrueExpression(),v),n,"option");
        edge(scan(t.getFalseExpression(),v),n,"option");
        return n;
    }

    Integer invoke(Tree t, List<? extends ExpressionTree> args, String name) {
        int call = node(t,"call",name,0);
        control(call);
        var e = at(t);
        var f = e instanceof ExecutableElement m && symbol(e) != 0 ? m : null;
        if (f != null && f.getKind() == ElementKind.METHOD) edge(symbol(f),call,"return");
        int idx = 0;
        for (var a : args) {
            var value = scan(a,null);
            edge(value,call,"operand");
            if (f != null && idx < f.getParameters().size())
                edge(value,symbol(f.getParameters().get(idx)),"argument");
            idx++;
        }
        return call;
    }

    public Integer visitMethodInvocation(MethodInvocationTree t, Void v) {
        var select = t.getMethodSelect();
        scan(select,v);
        String name = select instanceof MemberSelectTree m ? m.getIdentifier().toString() : select.toString();
        int call = invoke(t,t.getArguments(),name);
        Integer receiver = objects.remove(select);
        if (receiver != null) {
            var target = at(t);
            if (!(target instanceof ExecutableElement f)) edge(receiver,call,"unresolvedReceiver");
            else if (!f.getModifiers().contains(Modifier.STATIC)) {
                edge(receiver,call,"receiver");
                if (f.getReturnType().getKind() == javax.lang.model.type.TypeKind.VOID)
                    edge(receiver,call,"voidReceiver");
                if (f.getEnclosingElement().toString().equals("java.nio.ByteBuffer") &&
                        ((name.equals("get") && t.getArguments().size()==1) ||
                         (name.equals("put") && t.getArguments().size()==2)) &&
                        f.getParameters().get(0).asType().toString().equals("int"))
                    edge(receiver,call,"indexedBuffer");
            }
        }
        return call;
    }

    public Integer visitNewClass(NewClassTree t, Void v) {
        var call = invoke(t,t.getArguments(),"<init>");
        scan(t.getClassBody(),v);
        return call;
    }

    public Integer visitReturn(ReturnTree t, Void v) {
        edge(scan(t.getExpression(),v),result,"yield");
        return null;
    }

    public Integer visitThrow(ThrowTree t, Void v) {
        int n = node(t,"throw","throw",0);
        edge(scan(t.getExpression(),v),n,"exception");
        control(n);
        return null;
    }

    public Integer visitIf(IfTree t, Void v) {
        int guard = node(t,"guard","if",0);
        edge(scan(t.getCondition(),v),guard,"condition");
        control(guard);
        var before = new IdentityHashMap<>(definitions);
        guards.push(guard);
        scan(t.getThenStatement(),v);
        var after = new IdentityHashMap<>(definitions);
        definitions.clear();
        definitions.putAll(before);
        scan(t.getElseStatement(),v);
        guards.pop();
        var keys = new HashSet<>(after.keySet());
        keys.addAll(definitions.keySet());
        for (var e : keys) {
            var joined = new TreeSet<>(after.getOrDefault(e,Set.of(symbol(e))));
            joined.addAll(definitions.getOrDefault(e,Set.of(symbol(e))));
            definitions.put(e,joined);
        }
        return null;
    }

    static void run(Path input) throws Exception {
        var compiler = ToolProvider.getSystemJavaCompiler();
        try (var files = compiler.getStandardFileManager(null, Locale.ROOT, java.nio.charset.StandardCharsets.UTF_8);
             var pw = new PrintWriter(Files.newBufferedWriter(input.resolve("graph.tsv")))) {
            var src = files.getJavaFileObjectsFromPaths(Files.readAllLines(input.resolve("paths")).stream()
                .map(p -> input.resolve(p)).toList());
            int[] errors = new int[1];
            var task = (JavacTask) compiler.getTask(null, files,
                d -> { if (d.getKind() == Diagnostic.Kind.ERROR) errors[0]++; },
                List.of("-proc:none","-classpath",input.resolve("empty").toString(),"-Xmaxerrs","100000"),null,src);
            var units = task.parse();
            task.analyze();
            var g = new VariableGraph(Trees.instance(task),pw);
            for (var u : units)
                if (Files.size(Path.of(u.getSourceFile().toUri())) >= 1024 * 1024)
                    g.index(u);
            for (var u : units) g.scan(u,null);
            pw.println("D\t"+errors[0]);
            if (pw.checkError()) throw new IOException("incomplete graph");
        }
    }

    public static void main(String[] args) throws Exception {
        for (String arg : args) run(Path.of(arg));
    }
}
