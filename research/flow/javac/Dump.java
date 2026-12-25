import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.io.*;
import java.nio.charset.Charset;
import java.nio.file.*;
import java.util.*;
import javax.lang.model.element.*;
import javax.lang.model.type.*;
import javax.lang.model.util.*;
import javax.tools.*;

/** java Dump.java OUT LIST CLASSPATH ENCODING SOURCE, where LIST has one "file TAB name in the pack" per line. */
public class Dump {
    static Trees trees;
    static Elements elements;
    static Types types;
    static SourcePositions positions;
    static final Map<CompilationUnitTree, String> names = new HashMap<>();
    static final Set<Tree> written = Collections.newSetFromMap(new IdentityHashMap<>());
    static final Set<TypeElement> project = new LinkedHashSet<>();
    static final Map<TypeElement, Set<TypeElement>> closures = new HashMap<>();
    static final Map<TypeElement, List<TypeElement>> below = new HashMap<>();
    static final Map<String, List<ExecutableElement>> memo = new HashMap<>();
    static final Map<ExecutableElement, Integer> number = new HashMap<>();
    static PrintWriter out;

    public static void main(String[] a) throws Exception {
        Map<String, String> files = new LinkedHashMap<>();
        for (String line : Files.readAllLines(Paths.get(a[1]))) {
            String[] p = line.split("\t");
            files.put(Paths.get(p[0]).toAbsolutePath().toString(), p[1]);
        }
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        DiagnosticCollector<JavaFileObject> diagnostics = new DiagnosticCollector<>();
        StandardJavaFileManager manager = compiler.getStandardFileManager(diagnostics, null, Charset.forName(a[3]));
        List<String> options = new ArrayList<>(Arrays.asList("-classpath", a[2], "-encoding", a[3], "-proc:none", "-nowarn", "-Xmaxerrs", "100000",
                "-XDshould-stop.at=FLOW", "-Xprefer:source", "-implicit:none"));
        if (!a[4].equals("-")) options.addAll(Arrays.asList("-source", a[4]));
        JavacTask task = (JavacTask) compiler.getTask(null, manager, diagnostics, options, null, manager.getJavaFileObjectsFromStrings(files.keySet()));
        trees = Trees.instance(task);
        elements = task.getElements();
        types = task.getTypes();
        positions = trees.getSourcePositions();
        List<CompilationUnitTree> units = new ArrayList<>();
        for (CompilationUnitTree u : task.parse()) {
            units.add(u);
            names.put(u, files.get(Paths.get(u.getSourceFile().toUri()).toString()));
            new TreeScanner<Void, Void>() {
                @Override public Void scan(Tree t, Void v) {
                    if (t != null) written.add(t);
                    return super.scan(t, v);
                }
            }.scan(u, null);
        }
        task.analyze();
        out = new PrintWriter(a[0], "UTF-8");
        for (CompilationUnitTree u : units) {
            new TreePathScanner<Void, Void>() {
                @Override public Void visitClass(ClassTree t, Void v) {
                    Element e = trees.getElement(getCurrentPath());
                    if (e instanceof TypeElement) project.add((TypeElement) e);
                    return super.visitClass(t, v);
                }
            }.scan(u, null);
        }
        for (TypeElement t : project)
            for (TypeElement up : closure(t)) below.computeIfAbsent(up, k -> new ArrayList<>()).add(t);
        for (CompilationUnitTree u : units) new Calls().scan(u, null);
        int errors = 0;
        Set<String> broken = new TreeSet<>();
        List<String> first = new ArrayList<>();
        for (Diagnostic<? extends JavaFileObject> d : diagnostics.getDiagnostics()) {
            if (d.getKind() != Diagnostic.Kind.ERROR) continue;
            errors++;
            String n = d.getSource() == null ? "?" : files.getOrDefault(Paths.get(d.getSource().toUri()).toString(), "?");
            broken.add(n);
            if (first.size() < 5) first.add(n + ":" + d.getLineNumber() + " " + d.getMessage(Locale.ROOT).split("\n")[0]);
        }
        record("k", "meta", "files", files.size(), "errors", errors, "broken", new ArrayList<>(broken), "first", first);
        out.close();
    }

