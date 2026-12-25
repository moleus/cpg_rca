import java.util.*;

public class Main {
    static final Logger LOG = new Logger();
    static final List<String> items = new ArrayList<>();

    public static void main(String[] args) {
        store();
        LOG.info("items " + items); // LOG
        ping();
    }

    static void store() {
        (/* shared */ items).add(source());
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
