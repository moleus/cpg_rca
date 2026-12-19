import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.tools.*;
import java.util.*;
import java.io.*;
import java.net.URI;
import java.nio.charset.StandardCharsets;

class Boundaries {
    public static void main(String[] args) throws IOException {
        var compiler = ToolProvider.getSystemJavaCompiler();
        var input = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        try (var manager = compiler.getStandardFileManager(null, null, StandardCharsets.UTF_8)) {
            for (String line; (line = input.readLine()) != null;) {
                var text = new String(Base64.getDecoder().decode(line), StandardCharsets.UTF_8);
                var file = new SimpleJavaFileObject(URI.create("string:///Parent.java"), JavaFileObject.Kind.SOURCE) {
                    public CharSequence getCharContent(boolean ignore) { return text; }
                };
                var diagnostics = new DiagnosticCollector<JavaFileObject>();
                var task = (JavacTask) compiler.getTask(null, manager, diagnostics, List.of("-proc:none"), null, List.of(file));
                var unit = task.parse().iterator().next();
                var positions = Trees.instance(task).getSourcePositions();
                var output = new StringJoiner(" ");
                output.add(diagnostics.getDiagnostics().stream().anyMatch(d -> d.getKind() == Diagnostic.Kind.ERROR) ? "1" : "0");
                new TreeScanner<Void,Void>() {
                    public Void visitMethod(MethodTree method, Void context) {
                        if (method.getBody() != null) {
                            long a = positions.getStartPosition(unit, method);
                            long b = positions.getEndPosition(unit, method);
                            if (a >= 0 && b > a) output.add(unit.getLineMap().getLineNumber(a) + "-" + unit.getLineMap().getLineNumber(b - 1));
                        }
                        return super.visitMethod(method, context);
                    }
                }.scan(unit, null);
                System.out.println(output);
            }
        }
    }
}
