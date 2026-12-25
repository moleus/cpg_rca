import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Buffer b = new Buffer();
        b.add();
        LOG.info("" + b.all); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Buffer {
    final List<String> all = new ArrayList<>();
    List<String> current = all;

    void add() {
        current.add(source());
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
