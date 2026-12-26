public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        try {
            LOG.info(name()); // LOG
        } catch (IllegalStateException e) {
            ping();
        }
    }

    static String name() {
        check();
        return "x";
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
