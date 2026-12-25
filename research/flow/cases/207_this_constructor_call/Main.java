public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Server server = new Server();
        LOG.info("port " + server.port); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Server {
    final int port;

    Server() {
        this(Config.port());
    }

    Server(int port) {
        this.port = port;
    }
}

class Config {
    static int port() {
        return 80; // CAUSE: return 80 -> return 81
    }
}
