import java.util.function.IntSupplier;

public class Driver {
    // Separate translation unit outside the CPG. A test failure aborts the oracle.
    static void run(String name, IntSupplier evaluation, Integer expected) {
        System.out.print(name + " ");
        try {
            int value = evaluation.getAsInt();
            if (expected == null || value != expected) throw new AssertionError(name);
            System.out.println(" R " + value);
        } catch (NumberFormatException e) {
            if (expected != null) throw e;
            System.out.println(" X -");
        }
    }

    public static void main(String[] args) {
        String[] inputs = {"4", "bad"};
        for (boolean b : new boolean[]{true, false}) {
            run("plain", () -> Cases.plain(b), b ? 1 : 2);
            run("duplicate", () -> Cases.duplicate(b), b ? 1 : 2);
            int i = b ? 4 : -4;
            run("safe", () -> Cases.safe(i), 4);
            run("noThrow", () -> Cases.noThrow(i), i);
        }
        for (String s : inputs) {
            boolean ok = s.equals("4");
            int value = ok ? 4 : 0;
            run("assigned", () -> Cases.assigned(s), value);
            run("direct", () -> Cases.direct(s), value);
            run("bare", () -> Cases.bare(s), value);
            run("twins", () -> Cases.twins(s), value);
            run("cleanup", () -> Cases.cleanup(s), ok ? 4 : null);
            run("combined", () -> Cases.combined(s), value);
            run("mismatch", () -> Cases.mismatch(s), value);
            run("override", () -> Cases.override(s), 7);
            for (boolean b : new boolean[]{true, false}) {
                run("branch", () -> Cases.branch(b, s), b ? value : 3);
                run("nested", () -> Cases.nested(b, s), b ? value : 3);
            }
            for (String t : inputs) {
                int fallback = t.equals("4") ? 4 : 0;
                run("retry", () -> Cases.retry(s, t), ok ? 4 : fallback);
                run("two", () -> Cases.two(s, t), ok && fallback == 4 ? 8 : 0);
            }
        }
        for (int n = 0; n <= 3; n++) {
            for (int bits = 0; bits < (1 << n); bits++) {
                String[] words = new String[n];
                for (int i = 0; i < n; i++) words[i] = inputs[(bits >> i) & 1];
                run("bounded", () -> Cases.bounded(words), bits + 1 == (1 << n) ? 0 : 4);
            }
        }
    }
}
