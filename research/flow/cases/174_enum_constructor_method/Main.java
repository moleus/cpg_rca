public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info("limit " + Level.HIGH.limit()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

enum Level {
    LOW(1),
    HIGH(Config.high());

    private final int limit;

    Level(int limit) {
        this.limit = limit;
    }

    int limit() {
        return limit;
    }
}

class Config {
    static int high() {
        return 90; // CAUSE: return 90 -> return 80
    }
}