    static Set<TypeElement> closure(TypeElement t) {
        Set<TypeElement> got = closures.get(t);
        if (got != null) return got;
        got = new LinkedHashSet<>();
        closures.put(t, got);
        got.add(t);
        for (TypeMirror up : types.directSupertypes(t.asType())) {
            Element e = types.asElement(up);
            if (e instanceof TypeElement) got.addAll(closure((TypeElement) e));
        }
        return got;
    }

    static boolean writtenMethod(Element e) {
        TreePath p = trees.getPath(e);
        return p != null && p.getLeaf() instanceof MethodTree && written.contains(p.getLeaf());
    }

    static long line(CompilationUnitTree u, long position) {
        return u.getLineMap().getLineNumber(position);
    }

    /** [file, first line, name, simple erased parameter types, abstract] of a method that has its text in the project, else null. */
    static Object declaration(ExecutableElement m) {
        if (!writtenMethod(m)) return null;
        TreePath p = trees.getPath(m);
        CompilationUnitTree u = p.getCompilationUnit();
        return Arrays.asList(names.get(u), line(u, positions.getStartPosition(u, p.getLeaf())), m.getSimpleName().toString(), parameters(m),
                m.getModifiers().contains(Modifier.ABSTRACT) ? 1 : 0);
    }

    static List<String> parameters(ExecutableElement m) {
        List<String> ps = new ArrayList<>();
        for (VariableElement v : m.getParameters()) ps.add(simple(types.erasure(v.asType())));
        return ps;
    }

    static String simple(TypeMirror t) {
        if (t.getKind() == TypeKind.ARRAY) return simple(((ArrayType) t).getComponentType()) + "[]";
        Element e = types.asElement(t);
        return e != null ? e.getSimpleName().toString() : t.toString();
    }

    static List<Object> declarations(Collection<ExecutableElement> ms) {
        List<Object> got = new ArrayList<>();
        for (ExecutableElement m : ms) {
            Object d = declaration(m);
            if (d != null) got.add(d);
        }
        return got;
    }

    static ExecutableElement own(TypeElement c, ExecutableElement m, TypeElement in) {
        for (ExecutableElement x : ElementFilter.methodsIn(c.getEnclosedElements()))
            if (x.getSimpleName().equals(m.getSimpleName()) && (x.equals(m) || elements.overrides(x, m, in))) return x;
        return null;
    }

    /** The body that an object of the concrete class x runs for m. */
    static ExecutableElement implementation(TypeElement x, ExecutableElement m) {
        for (TypeElement c = x; c != null; ) {
            ExecutableElement got = own(c, m, x);
            if (got != null && !got.getModifiers().contains(Modifier.ABSTRACT)) return got;
            Element up = types.asElement(c.getSuperclass());
            c = up instanceof TypeElement ? (TypeElement) up : null;
        }
        for (TypeElement c : closure(x)) {
            if (c.getKind() != ElementKind.INTERFACE) continue;
            ExecutableElement got = own(c, m, x);
            if (got != null && got.getModifiers().contains(Modifier.DEFAULT)) return got;
        }
        return null;
    }

    /** Bodies that can run when m is called on a value of the static type r. */
    static List<ExecutableElement> runs(ExecutableElement m, TypeElement r) {
        String key = "r" + id(m) + " " + System.identityHashCode(r);
        List<ExecutableElement> got = memo.get(key);
        if (got != null) return got;
        Set<ExecutableElement> set = new LinkedHashSet<>();
        for (TypeElement x : below.getOrDefault(r, Collections.emptyList())) {
            if (x.getKind() == ElementKind.INTERFACE || x.getKind() == ElementKind.ANNOTATION_TYPE || x.getModifiers().contains(Modifier.ABSTRACT)) continue;
            ExecutableElement i = implementation(x, m);
            if (i != null) set.add(i);
        }
        memo.put(key, got = new ArrayList<>(set));
        return got;
    }

    /** m and every method of the project that overrides it in some class. */
    static List<ExecutableElement> overriding(ExecutableElement m) {
        String key = "o" + id(m);
        List<ExecutableElement> got = memo.get(key);
        if (got != null) return got;
        Set<ExecutableElement> set = new LinkedHashSet<>();
        set.add(m);
        for (TypeElement x : below.getOrDefault((TypeElement) m.getEnclosingElement(), Collections.emptyList()))
            for (TypeElement c : closure(x)) {
                ExecutableElement i = project.contains(c) ? own(c, m, x) : null;
                if (i != null) set.add(i);
            }
        memo.put(key, got = new ArrayList<>(set));
        return got;
    }

