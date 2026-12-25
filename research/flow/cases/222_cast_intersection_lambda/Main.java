public class Main {
    static final Logger LOG = new Logger();
    static String held = "none";

    public static void main(String[] args) {
        Runnable task = (Runnable & java.io.Serializable) () -> held = source();
        task.run();
        LOG.info(held); // LOG
        ping();
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
