public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(new Pair("x", "y").last()); // LOG
        ping();
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

record Pair(String a, String last) {
    Pair {
        last = last + source();
    }

    static String source() {
        return Main.source();
    }
}
