public class Main {
    static final Logger LOG = new Logger();
    static int skipped;

    public static void main(String[] args) {
        try {
            second(1);
        } catch (IllegalStateException e) {
            skipped++;
        }
        try {
            first(3);
        } catch (IllegalStateException e) {
            LOG.error("request failed"); // LOG
        }
        report();
    }

    static void first(int n) {
        if (n > 2) { // CAUSE: n > 2 -> n > 9
            second(n);
        }
    }

    static void second(int n) {
        if (n > 5) {
            first(n - 5);
        }
        third();
    }

    static void third() {
        throw new IllegalStateException("closed");
    }

    static void report() { // NOT
        skipped = 0; // EDIT: 0 -> 1
    }
}
