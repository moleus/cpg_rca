import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Map<String, Integer> sizes = new TreeMap<>();
        fill(sizes);
        sizes.forEach((name, size) -> LOG.info(name + size)); // LOG
        ping();
    }

    static void fill(Map<String, Integer> sizes) {
        sizes.put("a", size());
    }

    static int size() {
        return 2; // CAUSE: return 2 -> return 3
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
