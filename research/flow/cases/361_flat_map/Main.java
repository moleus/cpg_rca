import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<Order> orders = List.of(new Order());
        orders.stream().flatMap(o -> o.items().stream()).forEach(i -> LOG.info(i.label())); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Order {
    List<Item> items() {
        return List.of(new Item());
    }
}

class Item {
    String label() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
