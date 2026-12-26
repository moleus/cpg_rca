import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<String> items = new ArrayList<>(List.of("a", "b"));
        Collections.swap(items, 0, other());
        LOG.info(items.get(0)); // LOG
        ping();
    }

    static int other() {
        return 1; // CAUSE: 1 -> 0
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
