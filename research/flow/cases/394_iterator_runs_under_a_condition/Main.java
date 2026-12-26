import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Rows rows = new Rows();
        if (enabled()) {
            for (String x : rows) {
                ping();
            }
        }
    }

    static boolean enabled() {
        return true; // CAUSE: true -> false
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Rows implements Iterable<String> {
    public Iterator<String> iterator() {
        Main.LOG.info("read"); // LOG
        return List.of("a").iterator();
    }
}
