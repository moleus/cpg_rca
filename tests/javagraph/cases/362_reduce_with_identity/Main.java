import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<Item> items = List.of(new Item());
        LOG.info(items.stream().reduce(new Item(), Item::plus).label()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    Item plus(Item other) {
        return this;
    }

    String label() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
