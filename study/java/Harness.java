import ch.qos.logback.classic.Level;
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.LoggerContext;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.AppenderBase;
import java.io.*;
import java.lang.reflect.*;
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;
import lsa.Fault;
import org.junit.runner.Description;
import org.junit.runner.JUnitCore;
import org.junit.runner.Request;
import org.slf4j.LoggerFactory;

/**
 * Runs requests with and without a fault and writes one row per run:
 * id, entry class#method, kind, true method, events.
 * usage: programs <points.tsv> <out.tsv> <runs>  |  tests <points.tsv> <out.tsv> <test classes dir> <faults per test>
 */
public class Harness {
    static final List<String> events = Collections.synchronizedList(new ArrayList<>());
    static volatile Thread requestThread;
    static volatile String testClass, testMethod;
    static volatile Set<Long> before = Set.of();
    static final Map<Integer, String> points = new HashMap<>();
    static PrintWriter out;
    static int rows;

    static class Collect extends AppenderBase<ILoggingEvent> {
        @Override
        protected void append(ILoggingEvent e) {
            StackTraceElement[] stack = e.getCallerData();
            Thread t = Thread.currentThread();
            if (stack.length == 0 || requestThread == null) return;
            if (t == requestThread) {
                if (testClass != null && Arrays.stream(stack).noneMatch(
                        f -> f.getClassName().equals(testClass) && f.getMethodName().equals(testMethod))) return;
            } else if (before.contains(t.getId())) return;
            String msg = String.valueOf(e.getFormattedMessage()).replaceAll("[\\t\\n\\r\\u0002\\u0003]", " ");
            if (msg.length() > 300) msg = msg.substring(0, 300);
            if (events.size() < 2000)
                events.add(String.join("\u0003", e.getLevel().toString(), stack[0].getClassName(),
                        "" + stack[0].getLineNumber(), t == requestThread ? "0" : "" + t.getId(), msg));
        }
    }

    static void logging() {
        LoggerContext ctx = (LoggerContext) LoggerFactory.getILoggerFactory();
        ctx.reset();
        ctx.setMaxCallerDataDepth(200);
        Collect a = new Collect();
        a.setContext(ctx);
        a.start();
        Logger root = ctx.getLogger(org.slf4j.Logger.ROOT_LOGGER_NAME);
        root.setLevel(Level.TRACE);
        root.addAppender(a);
    }

    /** runs the body in a fresh request thread; false if it did not finish in time */
    static boolean request(Runnable body) throws InterruptedException {
        events.clear();
        before = Thread.getAllStackTraces().keySet().stream().map(Thread::getId).collect(Collectors.toSet());
        Thread t = new Thread(body, "request");
        t.setDaemon(true);
        t.setUncaughtExceptionHandler((x, e) -> { });
        requestThread = t;
        t.start();
        t.join(10_000);
        boolean done = !t.isAlive();
        if (!done) t.interrupt();
        requestThread = null;
        return done;
    }

    static void row(String entry, String kind, String truth) {
        out.println((rows++) + "\t" + entry + "\t" + kind + "\t" + truth + "\t" + String.join("\u0002", new ArrayList<>(events)));
    }

    public static void main(String[] args) throws Exception {
        for (String l : Files.readAllLines(Paths.get(args[1]))) {
            String[] f = l.split("\t");
            points.put(Integer.parseInt(f[0]), f[1]);
        }
        PrintStream stdout = System.out;
        System.setErr(new PrintStream(OutputStream.nullOutputStream()));
        System.setOut(new PrintStream(OutputStream.nullOutputStream()));
        out = new PrintWriter(args[2], "UTF-8");
        logging();
        int skipped = args[0].equals("programs") ? programs(Integer.parseInt(args[3])) : tests(args[3], Integer.parseInt(args[4]));
        out.close();
        stdout.println("rows=" + rows + " skipped=" + skipped);
        System.exit(0);
    }

    static int programs(int runs) throws Exception {
        Class<?> driver = Class.forName("Driver");
        Method m = driver.getMethod("request", Random.class);
        String entry = "Driver#request";
        for (int s = 0; s < runs; s++) {
            int seed = 1_000_000 + s;
            
            Fault.record();
            request(call(m, random(seed)));
            row(entry, "train", "-");
        }
        for (int s = 0; s < runs; s++) {
            Fault.record();
            request(call(m, random(s)));
            row(entry, "healthy", "-");
            if (!Fault.arm(new Random(31L * s + 7))) continue;
            request(call(m, random(s)));
            if (Fault.fired >= 0) row(entry, "faulty", points.get(Fault.fired));
        }
        try {
            Method natural = driver.getMethod("natural", Random.class);
            String truth = (String) driver.getField("NATURAL_METHOD").get(null);
            for (int s = 0; s < 100; s++) {
                Fault.record();
                request(call(natural, random(s)));
                row(entry, "natural", truth);
            }
        } catch (NoSuchMethodException none) {
            // this program has no data-driven fault
        }
        return 0;
    }

    /** consecutive small seeds give java.util.Random nearly equal first values, so spread them */
    static Random random(long seed) {
        return new Random(seed * 0x9E3779B97F4A7C15L);
    }

    static Runnable call(Method m, Random r) {
        return () -> {
            try {
                m.invoke(null, r);
            } catch (IllegalAccessException e) {
                throw new IllegalStateException(e);
            } catch (InvocationTargetException e) {
                // the request failed with an exception: that is a completed request
            }
        };
    }

    static int tests(String dir, int faults) throws Exception {
        Path root = Paths.get(dir);
        List<String> classes;
        try (Stream<Path> files = Files.walk(root)) {
            classes = files.map(p -> root.relativize(p).toString()).filter(p -> p.endsWith("Test.class") && !p.contains("$"))
                    .map(p -> p.substring(0, p.length() - 6).replace('/', '.')).sorted().collect(Collectors.toList());
        }
        int skipped = 0, hung = 0;
        long deadline = System.currentTimeMillis() + 17 * 60_000;
        for (String name : classes) {
            Class<?> c = Class.forName(name);
            if (Modifier.isAbstract(c.getModifiers())) continue;
            List<Description> leaves = new ArrayList<>();
            leaves(Request.aClass(c).getRunner().getDescription(), leaves);
            for (Description d : leaves) {
                if (System.currentTimeMillis() > deadline || hung > 40) { skipped++; continue; }
                testClass = name;
                testMethod = d.getMethodName().replaceAll("\\[.*", "");
                Runnable body = () -> new JUnitCore().run(Request.method(c, d.getMethodName()));
                String entry = name.replace('.', '/') + "#" + testMethod;
                Fault.record();
                if (!request(body)) { hung++; skipped++; continue; }
                if (events.isEmpty()) continue;
                row(entry, "healthy", "-");
                for (int f = 0; f < faults && System.currentTimeMillis() < deadline; f++) {
                    Fault.record();
                    if (!request(body)) { hung++; break; }
                    if (!Fault.arm(new Random((entry + f).hashCode()))) break;
                    boolean done = request(body);
                    if (!done) { hung++; continue; }
                    if (Fault.fired >= 0) row(entry, "faulty", points.get(Fault.fired));
                }
                out.flush();
            }
        }
        return skipped;
    }

    static void leaves(Description d, List<Description> into) {
        if (d.getChildren().isEmpty() && d.getMethodName() != null) into.add(d);
        for (Description child : d.getChildren()) leaves(child, into);
    }
}
