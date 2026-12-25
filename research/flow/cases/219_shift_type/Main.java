public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        long distance = 2L;
        LOG.info(kind(1 << distance)); // LOG
        kind(5L);
        ping();
    }

    static String kind(int v) {
        return "i" + v; // CAUSE: "i" -> "I"
    }

    static String kind(long v) { // NOT
        return "l" + v; // EDIT: "l" -> "L"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
