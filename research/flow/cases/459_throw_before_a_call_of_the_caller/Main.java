public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        try {
            check();
            outer();
        } catch (IllegalStateException e) {
        }
        ping();
    }

    static void outer() {
        inner();
    }

    static void inner() {
        LOG.info("inner"); // LOG
    }

    static void check() {
        if (limit() > 0) throw new IllegalStateException(); // CAUSE: > 0 -> >= 0
    }

    static int limit() {
        return 0;
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
