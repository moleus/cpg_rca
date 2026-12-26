public class Main {
    static final Logger LOG = new Logger();
    static String state = "off";

    public static void main(String[] args) {
        Runnable task = () -> state = "on";
        if (enabled()) {
            task.run();
        }
        show();
        ping();
    }

    static void show() {
        LOG.info(state); // LOG
    }

    static boolean enabled() {
        return true; // CAUSE: true -> false
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
