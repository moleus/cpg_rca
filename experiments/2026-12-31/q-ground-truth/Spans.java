import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.tools.*;
import java.util.*;
import java.util.stream.Collectors;

// Only parse declarations. No external build scripts, compilation or symbol resolution.
public class Spans {
    public static void main(String[] args) throws Exception {
        var compiler = ToolProvider.getSystemJavaCompiler();
        var diagnostics = new DiagnosticCollector<JavaFileObject>();
        try (var files = compiler.getStandardFileManager(diagnostics, Locale.ROOT, null)) {
            var task = (JavacTask) compiler.getTask(null, files, diagnostics,
                    List.of("-proc:none", "-source", "8"), null, files.getJavaFileObjects(args));
            for (var unit : task.parse()) {
                var pos = Trees.instance(task).getSourcePositions();
                new TreeScanner<Void, String>() {
                    long start(Tree t) { return unit.getLineMap().getLineNumber(pos.getStartPosition(unit, t)); }
                    public Void visitClass(ClassTree c, String parent) {
                        String local = c.getSimpleName().toString();
                        if (local.isEmpty()) local = "anon@" + start(c);
                        return super.visitClass(c, parent == null ? local : parent + "$" + local);
                    }
                    public Void visitMethod(MethodTree m, String owner) {
                        if (m.getBody() != null) {
                            String args = m.getParameters().stream().map(p -> p.getType().toString())
                                    .collect(Collectors.joining(","));
                            long end = unit.getLineMap().getLineNumber(pos.getEndPosition(unit, m) - 1);
                            System.out.printf("%s\t%d\t%d\t%s#%s(%s)%n", unit.getSourceFile().getName(),
                                    start(m), end, owner, m.getName(), args);
                        }
                        return super.visitMethod(m, owner);
                    }
                }.scan(unit, null);
            }
            if (diagnostics.getDiagnostics().stream().anyMatch(x -> x.getKind() == Diagnostic.Kind.ERROR))
                throw new IllegalStateException("syntax error");
        }
    }
}