    static int id(ExecutableElement m) {
        return number.computeIfAbsent(m, k -> number.size());
    }

    /** The written constructor that runs when c is one that nobody wrote. */
    static ExecutableElement above(ExecutableElement c) {
        TypeElement type = (TypeElement) c.getEnclosingElement();
        List<String> want = parameters(c);
        while (true) {
            Element up = types.asElement(type.getSuperclass());
            if (!(up instanceof TypeElement) || !project.contains(up)) return null;
            type = (TypeElement) up;
            ExecutableElement same = null;
            for (ExecutableElement x : ElementFilter.constructorsIn(type.getEnclosedElements()))
                if (parameters(x).equals(want)) same = x;
            if (same == null)
                for (ExecutableElement x : ElementFilter.constructorsIn(type.getEnclosedElements()))
                    if (x.getParameters().size() == want.size() || x.isVarArgs() && x.getParameters().size() - 1 <= want.size()) same = x;
            if (same == null) return null;
            if (writtenMethod(same)) return same;
            want = parameters(same);
        }
    }

    /** [file, first line] of the project classes below a type of a library, "all" for Object. */
    static Object subclasses(TypeElement r) {
        if (r.getQualifiedName().contentEquals("java.lang.Object")) return "all";
        List<Object> got = new ArrayList<>();
        for (TypeElement x : below.getOrDefault(r, Collections.emptyList())) {
            TreePath p = trees.getPath(x);
            if (p != null) got.add(Arrays.asList(names.get(p.getCompilationUnit()), line(p.getCompilationUnit(), positions.getStartPosition(p.getCompilationUnit(), p.getLeaf()))));
        }
        return got;
    }

    static void record(Object... pairs) {
        StringBuilder b = new StringBuilder("{");
        for (int i = 0; i < pairs.length; i += 2) {
            if (i > 0) b.append(',');
            json(b, pairs[i]);
            b.append(':');
            json(b, pairs[i + 1]);
        }
        out.println(b.append('}'));
    }

    static void json(StringBuilder b, Object o) {
        if (o == null) b.append("null");
        else if (o instanceof Number || o instanceof Boolean) b.append(o);
        else if (o instanceof Collection) {
            b.append('[');
            boolean first = true;
            for (Object x : (Collection<?>) o) {
                if (!first) b.append(',');
                first = false;
                json(b, x);
            }
            b.append(']');
        } else {
            b.append('"');
            for (char c : o.toString().toCharArray()) {
                if (c == '"' || c == '\\') b.append('\\').append(c);
                else if (c < 32 || c > 126) b.append(String.format("\\u%04x", (int) c));
                else b.append(c);
            }
            b.append('"');
        }
    }

    static class Calls extends TreePathScanner<Void, Void> {
        @Override public Void visitImport(ImportTree t, Void v) { return null; }
        @Override public Void visitAnnotation(AnnotationTree t, Void v) { return null; }

        /** A call that nobody writes: of the method `name` without parameters on a value of the type of `value`. */
        void added(String how, ExpressionTree value, String name) {
            TreePath path = new TreePath(getCurrentPath(), value);
            TypeMirror t = trees.getTypeMirror(path);
            Element r = t == null || t.getKind() == TypeKind.ERROR || t.getKind() == TypeKind.ARRAY ? null : types.asElement(types.erasure(t));
            if (!(r instanceof TypeElement)) return;
            CompilationUnitTree u = getCurrentPath().getCompilationUnit();
            List<Object> in = caller();
            if (in == null) return;
            for (ExecutableElement m : ElementFilter.methodsIn(elements.getAllMembers((TypeElement) r))) {
                if (!m.getSimpleName().contentEquals(name) || !m.getParameters().isEmpty()) continue;
                List<Object> expected = declarations(runs(m, (TypeElement) r));
                if (!expected.isEmpty())
                    record("k", "added", "how", how, "file", names.get(u), "line", line(u, positions.getStartPosition(u, value)), "in", in,
                            "name", name, "receiver", elements.getBinaryName((TypeElement) r).toString(), "expected", expected);
                return;
            }
        }

