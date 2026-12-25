public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String state = "ok";
        try {
            fail();
        } catch (IllegalStateException _) {
            state = text();
        }
        LOG.info(state); // LOG
        ping();
    }

    static void fail() {
        throw new IllegalStateException();
    }

    static String text() {
        return "failed"; // CAUSE: "failed" -> "broken"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
