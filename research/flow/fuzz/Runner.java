import java.io.*;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.*;
import javax.tools.*;

/** Compiles programs in memory and runs their variants. One request per line on stdin, one answer per line on stdout, fields in base64. */
public class Runner {
    static final PrintStream REAL = System.out;
    static final JavaCompiler COMPILER = ToolProvider.getSystemJavaCompiler();
    static final StandardJavaFileManager FILES = COMPILER.getStandardFileManager(null, null, null);
    static final String[] KINDS = {"value", "throw", "caught", "implicit", "hang"};
    static final Set<String> MACHINE = Set.of("ArithmeticException", "NullPointerException", "ArrayIndexOutOfBoundsException", "ClassCastException",
            "NegativeArraySizeException", "ArrayStoreException", "OutOfMemoryError", "ExceptionInInitializerError", "NoClassDefFoundError");

    static class Source extends SimpleJavaFileObject {
        final String text;
        Source(String path, String text) {
            super(URI.create("string:///" + path), Kind.SOURCE);
            this.text = text;
        }
        @Override public CharSequence getCharContent(boolean ignore) {
            return text;
        }
    }

    static class Output extends SimpleJavaFileObject {
        final ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        Output(String name) {
            super(URI.create("mem:///" + name.replace('.', '/') + ".class"), Kind.CLASS);
        }
        @Override public OutputStream openOutputStream() {
            return bytes;
        }
    }

    static class Memory extends ForwardingJavaFileManager<StandardJavaFileManager> {
        final Map<String, Output> made = new HashMap<>();
        Memory() {
            super(FILES);
        }
        @Override public JavaFileObject getJavaFileForOutput(Location l, String name, JavaFileObject.Kind kind, FileObject near) {
            Output o = new Output(name);
            made.put(name, o);
            return o;
        }
    }

    static class Loader extends ClassLoader {
        final Map<String, byte[]> classes;
        Loader(Map<String, byte[]> classes) {
            super(Runner.class.getClassLoader());
            this.classes = classes;
            setDefaultAssertionStatus(true);
        }
        @Override protected Class<?> findClass(String name) throws ClassNotFoundException {
            byte[] b = classes.get(name);
            if (b == null) {
                throw new ClassNotFoundException(name);
            }
            return defineClass(name, b, 0, b.length);
        }
    }

    record Result(String kind, String text, String error, BitSet ran, boolean machine) {}

    static Map<String, byte[]> compile(String blob, StringBuilder errors) {
        List<Source> sources = new ArrayList<>();
        for (String part : blob.split("\u0001")) {
            int k = part.indexOf('\u0000');
            sources.add(new Source(part.substring(0, k), part.substring(k + 1)));
        }
        Memory memory = new Memory();
        DiagnosticCollector<JavaFileObject> notes = new DiagnosticCollector<>();
        boolean ok = COMPILER.getTask(null, memory, notes, List.of("-XDstringConcat=inline", "-proc:none", "-nowarn", "-Xlint:none", "-implicit:none"), null, sources).call();
        if (!ok) {
            notes.getDiagnostics().stream().filter(d -> d.getKind() == Diagnostic.Kind.ERROR).limit(5).forEach(d -> errors.append(
                    d.getSource() == null ? "?" : d.getSource().getName()).append(':').append(d.getLineNumber()).append(": ").append(d.getMessage(Locale.ROOT)).append('\n'));
            return null;
        }
        Map<String, byte[]> out = new HashMap<>();
        memory.made.forEach((n, o) -> out.put(n, o.bytes.toByteArray()));
        return out;
    }

    static Result run(Map<String, byte[]> classes, String main, int[] from, int mark, int way, long limit) throws Exception {
        zz.P.reset(from[0], from[1], mark, way, limit);
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        PrintStream out = new PrintStream(buffer, true, StandardCharsets.UTF_8);
        System.setOut(out);
        Throwable end = null;
        try {
            var m = new Loader(classes).loadClass(main).getDeclaredMethod("main", String[].class);
            m.setAccessible(true);
            m.invoke(null, (Object) new String[0]);
        } catch (java.lang.reflect.InvocationTargetException e) {
            end = e.getCause();
        } catch (Throwable e) {
            end = e;
        } finally {
            System.setOut(REAL);
        }
        String text = buffer.toString(StandardCharsets.UTF_8);
        String kind = "ok";
        if (zz.P.stopped() || end instanceof StackOverflowError) {
            kind = "hang";
        } else if (end != null) {
            Throwable root = end;
            while (root instanceof ExceptionInInitializerError && root.getCause() != null) {
                root = root.getCause();
            }
            StackTraceElement[] at = root.getStackTrace();
            boolean library = at.length > 0 && (at[0].getModuleName() != null) && !(root.getClass().getClassLoader() instanceof Loader);
            kind = library || MACHINE.contains(root.getClass().getSimpleName()) ? "implicit" : "throw";
        }
        return new Result(kind, text, end == null ? "" : end.toString(), zz.P.ran(), zz.P.machine());
    }

    static String b64(String s) {
        return s.isEmpty() ? "=" : Base64.getEncoder().encodeToString(s.getBytes(StandardCharsets.UTF_8));
    }

    static String un64(String s) {
        return s.equals("=") ? "" : new String(Base64.getDecoder().decode(s), StandardCharsets.UTF_8);
    }