        @Override public Void visitEnhancedForLoop(EnhancedForLoopTree t, Void v) {
            added("for", t.getExpression(), "iterator");
            return super.visitEnhancedForLoop(t, v);
        }

        @Override public Void visitTry(TryTree t, Void v) {
            for (Tree r : t.getResources()) {
                if (r instanceof VariableTree && ((VariableTree) r).getInitializer() != null) added("try", ((VariableTree) r).getInitializer(), "close");
                else if (r instanceof ExpressionTree) added("try", (ExpressionTree) r, "close");
            }
            return super.visitTry(t, v);
        }

        @Override public Void visitBinary(BinaryTree t, Void v) {
            if (t.getKind() == Tree.Kind.PLUS) {
                TypeMirror sum = trees.getTypeMirror(getCurrentPath());
                if (sum != null && sum.toString().equals("java.lang.String"))
                    for (ExpressionTree x : Arrays.asList(t.getLeftOperand(), t.getRightOperand())) added("text", x, "toString");
            }
            return super.visitBinary(t, v);
        }

        boolean inLambda() {
            for (TreePath p = getCurrentPath(); p != null; p = p.getParentPath()) {
                if (p.getLeaf() instanceof LambdaExpressionTree) return true;
                if (p.getLeaf() instanceof MethodTree) return false;
            }
            return false;
        }

        /** [first line, name] of the member of a class in which the current node stands, the way the graph names methods. */
        List<Object> caller() {
            CompilationUnitTree u = getCurrentPath().getCompilationUnit();
            for (TreePath p = getCurrentPath(); p.getParentPath() != null; p = p.getParentPath()) {
                if (!(p.getParentPath().getLeaf() instanceof ClassTree)) continue;
                Tree t = p.getLeaf();
                String name;
                if (t instanceof MethodTree) name = ((MethodTree) t).getName().toString();
                else if (t instanceof BlockTree) name = ((BlockTree) t).isStatic() ? "<clinit>" : "<init>";
                else if (t instanceof VariableTree) {
                    Element e = trees.getElement(p);
                    name = e != null && e.getModifiers().contains(Modifier.STATIC) ? "<clinit>" : "<init>";
                } else continue;
                return Arrays.asList(line(u, positions.getStartPosition(u, t)), name);
            }
            return null;
        }

        TypeElement enclosing(Element member) {
            for (TreePath p = getCurrentPath(); p != null; p = p.getParentPath()) {
                if (!(p.getLeaf() instanceof ClassTree)) continue;
                Element c = trees.getElement(p);
                if (c instanceof TypeElement && closure((TypeElement) c).contains(member.getEnclosingElement())) return (TypeElement) c;
            }
            return (TypeElement) member.getEnclosingElement();
        }

        void call(String kind, String name, long position, Element e, ExpressionTree qualifier, TreePath qualifierPath) {
            CompilationUnitTree u = getCurrentPath().getCompilationUnit();
            List<Object> in = caller();
            if (in == null || position < 0) return;
            long start = positions.getStartPosition(u, getCurrentPath().getLeaf());
            long column = u.getLineMap().getColumnNumber(start < 0 ? position : start);
            if (!(e instanceof ExecutableElement) || !(e.getEnclosingElement() instanceof TypeElement)) {
                record("k", "call", "kind", kind, "file", names.get(u), "line", line(u, position), "col", column, "in", in, "name", name, "unknown", true);
                return;
            }
            ExecutableElement m = (ExecutableElement) e;
            TypeElement owner = (TypeElement) m.getEnclosingElement();
            boolean sup = qualifier != null && (qualifier.toString().equals("super") || qualifier.toString().endsWith(".super"));
            boolean virtual = m.getKind() == ElementKind.METHOD && !m.getModifiers().contains(Modifier.STATIC) && !m.getModifiers().contains(Modifier.PRIVATE)
                    && !m.getModifiers().contains(Modifier.FINAL) && !owner.getModifiers().contains(Modifier.FINAL) && !sup;
            TypeElement receiver = owner;
            if (virtual && qualifierPath != null) {
                TypeMirror t = trees.getTypeMirror(qualifierPath);
                Element r = t == null || t.getKind() == TypeKind.ERROR ? null : types.asElement(types.erasure(t));
                if (r instanceof TypeElement) receiver = (TypeElement) r;
            } else if (virtual) receiver = enclosing(m);
            List<ExecutableElement> expected, allowed;
            if (virtual) {
                expected = runs(m, receiver);
                allowed = overriding(m);
            } else {
                ExecutableElement real = m.getKind() == ElementKind.CONSTRUCTOR && !writtenMethod(m) && project.contains(owner) ? above(m) : m;
                expected = real == null || real.getModifiers().contains(Modifier.ABSTRACT) ? Collections.emptyList() : Collections.singletonList(real);
                allowed = real == null || real == m ? Collections.singletonList(m) : Arrays.asList(m, real);
            }
            String flat = elements.getBinaryName(owner).toString();
            record("k", "call", "kind", kind, "file", names.get(u), "line", line(u, position), "col", column, "in", in, "name", name,
                    "owner", flat, "mine", project.contains(owner), "params", parameters(m), "abstract", m.getModifiers().contains(Modifier.ABSTRACT),
                    "text", writtenMethod(m), "virtual", virtual, "receiver", elements.getBinaryName(receiver).toString(),
                    "target", declaration(m), "expected", declarations(expected), "allowed", declarations(allowed),
                    "below", project.contains(owner) ? null : subclasses(receiver), "lambda", inLambda());
        }

