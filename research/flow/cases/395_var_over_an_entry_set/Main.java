import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Map<String, Item> items = new HashMap<>();
        items.put("k", new Item());
        for (var e : items.entrySet()) {
            LOG.info(e.getValue().label()); // LOG
        }
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    Part getValue() {
        return new Part();
    }

    String label() {
        return "a"; // CAUSE: "a" -> "b"
    }
}

class Part {
    String label() {
        return "part";
    }
}
