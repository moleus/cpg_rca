public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info("state " + state()); // LOG
        ping();
    }

    @SuppressWarnings("finally")
    static String state() {
        try {
            return early();
        } finally {
            return late();
        }
    }

    static String early() {
        return "early";
    }

    static String late() {
        return "late"; // CAUSE: "late" -> "last"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
