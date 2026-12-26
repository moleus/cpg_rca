public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        if (enabled()) {
            Registry.touch();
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

class Registry {
    static {
        Main.LOG.info("loaded"); // LOG
    }

    static void touch() {
    }
}
