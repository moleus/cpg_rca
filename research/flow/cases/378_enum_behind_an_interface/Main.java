public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Speed s = Mode.valueOf("FAST");
        LOG.info("" + s.limit()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

interface Speed {
    int limit();
}

enum Mode implements Speed {
    FAST {
        public int limit() {
            return 1; // CAUSE: 1 -> 2
        }
    }
}
