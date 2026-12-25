public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        show("x", "a", tail());
        ping();
    }

    static void show(String head, String... rest) {
        LOG.info(rest[1]); // LOG
    }

    static String tail() {
        return "c"; // CAUSE: "c" -> "d"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
