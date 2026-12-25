import java.io.PrintWriter;

/** A program instead of a test. java RunMain CLASS OUT */
public final class RunMain {
    public static void main(String[] args) throws Exception {
        try {
            java.lang.reflect.Method m = Class.forName(args[0]).getDeclaredMethod("main", String[].class);
            m.setAccessible(true);
            m.invoke(null, (Object) new String[0]);
        } catch (java.lang.reflect.InvocationTargetException e) {
            System.out.println(e.getCause());
        }
        Thread.sleep(50);
        try (PrintWriter w = new PrintWriter(args[1], "UTF-8")) {
            w.println("O\tPASS\t");
            rt.Rt.dump(w);
            w.println("END");
        }
        Runtime.getRuntime().halt(0);
    }
}
