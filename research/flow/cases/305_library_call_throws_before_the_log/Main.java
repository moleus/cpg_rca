public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        try {
            run();
        } catch (NumberFormatException e) {
            ping();
        }
    }

    static void run() {
        Integer.parseInt(source());
        LOG.info("ok"); // LOG
    }

    static String source() {
        return "12"; // CAUSE: "12" -> "1x"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
