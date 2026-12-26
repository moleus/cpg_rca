import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<String> items = new ArrayList<>(List.of("a", "b", "c"));
        Collections.swap(items, 0, source());
        LOG.info("" + items); // LOG
        ping();
    }

    static int source() {
        return 1; // CAUSE: 1 -> 2
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
