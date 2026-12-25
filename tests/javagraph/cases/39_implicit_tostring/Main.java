public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Endpoint endpoint = new Endpoint("zk1", 2181);
        endpoint.connect();
        LOG.info("connecting to " + endpoint); // LOG
    }
}

class Endpoint {
    private final String host;
    private final int port;
    private boolean connected;

    Endpoint(String host, int port) {
        this.host = host;
        this.port = port;
    }

    void connect() { // NOT
        connected = true; // EDIT: true -> false
    }

    @Override
    public String toString() {
        return host + ":" + port; // CAUSE: ":" -> "/"
    }
}
