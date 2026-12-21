import com.sun.source.tree.*;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreeScanner;
import com.sun.source.util.Trees;
import java.io.*;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.*;
import javax.tools.*;

public class EmptyAccumulator {
    static boolean id(Tree t, String name) {
        return t instanceof IdentifierTree i && i.getName().contentEquals(name);
    }

    static boolean number(Tree t, int n) {
        return t instanceof LiteralTree literal && Integer.valueOf(n).equals(literal.getValue());
    }

    static boolean call(Tree t, String name, String method, int n) {
        return t instanceof MethodInvocationTree invocation && invocation.getArguments().size() == n
            && invocation.getMethodSelect() instanceof MemberSelectTree select
            && select.getIdentifier().contentEquals(method) && id(select.getExpression(), name);
    }

    static boolean candidate(MethodTree m) {
        if (m.getBody() == null) return false;
        var body = m.getBody().getStatements();
        if (body.size() != 3 || !(body.get(0) instanceof VariableTree v)
                || !id(v.getType(), "String") || !(v.getInitializer() instanceof LiteralTree literal)
                || !"".equals(literal.getValue()) || !(body.get(1) instanceof EnhancedForLoopTree loop)
                || !(body.get(2) instanceof ReturnTree end)) return false;
        String name = v.getName().toString();
        if (loop.getVariable().getName().contentEquals(name)) return false;
        boolean[] dependent = {false};
        new TreeScanner<Void,Void>() {
            public Void visitIdentifier(IdentifierTree t, Void p) {
                if (id(t, name)) dependent[0] = true;
                return null;
            }
        }.scan(loop.getExpression(), null);
        if (dependent[0]) return false;
        StatementTree s = loop.getStatement();
        if (s instanceof BlockTree b && b.getStatements().size() == 1) s = b.getStatements().get(0);
        if (!(s instanceof ExpressionStatementTree statement)
                || !(statement.getExpression() instanceof CompoundAssignmentTree append)
                || append.getKind() != Tree.Kind.PLUS_ASSIGNMENT || !id(append.getVariable(), name)
                || !call(end.getExpression(), name, "substring", 2)) return false;
        var args = ((MethodInvocationTree)end.getExpression()).getArguments();
        return number(args.get(0), 0) && args.get(1) instanceof BinaryTree sub && sub.getKind() == Tree.Kind.MINUS
            && call(sub.getLeftOperand(), name, "length", 0) && number(sub.getRightOperand(), 1);
    }

    static boolean inspect(String source, long start, long end) throws IOException {
        var compiler = ToolProvider.getSystemJavaCompiler();
        var diagnostics = new DiagnosticCollector<JavaFileObject>();
        var sourceFile = new SimpleJavaFileObject(URI.create("string:///Source.java"), JavaFileObject.Kind.SOURCE) {
            public CharSequence getCharContent(boolean ignore) { return source; }
        };
        try (var files = compiler.getStandardFileManager(diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
            var task = (JavacTask)compiler.getTask(null, files, diagnostics, List.of("-proc:none"), null, List.of(sourceFile));
            var unit = task.parse().iterator().next();
            if (diagnostics.getDiagnostics().stream().anyMatch(d -> d.getKind() == Diagnostic.Kind.ERROR))
                throw new IOException("syntax error in input");
            var positions = Trees.instance(task).getSourcePositions();
            var lines = unit.getLineMap();
            var matches = new ArrayList<MethodTree>();
            new TreeScanner<Void,Void>() {
                public Void visitMethod(MethodTree m, Void p) {
                    long left = positions.getStartPosition(unit, m);
                    long right = positions.getEndPosition(unit, m);
                    if (left >= 0 && right > left && lines.getLineNumber(left) == start
                            && lines.getLineNumber(right - 1) == end) matches.add(m);
                    return super.visitMethod(m, p);
                }
            }.scan(unit, null);
            if (matches.size() != 1) throw new IOException("method count at " + start + "-" + end + " is " + matches.size());
            return candidate(matches.get(0));
        }
    }

    static void controls() throws IOException {
        String base = "class A { String f(String[] data) { String s=\"\"; for(String x:data) s+=x+\",\"; return s.substring(0,s.length()-1); } }";
        for (String good : List.of(base, base.replace("s+=x+\",\";", "{s+=x+\",\";}")))
            if (!inspect(good, 1, 1)) throw new AssertionError(good);
        for (String bad : List.of(base.replace("\"\"", "\"x\""), base.replace("s.length()", "data[0].length()"),
                base.replace("return s.", "if (s.isEmpty()) return s; return s."), base.replace("s+=", "s="),
                base.replace("-1", "-2"), base.replace("substring(0", "substring(1"),
                base.replace(":data", ":(s=\"x\").split(\",\")"), base.replace("String s", "var s"),
                base.replace("s+=x+\",\";", "{ s+=x; s+=\",\"; }")))
            if (inspect(bad, 1, 1)) throw new AssertionError(bad);
        System.out.println("positive=2 negative=9");
        for (int count : List.of(0, 1, 2)) {
            var values = Collections.nCopies(count, "x");
            String acc = "";
            for (String value : values) acc += value + ",";
            int end = acc.length() - 1;
            String alternative = String.join(",", values);
            boolean threw = false;
            String rendered = "";
            try {
                rendered = acc.substring(0, end);
            } catch (StringIndexOutOfBoundsException expected) {
                threw = true;
            }
            if (threw != (count == 0) || !rendered.equals(alternative)) throw new AssertionError(count);
            System.out.printf("count=%d end=%d exception=%b joinLength=%d%n", count, end, threw, alternative.length());
        }
    }

    public static void main(String[] args) throws IOException {
        if (Arrays.equals(args, new String[]{"controls"})) {
            controls();
            return;
        }
        try (var reader = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.US_ASCII))) {
            for (String line; (line = reader.readLine()) != null;) {
                var fields = line.split("\t", -1);
                if (fields.length != 5 || !fields[0].matches("[A-Z0-9]+-[0-9]+") || !fields[1].matches("[0-9]+"))
                    throw new IOException("invalid row");
                String source = new String(Base64.getDecoder().decode(fields[4]), StandardCharsets.UTF_8);
                boolean matches = inspect(source, Long.parseLong(fields[2]), Long.parseLong(fields[3]));
                System.out.printf("%s\t%s\t%d%n", fields[0], fields[1], matches ? 1 : 0);
            }
        }
    }
}
