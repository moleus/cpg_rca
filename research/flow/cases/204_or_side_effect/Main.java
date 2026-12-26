public class Main {
    static final Logger LOG = new Logger();
    static String state = "empty";

    public static void main(String[] args) {
        if (cached() || load()) {
            ping();
        }
        LOG.info(state); // LOG
        ping();
    }

    static boolean cached() {
        return false; // CAUSE: return false -> return true
    }

    static boolean load() {
        state = "loaded";
        return true;
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
