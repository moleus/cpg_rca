public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(kind((long) 5)); // LOG
        kind(1);
        ping();
    }

    static String kind(int v) { // NOT
        return "i"; // EDIT: "i" -> "I"
    }

    static String kind(long v) {
        return "l"; // CAUSE: "l" -> "L"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
