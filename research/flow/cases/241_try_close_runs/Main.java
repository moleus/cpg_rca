public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        if (enabled()) {
            try (Door door = new Door()) {
                ping();
            }
        }
        ping();
    }

    static boolean enabled() {
        return true; // CAUSE: return true -> return false
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Door implements AutoCloseable {
    public void close() {
        Main.LOG.info("closed"); // LOG
    }
}
