public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        new Server();
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Server {
    {
        Config.prepare();
    }

    Server() {
        Main.LOG.info("limit " + Config.limit); // LOG
    }
}

class Config {
    static int limit;

    static void prepare() {
        limit = 30; // CAUSE: = 30 -> = 40
    }
}
