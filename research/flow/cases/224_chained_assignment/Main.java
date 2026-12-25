public class Main {
    static final Logger LOG = new Logger();
    static String first;
    static String second;

    public static void main(String[] args) {
        store();
        LOG.info(second); // LOG
        ping();
    }

    static void store() {
        first = second = source();
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
