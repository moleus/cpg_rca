public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String state = "none";
        switch (code()) {
            case 1 -> state = first();
            case 2 -> state = second();
            default -> {
            }
        }
        LOG.info(state); // LOG
        ping();
    }

    static int code() {
        return 2; // CAUSE: return 2 -> return 1
    }

    static String first() {
        return "one";
    }

    static String second() {
        return "two"; // CAUSE: "two" -> "deux"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
