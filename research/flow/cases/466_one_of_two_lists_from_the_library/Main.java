import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<String> items = new ArrayList<>();
        List<String> same = Objects.requireNonNullElse(items, new ArrayList<>());
        same.add(value());
        LOG.info(items.get(0)); // LOG
        ping();
    }

    static String value() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
