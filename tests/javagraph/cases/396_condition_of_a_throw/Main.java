public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(state()); // LOG
        ping();
    }

    static String state() {
        String s = "ok";
        try {
            if (closed()) {
                throw new IllegalStateException();
            }
        } catch (IllegalStateException e) {
            s = "bad";
        }
        return s;
    }

    static boolean closed() {
        return false; // CAUSE: false -> true
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
