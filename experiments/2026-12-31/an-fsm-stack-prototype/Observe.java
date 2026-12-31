package toys;

import java.io.PrintStream;

public class Observe {
    static void run(String name, Runnable test) {
        System.out.println("@" + name);
        test.run();
    }
    public static void main(String[] args) {
        // Preserve the actual emitting call site even if two literals are identical.
        System.setErr(new PrintStream(System.err) {
            @Override public void println(String word) {
                StackTraceElement where = new Throwable().getStackTrace()[1];
                if (!where.getClassName().equals("toys.Toys")) throw new AssertionError(where);
                System.out.println(where.getLineNumber() + " " + word);
            }
        });
        run("adjacent", Toys::adjacent);
        run("separated", Toys::separated);
        run("tail", Toys::tail);
        run("combined", Toys::combined);
        for (boolean x : new boolean[]{true, false}) {
            run("join", () -> Toys.join(x));
            run("twins", () -> Toys.twins(x));
            run("correlated", () -> Toys.correlated(x));
            for (boolean y : new boolean[]{true, false}) {
                run("empty", () -> Toys.empty(x, y));
            }
        }
        for (int i = 0; i <= 16; ++i) {
            final int n = i;
            run("loop", () -> Toys.loop(n));
            run("recurse", () -> Toys.recurse(n));
            run("mutual", () -> Toys.mutual(n));
            run("silentPush", () -> Toys.silentPush(n));
        }
        for (int i = 0; i < 64; ++i) {
            final int n = i;
            run("tree", () -> Toys.tree(n));
        }
    }
}
