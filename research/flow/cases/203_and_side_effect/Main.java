public class Main {
    static final Logger LOG = new Logger();
    static String state = "empty";

    public static void main(String[] args) {
        boolean result = enabled() && record();
        LOG.info(state); // LOG
        ping();
    }

    static boolean enabled() {
        return true; // CAUSE: return true -> return false
    }

    static boolean record() {
        state = "recorded";
        return true;
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
