public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Server server = new Server();
        LOG.info("limit " + server.limit); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Server {
    int limit;

    {
        limit = Config.limit();
    }
}

class Config {
    static int limit() {
        return 30; // CAUSE: return 30 -> return 40
    }
}
