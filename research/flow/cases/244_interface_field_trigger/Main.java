public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        if (enabled()) {
            int limit = Defaults.LIMIT;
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

interface Defaults {
    int LIMIT = Config.read();
}

class Config {
    static int read() {
        Main.LOG.info("read"); // LOG
        return 30;
    }
}
