import com.sun.source.util.JavacTask;
import java.io.*;
import java.util.List;
import java.util.Locale;
import javax.tools.ToolProvider;
import static java.nio.charset.StandardCharsets.UTF_8;

/** Parse only. Record the exact JDK 21 speculative scanner assertion per source. */
final class FourteenthParser {
    static boolean known(Throwable e) {
        while (e.getCause() != null) e = e.getCause();
        if (!(e instanceof AssertionError) || e.getStackTrace().length == 0) return false;
        StackTraceElement frame = e.getStackTrace()[0];
        return frame.getClassName().equals("com.sun.tools.javac.parser.VirtualParser$VirtualScanner")
                && frame.getMethodName().equals("errPos");
    }
    public static void main(String[] args) throws Exception {
        var compiler = ToolProvider.getSystemJavaCompiler();
        var input = new DataInputStream(new BufferedInputStream(System.in));
        try (var fm = compiler.getStandardFileManager(null, Locale.ROOT, UTF_8)) {
            while (true) {
                int n = input.readInt();
                if (n == 0) break;
                String name = new String(input.readNBytes(n), UTF_8);
                var file = new Whole.Source(name, 0, input.readNBytes(input.readInt()));
                var task = (JavacTask) compiler.getTask(null, fm, d -> {},
                        List.of("-proc:none", "-implicit:none", "-classpath", "/nonexistent-whole-graph-empty",
                            "-sourcepath", "/nonexistent-whole-graph-empty", "-Xmaxerrs", "1000000"),
                        null, List.of(file));
                try {
                    if (!task.parse().iterator().hasNext()) throw new IOException(name);
                    System.out.println("OK");
                } catch (IllegalStateException | AssertionError failure) {
                    if (!known(failure)) throw failure;
                    System.out.println("JDK21");
                }
            }
        }
    }
}
