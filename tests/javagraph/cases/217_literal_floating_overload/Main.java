public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(kind(1e3) + kind(0x1p3)); // LOG
        kind(1f);
        ping();
    }

    static String kind(float v) { // NOT
        return "f"; // EDIT: "f" -> "F"
    }

    static String kind(double v) {
        return "d"; // CAUSE: "d" -> "D"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
