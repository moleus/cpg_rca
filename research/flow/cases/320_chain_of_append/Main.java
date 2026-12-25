public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        StringBuilder sb = new StringBuilder();
        sb.append("x").append(source());
        LOG.info(sb.toString()); // LOG
        ping();
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
