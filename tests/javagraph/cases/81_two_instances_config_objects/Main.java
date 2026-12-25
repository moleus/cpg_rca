public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Server primary = new Server(makeTimeout());
        Server standby = new Server(makeStandbyTimeout());
        standby.touch();
        LOG.info("primary timeout " + primary.timeout); // LOG
    }

    static int makeTimeout() {
        return 30; // CAUSE: 30 -> 31
    }

    static int makeStandbyTimeout() { // NOT
        return 90; // EDIT: 90 -> 91
    }
}

class Server {
    final int timeout;
    int touched;

    Server(int timeout) {
        this.timeout = timeout;
    }

    void touch() { // NOT
        touched++; // EDIT: touched++ -> touched--
    }
}
