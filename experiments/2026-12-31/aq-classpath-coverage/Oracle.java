import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.nio.file.*;
import java.util.*;
import java.util.stream.Collectors;
import javax.lang.model.element.*;
import javax.lang.model.type.*;
import javax.lang.model.util.Types;
import javax.tools.*;

/** Emits source sites and erased compiler declarations, including on partial attribution. */
public class Oracle {
    private static String signature(ExecutableElement m, Types types) {
        String owner = ((TypeElement)m.getEnclosingElement()).getQualifiedName().toString();
        String params = m.getParameters().stream().map(p -> types.erasure(p.asType()).toString())
            .collect(Collectors.joining(","));
        return owner + "." + m.getSimpleName() + ":" + types.erasure(m.getReturnType()) + "(" + params + ")";
    }

    public static void main(String[] args) throws Exception {
        Path root = Path.of(args[0]);
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        var diags = new DiagnosticCollector<JavaFileObject>();
        try (var files = compiler.getStandardFileManager(diags, Locale.ROOT, null);
             var paths = Files.walk(root)) {
            var sources = paths.filter(p -> p.toString().endsWith(".java")).sorted().toList();
            var options = List.of("-proc:none", "--release", "17", "-sourcepath", args[2], "-classpath", args[1]);
            JavacTask task = (JavacTask) compiler.getTask(null, files, diags, options, null,
                files.getJavaFileObjectsFromPaths(sources));
            var units = task.parse();
            task.analyze();
            var trees = Trees.instance(task);
            var positions = trees.getSourcePositions();
            var types = task.getTypes();
            for (var unit : units) {
                String filename = root.relativize(Path.of(unit.getSourceFile().toUri())).toString();
                new TreePathScanner<Void,Void>() {
                    @Override public Void visitMethodInvocation(MethodInvocationTree call, Void v) {
                        var select = call.getMethodSelect();
                        String name = select instanceof MemberSelectTree m ? m.getIdentifier().toString()
                            : ((IdentifierTree)select).getName().toString();
                        long start = positions.getStartPosition(unit, call);
                        if (!Set.of("this","super").contains(name) && start >= 0) {
                            Element el = trees.getElement(getCurrentPath());
                            String sig = "?";
                            String kind = "?";
                            if (el instanceof ExecutableElement method && method.getKind() == ElementKind.METHOD
                                    && method.getEnclosingElement() instanceof TypeElement owner
                                    && owner.asType().getKind() != TypeKind.ERROR) {
                                sig = signature(method, types);
                                kind = method.isDefault() ? "default" : owner.getKind().name();
                            }
                            System.out.printf("%s\t%d\t%s\t%s\t%s%n", filename,
                                unit.getLineMap().getLineNumber(start), name, sig, kind);
                        }
                        return super.visitMethodInvocation(call, v);
                    }
                }.scan(unit, null);
            }
            long errors = diags.getDiagnostics().stream().filter(d -> d.getKind() == Diagnostic.Kind.ERROR).count();
            System.err.printf("errors=%d diagnostics=%d%n", errors, diags.getDiagnostics().size());
        }
    }
}
