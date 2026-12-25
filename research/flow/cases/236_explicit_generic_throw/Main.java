import java.io.IOException;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        try {
            outer();
        } catch (IOException e) {
            LOG.info(e.getMessage()); // LOG
        }
        ping();
    }

    static void outer() throws IOException {
        inner();
    }

    static void inner() throws IOException {
        throw new IOException("no " + target()); // CAUSE: "no " -> "bad "
    }

    static String target() {
        return "disk"; // CAUSE: "disk" -> "net"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
