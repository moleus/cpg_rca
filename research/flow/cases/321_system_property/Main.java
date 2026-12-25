public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        System.setProperty("case.mode", source());
        LOG.info(System.getProperty("case.mode")); // LOG
        ping();
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
