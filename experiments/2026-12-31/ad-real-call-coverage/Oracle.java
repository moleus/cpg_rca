// Compile-time source bindings only. No subject classes are generated or executed.
import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import javax.lang.model.element.*;
import javax.tools.*;

public class Oracle {
    static Path root;
    static Trees trees;
    static JavacTask task;
    static List<ExecutableElement> methods = new ArrayList<>();
    static Set<ExecutableElement> invokedAbstract = new LinkedHashSet<>();

    static String pos(CompilationUnitTree cu, long offset) {
        var path = root.relativize(Path.of(cu.getSourceFile().toUri()));
        var lines = cu.getLineMap();
        return path + ":" + lines.getLineNumber(offset) + ":" + lines.getColumnNumber(offset);
    }

    static String declaration(Element el) {
        TreePath path = trees.getPath(el);
        if (path == null) return "-";
        var cu = path.getCompilationUnit();
        return pos(cu, trees.getSourcePositions().getStartPosition(cu, path.getLeaf()));
    }

    static String owner(Element el) {
        return task.getElements().getBinaryName((TypeElement)el.getEnclosingElement()).toString();
    }

    static class Scan extends TreePathScanner<Void,Void> {
        String caller = "-";
        @Override public Void visitMethod(MethodTree tree, Void v) {
            var save = caller;
            var el = trees.getElement(getCurrentPath());
            caller = el.getKind() == ElementKind.METHOD ? declaration(el) : "<init>";
            if (el.getKind() == ElementKind.METHOD) {
                methods.add((ExecutableElement)el);
                var cu = getCurrentPath().getCompilationUnit();
                long end = trees.getSourcePositions().getEndPosition(cu, tree) - 1;
                System.out.printf("method\t%s\t%s\t%s\t%s\t%s%n",
                    caller, owner(el), el.getSimpleName(), el.getModifiers().contains(Modifier.ABSTRACT), pos(cu, end));
            }
            super.visitMethod(tree, v);
            caller = save;
            return null;
        }
        @Override public Void visitMethodInvocation(MethodInvocationTree tree, Void v) {
            var cu = getCurrentPath().getCompilationUnit();
            var positions = trees.getSourcePositions();
            var select = tree.getMethodSelect();
            String name = select instanceof MemberSelectTree m ? m.getIdentifier().toString()
                : ((IdentifierTree)select).getName().toString();
            if (!(name.equals("this") || name.equals("super"))) {
                long start = positions.getStartPosition(cu, tree);
                long identifier = positions.getEndPosition(cu, select) - name.length();
                long end = positions.getEndPosition(cu, tree) - 1;
                Element el = trees.getElement(getCurrentPath());
                String kind = "unresolved", target = "-", dispatch = "unknown";
                if (el instanceof ExecutableElement && el.getKind() == ElementKind.METHOD) {
                    var mods = el.getModifiers();
                    target = declaration(el);
                    kind = target.equals("-") ? "external" :
                        (mods.contains(Modifier.ABSTRACT) ? "abstract" : "concrete");
                    if (kind.equals("abstract")) invokedAbstract.add((ExecutableElement)el);
                    boolean viaSuper = select instanceof MemberSelectTree m &&
                        m.getExpression().toString().matches("(.*\\.)?super");
                    boolean fixed = viaSuper || mods.contains(Modifier.STATIC) ||
                        mods.contains(Modifier.PRIVATE) || mods.contains(Modifier.FINAL) ||
                        el.getEnclosingElement().getModifiers().contains(Modifier.FINAL);
                    dispatch = fixed ? "fixed" : "virtual_unknown";
                }
                System.out.printf("call\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s%n",
                    pos(cu, start), pos(cu, identifier), pos(cu, end), name, caller, target, kind, dispatch);
            }
            return super.visitMethodInvocation(tree, v);
        }
    }

    public static void main(String[] args) throws Exception {
        root = Path.of(args[0]).toRealPath();
        var compiler = ToolProvider.getSystemJavaCompiler();
        var diagnostics = new DiagnosticCollector<JavaFileObject>();
        try (var files = Files.walk(root);
             var manager = compiler.getStandardFileManager(diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
            var paths = files.filter(p -> p.toString().endsWith(".java")).sorted().toList();
            var units = manager.getJavaFileObjectsFromPaths(paths);
            task = (JavacTask) compiler.getTask(null, manager, diagnostics,
                    List.of("-proc:none", "-implicit:none", "-classpath", root.toString()), null, units);
            var parsed = task.parse();
            task.analyze();
            var errors = diagnostics.getDiagnostics().stream().filter(d -> d.getKind() == Diagnostic.Kind.ERROR).count();
            if (errors != 0) throw new IllegalStateException("javac errors: " + errors);
            System.err.println("javac errors=0 files=" + paths.size());
            trees = Trees.instance(task);
            for (var unit : parsed) new Scan().scan(unit, null);
            // Static override relations among declared methods in this snapshot.
            for (var decl : invokedAbstract) {
                for (var method : methods) {
                    var owner = (TypeElement) method.getEnclosingElement();
                    if (!method.getModifiers().contains(Modifier.ABSTRACT)
                        && task.getElements().overrides(method, decl, owner)) {
                        System.out.printf("override\t%s\t%s%n", declaration(decl), declaration(method));
                    }
                }
            }
        }
    }
}
