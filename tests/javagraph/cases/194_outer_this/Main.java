public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Server server = new Server();
        server.configure();
        server.new Session().show();
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Server {
    String name = "none";

    void configure() {
        name = "main"; // CAUSE: "main" -> "standby"
    }

    class Session {
        String name = "session";

        void show() {
            Main.LOG.info(Server.this.name); // LOG
        }
    }
}
