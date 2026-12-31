import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.TypeMirror;
import javax.lang.model.util.*;
import javax.tools.*;
import java.nio.file.*;
import java.util.*;

import static javax.lang.model.element.Modifier.*;

// Restricted to the pinned, small fixture grammar. No graph input.
class Oracle {
    static void emit(Object... row) {
        System.out.println(String.join("\t", Arrays.stream(row).map(Object::toString).toList()));
    }

    static void check(Path dir) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        var errors = new DiagnosticCollector<JavaFileObject>();
        try (var files = compiler.getStandardFileManager(errors, null, null);
             var paths = Files.walk(dir)) {
            var inputs = paths.filter(p -> p.toString().endsWith(".java")).sorted().toList();
            var job = (JavacTask) compiler.getTask(null, files, errors,
                List.of("-proc:none", "-implicit:none", "-classpath", ""), null,
                files.getJavaFileObjectsFromPaths(inputs));
            var units = job.parse();
            job.analyze();
            for (var d : errors.getDiagnostics()) {
                if (d.getKind() == Diagnostic.Kind.ERROR) throw new IllegalStateException(d.toString());
            }
            var types = job.getTypes();
            var elements = job.getElements();
            var trees = Trees.instance(job);
            var positions = trees.getSourcePositions();
            var fixture = dir.getFileName();
            Map<ExecutableElement, String> ids = new LinkedHashMap<>();
            Set<TypeElement> concrete = new LinkedHashSet<>();
            Set<ExecutableElement> bodies = new LinkedHashSet<>();

            class Declarations extends TreePathScanner<Void,Void> {
                public Void visitClass(ClassTree node, Void p) {
                    var c = (TypeElement) trees.getElement(getCurrentPath());
                    if (c.getKind().isClass() && !c.getModifiers().contains(ABSTRACT)) concrete.add(c);
                    return super.visitClass(node, p);
                }

                public Void visitMethod(MethodTree node, Void p) {
                    var unit = getCurrentPath().getCompilationUnit();
                    if (positions.getEndPosition(unit, node) < 0) return null; // default constructor
                    var file = dir.relativize(Path.of(unit.getSourceFile().toUri()));
                    long line = unit.getLineMap().getLineNumber(positions.getStartPosition(unit, node));
                    var m = (ExecutableElement) trees.getElement(getCurrentPath());
                    var id = file + "#" + line + "#" + m.getSimpleName();
                    if (ids.containsValue(id)) throw new IllegalArgumentException("ambiguous " + id);
                    ids.put(m, id);
                    if (node.getBody() != null) bodies.add(m);
                    emit(fixture, "M", id, bodies.contains(m) ? "body" : "abstract");
                    return null;
                }
            }
            for (var u : units) new Declarations().scan(u, null);

            class Calls extends TreePathScanner<Void,ExecutableElement> {
                public Void visitMethod(MethodTree m, ExecutableElement unused) {
                    var caller = (ExecutableElement) trees.getElement(getCurrentPath());
                    return bodies.contains(caller) ? super.visitMethod(m, caller) : null;
                }

                public Void visitNewClass(NewClassTree n, ExecutableElement caller) {
                    throw new UnsupportedOperationException("new expression outside fixture grammar");
                }

                public Void visitMemberReference(MemberReferenceTree n, ExecutableElement caller) {
                    throw new UnsupportedOperationException("method reference outside fixture grammar");
                }

                public Void visitMethodInvocation(MethodInvocationTree call, ExecutableElement caller) {
                    var path = getCurrentPath();
                    if (positions.getEndPosition(path.getCompilationUnit(), call) < 0) return null;
                    if (caller == null) throw new IllegalStateException("call outside method");
                    var method = (ExecutableElement) Objects.requireNonNull(trees.getElement(path));
                    var flags = method.getModifiers();
                    var select = call.getMethodSelect();
                    var receiver = select instanceof MemberSelectTree s ? s.getExpression() : null;
                    boolean fixed = method.getKind() == ElementKind.CONSTRUCTOR ||
                        flags.contains(STATIC) || flags.contains(PRIVATE) || flags.contains(FINAL) ||
                        method.getEnclosingElement().getModifiers().contains(FINAL) ||
                        (receiver != null && receiver.toString().equals("super"));
                    Set<String> targets = new TreeSet<>();
                    if (fixed) {
                        if (bodies.contains(method)) targets.add(ids.get(method));
                    } else {
                        // Closed fixture classes, with Java override checks on generic members.
                        TypeMirror recv = receiver == null ? caller.getEnclosingElement().asType() :
                                trees.getTypeMirror(TreePath.getPath(path, receiver));
                        for (var c : concrete) {
                            if (!types.isSubtype(types.erasure(c.asType()), types.erasure(recv))) continue;
                            for (var m : ElementFilter.methodsIn(elements.getAllMembers(c))) {
                                if (bodies.contains(m) &&
                                    (m.equals(method) || elements.overrides(m, method, c))) targets.add(ids.get(m));
                            }
                        }
                    }
                    emit(fixture, "C", ids.get(caller), fixed ? "fixed" : "virtual",
                         ids.getOrDefault(method, "-"), String.join(",", targets));
                    return super.visitMethodInvocation(call, caller);
                }
            }
            for (var u : units) new Calls().scan(u, null);
        }
    }

    public static void main(String[] args) throws Exception {
        try (var dirs = Files.list(Path.of(args[0]))) {
            for (var dir : dirs.sorted().toList()) check(dir);
        }
    }
}
