public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String state = "new";
        try {
            state = "run";
        } finally {
            state = state + mark();
        }
        LOG.info(state); // LOG
        ping();
    }

    static String mark() {
        return "!"; // CAUSE: "!" -> "?"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
