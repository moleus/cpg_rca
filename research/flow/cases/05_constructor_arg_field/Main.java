public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Server server = build();
        server.start();
        LOG.info("data dir " + server.dataDir()); // LOG
    }

    static Server build() {
        return new Server("/var/zk", 2181); // CAUSE: "/var/zk" -> "/tmp/zk"
    }
}

class Server {
    private final String dir;
    private final int port;
    private boolean started;

    Server(String dir, int port) {
        this.dir = dir;
        this.port = port;
    }

    void start() { // NOT
        started = true; // EDIT: true -> false
    }

    String dataDir() {
        return dir;
    }
}
