public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        try {
            first();
        } catch (IllegalStateException e) {
            LOG.info("failed"); // LOG
        }
        ping();
    }

    static void first() {
        second();
    }

    static void second() {
        if (size() > 1) throw new IllegalStateException();
    }

    static int size() {
        return 2; // CAUSE: 2 -> 0
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
