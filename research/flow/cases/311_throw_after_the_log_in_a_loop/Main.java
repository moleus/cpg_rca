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
        for (int i = 0; i < 2; i++) {
            LOG.info("step " + i); // LOG
            check();
        }
    }

    static void check() {
        if (Limits.closed()) {
            throw new IllegalStateException();
        }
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