    /** Request: main class, plain sources, probed sources, plan "mark,mark;mark" (marks of one method between semicolons), number of starting points.
     *  The runs start from the program as it is and from versions of it with one mark changed that run other methods. */
    static String serve(String line) throws Exception {
        String[] f = line.split(" ");
        String main = un64(f[0]);
        StringBuilder errors = new StringBuilder();
        boolean both = !f[1].equals("=");                   // without the plain sources only the probed form is checked
        Map<String, byte[]> plain = both ? compile(un64(f[1]), errors) : null;
        if (both && plain == null) {
            return "COMPILE " + b64("plain " + errors);
        }
        int[] none = {-1, 0};
        String text = un64(f[2]);
        Map<String, byte[]> probed = compile(text, errors);
        if (probed == null) {
            return "COMPILE " + b64("probed " + errors);
        }
        Result base = run(probed, main, none, -1, 0, 30000);
        if (!base.kind.equals("ok") || base.text.isEmpty()) {
            return "BASE " + b64(base.kind + " " + base.error);
        }
        Result first = both ? run(plain, main, none, -1, 0, Long.MAX_VALUE) : base;
        if (!first.text.equals(base.text) || !run(probed, main, none, -1, 0, 30000).text.equals(base.text)) {
            return "DIFFER " + b64(first.kind + " " + first.error + " " + first.text + " / " + base.text);
        }
        String[] groups = un64(f[3]).isEmpty() ? new String[0] : un64(f[3]).split(";");
        String[] found = new String[groups.length];
        int[] best = new int[groups.length];
        Arrays.fill(best, 9);
        LinkedHashMap<BitSet, int[]> bases = new LinkedHashMap<>();
        bases.put(base.ran, none);
        List<int[]> front = new ArrayList<>(List.of(none));
        int most = f.length > 4 ? Integer.parseInt(f[4]) : 8;
        StringBuilder ran = new StringBuilder();
        for (int b = 0; b < front.size() && b < most; b++) {
            int[] from = front.get(b);
            Result now = b == 0 ? base : run(probed, main, from, -1, 0, 30000);
            if (!now.kind.equals("ok") || now.text.isEmpty()) {
                continue;
            }
            ran.append(from[0]).append(':').append(from[1]).append('=').append(now.ran.toString().replaceAll("[{} ]", "")).append(';');
            if (text.contains("zz.P.on(" + from[0] + ")")) {
                continue;                                  // the plain text has the statement that is deleted here, and it can overwrite a value: only pruning is checked
            }
            long limit = zz.P.steps() * 20 + 3000;
            for (int g = 0; g < groups.length; g++) {
                search:
                for (String item : best[g] == 0 ? new String[0] : groups[g].split(",")) {
                    int mark = Integer.parseInt(item);
                    for (int way = 0; way < 3 && mark != from[0]; way++) {
                        Result r = run(probed, main, from, mark, way, limit);
                        if (!zz.P.hit()) {
                            break;                         // the mark is never reached
                        }
                        if (r.kind.equals("ok") && !r.text.isEmpty() && b == 0 && bases.size() < 40 && bases.putIfAbsent(r.ran, none) == null) {
                            front.add(new int[] {mark, way});       // other methods run: one more program
                        }
                        if (r.text.equals(now.text)) {
                            continue;                      // nothing changed, or only the end of the program after the line
                        }
                        int kind = r.kind.equals("ok") || !r.text.isEmpty() ? r.machine == now.machine ? 0 : 2 : r.kind.equals("throw") ? 1 : r.kind.equals("implicit") ? 3 : 4;
                        if (kind < best[g]) {
                            best[g] = kind;
                            found[g] = mark + ":" + way + ":" + KINDS[kind] + ":" + from[0] + ":" + from[1] + ":" + b64(r.text.isEmpty() ? r.error : r.text);
                        }
                        if (kind == 0) {
                            break search;
                        }
                    }
                }
            }
            if (b == 0 && front.size() > most) {
                Collections.shuffle(front.subList(1, front.size()), new Random(7));
            }
        }
        StringBuilder all = new StringBuilder();
        for (String x : found) {
            all.append(x == null ? "-" : x).append(';');
        }
        return "OK " + b64(base.text) + " " + b64(all.toString()) + " " + b64(ran.toString());
    }

    public static void main(String[] args) throws Exception {
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.US_ASCII), 1 << 16);
        System.setErr(new PrintStream(OutputStream.nullOutputStream()));
        long[] since = {0};
        Thread worker = new Thread(null, () -> {
            try {
                for (String line; (line = in.readLine()) != null; ) {
                    since[0] = System.nanoTime();
                    String answer;
                    try {
                        answer = serve(line);
                    } catch (Throwable e) {
                        answer = "FAILED " + b64(e.toString());
                    }
                    since[0] = 0;
                    REAL.println(answer);
                    REAL.flush();
                }
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
            System.exit(0);
        }, "worker", 512L << 20);
        worker.setDaemon(true);
        worker.start();
        while (true) {
            Thread.sleep(500);
            long t = since[0];
            if (t != 0 && System.nanoTime() - t > 60_000_000_000L) {
                REAL.println("TIMEOUT " + b64("60 s"));
                REAL.flush();
                Runtime.getRuntime().halt(3);
            }
        }
    }
}
