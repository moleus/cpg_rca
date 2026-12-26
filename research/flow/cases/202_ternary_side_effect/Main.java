public class Main {
    static final Logger LOG = new Logger();
    static String state = "empty";

    public static void main(String[] args) {
        int result = enabled() ? record() : 0;
        LOG.info(state); // LOG
        ping();
    }

    static boolean enabled() {
        return true; // CAUSE: return true -> return false
    }

    static int record() {
        state = "recorded";
        return 1;
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
