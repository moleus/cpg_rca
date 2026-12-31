import java.io.*;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.*;
import javax.tools.*;
import com.sun.source.tree.*;
import com.sun.source.util.*;

// Parse source as data. No attribution, class loading from the input, or annotation processing.
class Methods {
    static final JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
    static final Base64.Encoder b64 = Base64.getEncoder();
    static String encode(String s) {
        return b64.encodeToString(s.getBytes(StandardCharsets.UTF_8));
    }
    static void extract(String source, StandardJavaFileManager files) throws IOException {
        JavaFileObject file = new SimpleJavaFileObject(URI.create("string:///Snapshot.java"),
                JavaFileObject.Kind.SOURCE) {
            public CharSequence getCharContent(boolean ignoreErrors) { return source; }
        };
        var errors = new DiagnosticCollector<JavaFileObject>();
        var task = (JavacTask) compiler.getTask(null, files, errors,
                List.of("-proc:none"), null, List.of(file));
        CompilationUnitTree unit = task.parse().iterator().next();
        for (var d : errors.getDiagnostics())
            if (d.getKind() == Diagnostic.Kind.ERROR)
                throw new IOException("Java parse error at " + d.getLineNumber() + ": " + d.getMessage(Locale.ROOT));
        var pos = Trees.instance(task).getSourcePositions();
        new TreeScanner<Void,String>() {
            public Void visitClass(ClassTree node, String parent) {
                if (node.getSimpleName().length() == 0) return null;
                String owner = parent + node.getSimpleName();
                for (var t : node.getMembers()) {
                    if (t instanceof ClassTree nested) visitClass(nested, owner + "$");
                    if (!(t instanceof MethodTree m) || m.getBody() == null) continue;
                    String params = String.join(",", m.getParameters().stream()
                        .map(p -> p.getType().toString().replaceAll("\\s+", "")).toList());
                    String name = m.getName().toString();
                    String id = owner + "#" + name + "(" + params + ")";
                    int start = (int)pos.getStartPosition(unit,m), end = (int)pos.getEndPosition(unit,m);
                    var calls = new TreeSet<String>();
                    new TreeScanner<Void,Void>() {
                        public Void visitClass(ClassTree nested, Void unused) { return null; }
                        public Void visitMethodInvocation(MethodInvocationTree call, Void unused) {
                            var s = call.getMethodSelect();
                            String target = null;
                            if (s instanceof IdentifierTree i) target = i.getName().toString();
                            if (s instanceof MemberSelectTree e &&
                                (e.getExpression().toString().equals("this") ||
                                 e.getExpression().toString().equals(node.getSimpleName().toString())))
                                target = e.getIdentifier().toString();
                            if (target != null) calls.add(target + "/" + call.getArguments().size());
                            return super.visitMethodInvocation(call, unused);
                        }
                    }.scan(m.getBody(), null);
                    System.out.println(encode(id) + "\t" + encode(name) + "\t" + m.getParameters().size()
                        + "\t" + encode(source.substring(start,end)) + "\t" + encode(String.join(" ", calls)));
                }
                return null;
            }
        }.scan(unit, unit.getPackageName() == null ? "" : unit.getPackageName() + ".");
    }
    public static void main(String[] args) throws IOException {
        if (compiler == null) throw new IOException("Requires JDK compiler API");
        try (var files = compiler.getStandardFileManager(null, Locale.ROOT, StandardCharsets.UTF_8);
             var in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.US_ASCII))) {
            for (String line; (line = in.readLine()) != null;) {
                try {
                    extract(new String(Base64.getDecoder().decode(line), StandardCharsets.UTF_8), files);
                    System.out.println(".");
                } catch (Exception e) {
                    System.out.println("!" + encode(e.toString()));
                }
                System.out.flush();
            }
        }
    }
}
