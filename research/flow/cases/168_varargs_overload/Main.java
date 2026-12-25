public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(pick(1) + " " + pick(1, 2)); // LOG
        pick("x");
        ping();
    }

    static String pick(int a) {
        return "one"; // CAUSE: "one" -> "uno"
    }

    static String pick(int... a) {
        return "many"; // CAUSE: "many" -> "lots"
    }

    static String pick(String s) { // NOT
        return s; // EDIT: return s -> return s + s
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
