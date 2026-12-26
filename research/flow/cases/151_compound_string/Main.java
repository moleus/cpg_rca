public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String path = "root";
        path += "/" + part();
        LOG.info(path); // LOG
        ping();
    }

    static String part() {
        return "data"; // CAUSE: "data" -> "logs"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
