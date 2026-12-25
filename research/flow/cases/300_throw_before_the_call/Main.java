public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        try {
            run();
        } catch (IllegalStateException e) {
            ping();
        }
    }

    static void run() {
        guard();
        work();
    }

    static void guard() {
        if (Limits.closed()) {
            throw new IllegalStateException();
        }
    }

    static void work() {
        LOG.info("done"); // LOG
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Limits {
    static boolean closed() {
        return false; // CAUSE: false -> true
    }
}
