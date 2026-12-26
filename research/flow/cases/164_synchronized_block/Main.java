public class Main {
    static final Logger LOG = new Logger();
    static String held = "none";

    public static void main(String[] args) {
        store();
        LOG.info(held); // LOG
        ping();
    }

    static void store() {
        synchronized (Main.class) {
            held = value();
        }
    }

    static String value() {
        return "v1"; // CAUSE: "v1" -> "v2"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
