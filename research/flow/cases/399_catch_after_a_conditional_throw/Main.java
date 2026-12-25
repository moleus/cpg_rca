public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        run();
        ping();
    }

    static void run() {
        try {
            if (closed()) {
                throw new IllegalStateException();
            }
        } catch (IllegalStateException e) {
            show();
        }
    }

    static void show() {
        LOG.info("bad"); // LOG
    }

    static boolean closed() {
        return true; // CAUSE: true -> false
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
