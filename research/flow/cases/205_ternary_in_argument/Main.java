public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(wrap(size() > limit() ? "big" : "small")); // LOG
        ping();
    }

    static String wrap(String s) {
        return "[" + s + "]";
    }

    static int size() {
        return 5;
    }

    static int limit() {
        return 3; // CAUSE: return 3 -> return 8
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
