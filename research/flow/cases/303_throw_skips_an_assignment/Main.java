public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(state()); // LOG
        ping();
    }

    static String state() {
        String s = "bad";
        try {
            check();
            s = "ok";
        } catch (IllegalStateException e) {
            ping();
        }
        return s;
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
