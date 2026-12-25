public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(join("a", "b", tail())); // LOG
        ping();
    }

    static String join(String head, String... rest) {
        return head + rest[1];
    }

    static String tail() {
        return "c"; // CAUSE: "c" -> "d"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
