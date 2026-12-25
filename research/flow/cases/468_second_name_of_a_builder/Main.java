public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        StringBuilder all = new StringBuilder();
        StringBuilder tail = all.append("x").append("y");
        tail.append(value());
        LOG.info(all.toString()); // LOG
        ping();
    }

    static String value() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
