import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<String> row = new ArrayList<>();
        Registry.add(row);
        Registry.fill();
        show(row);
        ping();
    }

    static void show(List<String> row) {
        LOG.info("" + row); // LOG
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Registry {
    static final List<List<String>> ALL = new ArrayList<>();

    static void add(List<String> row) {
        ALL.add(row);
    }

    static void fill() {
        ALL.get(0).add(source());
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
