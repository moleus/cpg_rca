public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info("" + Mode.FAST.limit()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

enum Mode {
    FAST {
        final int top = Limits.max();

        int limit() {
            return top;
        }
    };

    abstract int limit();
}

class Limits {
    static int max() {
        return 1; // CAUSE: 1 -> 2
    }
}
