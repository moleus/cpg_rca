public class Main {
    static final Logger LOG = new Logger();
    static String held = "none";

    public static void main(String[] args) {
        store();
        LOG.info(held); // LOG
        ping();
    }

    static void store() {
        (held) = source();
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
