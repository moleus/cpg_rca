import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.List;
import org.junit.runner.JUnitCore;
import org.junit.runner.Request;
import org.junit.runner.Result;

/** One test method in this JVM. java Driver CLASS METHOD OUT SECONDS; the record has the outcome, the frames of the first failure (cause first), covered mutants, calls and pairs. */
public final class Driver {
    static PrintWriter out;

    public static void main(String[] args) throws Exception {
        Thread main = Thread.currentThread();
        String file = args[2];
        Thread watch = new Thread(() -> {
            try {
                Thread.sleep(Long.parseLong(args[3]) * 1000);
            } catch (InterruptedException e) {
                return;
            }
            finish(file, "TIME", main.getStackTrace(), null);
        });
        watch.setDaemon(true);
        watch.start();
        Result r = new JUnitCore().run(Request.method(Class.forName(args[0], false, Driver.class.getClassLoader()), args[1]));
        rt.Rt.on = false;
        if (r.getRunCount() == 0) finish(file, "NONE", null, null);
        else if (r.wasSuccessful()) finish(file, "PASS", null, null);
        else {
            Throwable t = r.getFailures().get(0).getException();
            if (String.valueOf(t.getMessage()).startsWith("No tests found")) {         // JUnit hides why the class could not be read
                try {
                    Class.forName(args[0]).getMethods();
                } catch (Throwable e) {
                    t = e;
                }
            }
            finish(file, "FAIL", null, t);
        }
    }

    static synchronized void finish(String file, String outcome, StackTraceElement[] here, Throwable t) {
        rt.Rt.on = false;
        try (PrintWriter w = new PrintWriter(file + ".part", "UTF-8")) {
            List<Throwable> chain = new ArrayList<>();
            for (Throwable x = t; x != null && !chain.contains(x) && chain.size() < 20; x = x.getCause()) chain.add(x);
            w.println("O\t" + outcome + "\t" + (t == null ? "" : t.getClass().getName() + "\t" + String.valueOf(t.getMessage()).replaceAll("\\s+", " ").replaceAll("(.{200}).*", "$1")));
            if (here != null) frames(w, "stopped", here);
            for (int i = chain.size() - 1; i >= 0; i--) frames(w, chain.get(i).getClass().getName(), chain.get(i).getStackTrace());
            for (int i = major.mutation.Config.COVERED.nextSetBit(0); i >= 0; i = major.mutation.Config.COVERED.nextSetBit(i + 1)) w.println("X\t" + i);
            rt.Rt.dump(w);
            w.println("END");
        } catch (Throwable e) {
            e.printStackTrace();
        }
        new java.io.File(file + ".part").renameTo(new java.io.File(file));
        Runtime.getRuntime().halt(0);
    }

    static void frames(PrintWriter w, String name, StackTraceElement[] frames) {
        w.println("B\t" + name);
        for (int i = 0; i < frames.length && i < 1000; i++) w.println("F\t" + frames[i].getClassName() + "\t" + frames[i].getMethodName() + "\t" + Math.max(0, frames[i].getLineNumber()));
    }
}
