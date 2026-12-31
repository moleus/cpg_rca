import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.TypeMirror;
import javax.tools.*;
import java.nio.file.*;
import java.util.*;
import java.util.stream.Collectors;

/** Resolve marked syntax after attribution, before lowering or bridge generation. */
public class Oracle {
    public static void main(String[] args) throws Exception {
        Path file = Path.of(args[0]);
        var lines = Files.readAllLines(file);
        var compiler = ToolProvider.getSystemJavaCompiler();
        var diagnostics = new DiagnosticCollector<JavaFileObject>();
        var targets = new TreeMap<Integer, String>();
        try (var manager = compiler.getStandardFileManager(diagnostics, null, null)) {
            var task = (JavacTask) compiler.getTask(null, manager, diagnostics,
                    List.of("-proc:none", "-source", "21", "-target", "21"), null,
                    manager.getJavaFileObjects(file));
            var units = task.parse();
            task.analyze();
            for (var d : diagnostics.getDiagnostics()) {
                if (d.getKind() == Diagnostic.Kind.ERROR) throw new AssertionError(d);
            }
            var trees = Trees.instance(task);
            var types = task.getTypes();
            for (var unit : units) {
                new TreePathScanner<Void, Void>() {
                    String erased(TypeMirror t) {
                        return types.erasure(t).toString();
                    }
                    void record(Tree tree, String kind) {
                        long pos = trees.getSourcePositions().getStartPosition(unit, tree);
                        if (pos == Diagnostic.NOPOS) return;
                        int line = (int) unit.getLineMap().getLineNumber(pos);
                        if (!lines.get(line - 1).contains("// @")) return;
                        var method = (ExecutableElement) trees.getElement(getCurrentPath());
                        var owner = (TypeElement) method.getEnclosingElement();
                        String params = method.getParameters().stream().map(p -> erased(p.asType()))
                                              .collect(Collectors.joining(","));
                        String target = owner.getQualifiedName() + "." + method.getSimpleName()
                                      + ":" + erased(method.getReturnType()) + "(" + params + ")";
                        if (targets.put(line, kind + "\t" + target) != null)
                            throw new AssertionError("Multiple sites at line " + line);
                    }
                    @Override public Void visitMethodInvocation(MethodInvocationTree tree, Void v) {
                        record(tree, "CALL");
                        return super.visitMethodInvocation(tree, v);
                    }
                    @Override public Void visitMemberReference(MemberReferenceTree tree, Void v) {
                        record(tree, "METHOD_REF");
                        return super.visitMemberReference(tree, v);
                    }
                }.scan(unit, null);
            }
        }
        System.out.println("line\tkind\tdeclaration");
        targets.forEach((line, data) -> System.out.println(line + "\t" + data));
    }
}
