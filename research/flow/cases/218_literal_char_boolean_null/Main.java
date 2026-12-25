public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(kind('x') + kind(true) + kind(null)); // LOG
        kind(1);
        ping();
    }

    static String kind(char v) {
        return "c"; // CAUSE: "c" -> "C"
    }

    static String kind(boolean v) {
        return "b"; // CAUSE: "b" -> "B"
    }

    static String kind(String v) {
        return "s"; // CAUSE: "s" -> "S"
    }

    static String kind(int v) { // NOT
        return "i"; // EDIT: "i" -> "I"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
