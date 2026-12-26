public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Server server = new Server();
        LOG.info(server.show(level())); // LOG
        ping();
    }

    static int level() {
        return 2; // CAUSE: return 2 -> return 3
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Server {
    String show(Server this, int level) {
        return "level " + level;
    }
}
