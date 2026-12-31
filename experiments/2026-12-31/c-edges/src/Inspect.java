import java.nio.file.*;
import java.util.*;
import java.util.stream.Collectors;
import javax.tools.ToolProvider;
import javax.lang.model.element.*;
import com.sun.source.tree.*;
import com.sun.source.util.*;

// Purposefully limited to this fixture language: default package, zero-arg methods,
// simple fields and one direct interface per implementation. No source execution.
class Inspect extends TreePathScanner<Void,Void> {
    final Trees trees;
    String owner, reference;
    final Map<String,String> wires = new HashMap<>();

    Inspect(JavacTask task) {trees = Trees.instance(task);}

    // Absent, no argument, and explicit value have distinct meanings.
    static String annotation(ModifiersTree mods, String key) {
        for (AnnotationTree a : mods.getAnnotations()) {
            if (!a.getAnnotationType().toString().equals(key)) continue;
            if (a.getArguments().isEmpty()) return "";
            ExpressionTree arg = a.getArguments().get(0);
            if (arg instanceof AssignmentTree pair) arg = pair.getExpression();
            if (arg instanceof LiteralTree literal) return literal.getValue().toString();
        }
        return null;
    }
    void emit(String kind, Object... data) {
        String fields = Arrays.stream(data).map(x -> String.valueOf(x).replaceAll("\\s+", " "))
            .collect(Collectors.joining("\t"));
        System.out.println(reference+"\t"+kind+"\t"+fields);
    }
    public Void visitClass(ClassTree c, Void v) {
        owner = c.getSimpleName().toString();
        wires.clear();
        var context = new StringBuilder(c.getModifiers().getAnnotations().toString());
        context.append(" ").append(c.getImplementsClause());
        for (Tree member : c.getMembers()) {
            if (!(member instanceof VariableTree field)) continue;
            context.append(" ").append(field);
            String wire = annotation(field.getModifiers(),"Wire");
            if (wire != null) wires.put(field.getName().toString(),field.getType()+"|"+wire);
        }
        for (Tree member : c.getMembers()) {
            if (!(member instanceof MethodTree m) || m.getBody()==null || m.getReturnType()==null) continue;
            if (!m.getParameters().isEmpty()) throw new IllegalArgumentException("Only zero-arg candidates");
            reference = owner+"#"+m.getName();
            emit("doc",context+" "+m.getModifiers().getAnnotations()+" "+m.getBody());
            String a = annotation(m.getModifiers(),"Action");
            if (a!=null) emit("action",a);
            String bean = annotation(c.getModifiers(),"Bean");
            if (bean!=null) for (Tree type : c.getImplementsClause()) emit("bean",type,bean,m.getName());
            scan(m,v);
        }
        return null;
    }
    public Void visitMethodInvocation(MethodInvocationTree m, Void v) {
        Element el = trees.getElement(getCurrentPath());
        if (el instanceof ExecutableElement f) {
            String type = f.getEnclosingElement().toString(), name = f.getSimpleName().toString();
            if (type.equals("Ops") && Set.of("read","open","dispatch").contains(name)) {
                if (m.getArguments().get(0) instanceof LiteralTree l) emit(name,l.getValue());
                else emit("dynamic",name);
            } else if (f.getModifiers().contains(Modifier.STATIC)) {
                emit("call",type+"#"+name);
            } else if (m.getMethodSelect() instanceof MemberSelectTree sel) {
                String w = wires.get(sel.getExpression().toString());
                if (w!=null) emit("inject",w,name);
            }
        }
        return super.visitMethodInvocation(m,v);
    }
    public Void visitCatch(CatchTree t, Void v) {
        emit("catch",t.getParameter().getType());
        return super.visitCatch(t,v);
    }
    public Void visitThrow(ThrowTree t, Void v) {
        if (t.getExpression() instanceof NewClassTree n) emit("throw",n.getIdentifier());
        return super.visitThrow(t,v);
    }
    public static void main(String[] args) throws Exception {
        var compiler = ToolProvider.getSystemJavaCompiler();
        var errors = new javax.tools.DiagnosticCollector<javax.tools.JavaFileObject>();
        try (var files=compiler.getStandardFileManager(errors,null,null)) {
            var task=(JavacTask)compiler.getTask(null,files,errors,List.of("-proc:none"),null,
                files.getJavaFileObjectsFromStrings(List.of(args)));
            var units = task.parse();
            task.analyze();
            for (var d : errors.getDiagnostics()) {
                if (d.getKind()==javax.tools.Diagnostic.Kind.ERROR) throw new IllegalStateException(d.toString());
            }
            for (var unit : units) if (unit.getSourceFile().getName().endsWith("App.java")) {
                new Inspect(task).scan(unit,null);
            }
        }
    }
}