        @Override public Void visitMethodInvocation(MethodInvocationTree t, Void v) {
            super.visitMethodInvocation(t, v);
            CompilationUnitTree u = getCurrentPath().getCompilationUnit();
            ExpressionTree select = t.getMethodSelect();
            TreePath sp = new TreePath(getCurrentPath(), select);
            Element e = trees.getElement(sp);
            ExpressionTree qualifier = null;
            TreePath qp = null;
            String name = select.toString();
            long position = positions.getStartPosition(u, t);
            if (select instanceof MemberSelectTree) {
                qualifier = ((MemberSelectTree) select).getExpression();
                qp = new TreePath(sp, qualifier);
                name = ((MemberSelectTree) select).getIdentifier().toString();
                long end = positions.getEndPosition(u, select);
                if (end > 0) position = end - 1;
            } else if (select instanceof IdentifierTree) name = ((IdentifierTree) select).getName().toString();
            if (!written.contains(t)) {
                List<Object> in = caller();
                MethodTree in_method = null;
                for (TreePath p = getCurrentPath(); p != null && in_method == null; p = p.getParentPath())
                    if (p.getLeaf() instanceof MethodTree) in_method = (MethodTree) p.getLeaf();
                if (in != null && in_method != null && written.contains(in_method) && e instanceof ExecutableElement) {
                    ExecutableElement m = (ExecutableElement) e;
                    ExecutableElement real = writtenMethod(m) ? m : above(m);
                    if (real != null && writtenMethod(real))
                        record("k", "implicit", "file", names.get(u), "line", in.get(0), "in", in, "target", declaration(real));
                }
                return null;
            }
            if (name.equals("this") || name.equals("super")) call(name, "<init>", position, e, null, null);
            else call("invoke", name, position, e, qualifier, qp);
            return null;
        }

        @Override public Void visitNewClass(NewClassTree t, Void v) {
            CompilationUnitTree u = getCurrentPath().getCompilationUnit();
            scan(t.getEnclosingExpression(), v);
            scan(t.getArguments(), v);
            Element e = trees.getElement(getCurrentPath());
            if (t.getClassBody() != null && e instanceof ExecutableElement) {
                TypeElement c = (TypeElement) e.getEnclosingElement();
                ExecutableElement anonymous = (ExecutableElement) e;
                ExecutableElement real = project.contains(c) ? above(anonymous) : null;
                List<Object> in = caller();
                long position = positions.getStartPosition(u, t);
                if (in != null)
                    record("k", "call", "kind", "anonymous", "file", names.get(u), "line", line(u, position), "col", u.getLineMap().getColumnNumber(position),
                            "in", in, "name", "<init>", "owner", elements.getBinaryName(c).toString(), "mine", true, "params", parameters(anonymous),
                            "abstract", false, "text", false, "virtual", false, "receiver", "", "target", null,
                            "expected", real == null ? new ArrayList<>() : declarations(Collections.singletonList(real)),
                            "allowed", real == null ? new ArrayList<>() : declarations(Collections.singletonList(real)));
            } else call("new", "<init>", positions.getStartPosition(u, t), e, null, null);
            scan(t.getClassBody(), v);
            return null;
        }

