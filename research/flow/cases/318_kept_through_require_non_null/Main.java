import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<String> row = new ArrayList<>();
        Holder h = new Holder(row);
        h.put();
        LOG.info("" + row); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Holder {
    private final List<String> items;

    Holder(List<String> items) {
        this.items = Objects.requireNonNull(items);
    }

    void put() {
        items.add(source());
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
