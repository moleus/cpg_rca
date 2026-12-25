import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<Item> items = new ArrayList<>(List.of(new Item()));
        LOG.info(items.remove(0).label()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    String label() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