        @Override public Void visitMemberReference(MemberReferenceTree t, Void v) {
            super.visitMemberReference(t, v);
            CompilationUnitTree u = getCurrentPath().getCompilationUnit();
            boolean make = t.getMode() == MemberReferenceTree.ReferenceMode.NEW;
            call("reference", make ? "<init>" : t.getName().toString(), positions.getStartPosition(u, t), trees.getElement(getCurrentPath()),
                    t.getQualifierExpression(), new TreePath(getCurrentPath(), t.getQualifierExpression()));
            return null;
        }

        @Override public Void visitLambdaExpression(LambdaExpressionTree t, Void v) {
            CompilationUnitTree u = getCurrentPath().getCompilationUnit();
            TypeMirror type = trees.getTypeMirror(getCurrentPath());
            Element e = type == null ? null : types.asElement(type);
            List<Object> in = caller();
            if (in != null) {
                long position = positions.getStartPosition(u, t);
                record("k", "lambda", "file", names.get(u), "line", line(u, position), "col", u.getLineMap().getColumnNumber(position), "in", in,
                        "interface", e instanceof TypeElement ? elements.getBinaryName((TypeElement) e).toString() : null, "mine", project.contains(e));
            }
            return super.visitLambdaExpression(t, v);
        }

        @Override public Void visitIdentifier(IdentifierTree t, Void v) {
            field(t.getName().toString());
            return super.visitIdentifier(t, v);
        }

        @Override public Void visitMemberSelect(MemberSelectTree t, Void v) {
            field(t.getIdentifier().toString());
            return super.visitMemberSelect(t, v);
        }

        void field(String name) {
            if (name.equals("this") || name.equals("super") || name.equals("class")) return;
            Element e = trees.getElement(getCurrentPath());
            if (e == null || e.getKind() != ElementKind.FIELD && e.getKind() != ElementKind.ENUM_CONSTANT) return;
            if (!(e.getEnclosingElement() instanceof TypeElement) || !written.contains(getCurrentPath().getLeaf())) return;
            CompilationUnitTree u = getCurrentPath().getCompilationUnit();
            List<Object> in = caller();
            if (in == null) return;
            TreePath p = getCurrentPath();
            boolean element = false, label = false;
            while (p.getParentPath().getLeaf() instanceof ParenthesizedTree) p = p.getParentPath();
            if (p.getParentPath().getLeaf() instanceof CaseTree) label = true;
            while (p.getParentPath().getLeaf() instanceof ArrayAccessTree && ((ArrayAccessTree) p.getParentPath().getLeaf()).getExpression() == p.getLeaf()) {
                p = p.getParentPath();
                element = true;
            }
            Tree parent = p.getParentPath().getLeaf(), node = p.getLeaf();
            boolean write = false, read = true;
            if (parent instanceof AssignmentTree && ((AssignmentTree) parent).getVariable() == node) {
                write = true;
                read = false;
            } else if (parent instanceof CompoundAssignmentTree && ((CompoundAssignmentTree) parent).getVariable() == node) write = true;
            else if (parent instanceof UnaryTree && (parent.getKind().name().endsWith("INCREMENT") || parent.getKind().name().endsWith("DECREMENT"))) write = true;
            TypeElement owner = (TypeElement) e.getEnclosingElement();
            TreePath op = trees.getPath(owner);
            Object declared = null;
            if (project.contains(owner) && op != null) {
                CompilationUnitTree cu = op.getCompilationUnit();
                declared = Arrays.asList(names.get(cu), line(cu, positions.getStartPosition(cu, op.getLeaf())), owner.getSimpleName().toString());
            }
            long start = positions.getStartPosition(u, getCurrentPath().getLeaf());
            long end = positions.getEndPosition(u, getCurrentPath().getLeaf());
            record("k", "field", "file", names.get(u), "line", line(u, end > 0 ? end - 1 : start), "col", u.getLineMap().getColumnNumber(start), "in", in,
                    "owner", elements.getBinaryName(owner).toString(), "declared", declared, "name", name, "read", read, "write", write,
                    "element", element, "label", label, "constant", ((VariableElement) e).getConstantValue() != null);
        }
    }
}
