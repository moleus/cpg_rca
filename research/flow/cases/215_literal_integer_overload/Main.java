public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(kind(0x1F) + kind(017) + kind(0b11)); // LOG
        other();
        ping();
    }

    static String kind(int v) {
        return "i"; // CAUSE: "i" -> "I"
    }

    static String kind(long v) { // NOT
        return "l"; // EDIT: "l" -> "L"
    }

    static void other() {
        kind(1L);
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
