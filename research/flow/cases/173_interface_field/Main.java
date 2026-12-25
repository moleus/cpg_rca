public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info("limit " + Defaults.LIMIT); // LOG
        ping();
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
        return 30; // CAUSE: return 30 -> return 40
    }
}
