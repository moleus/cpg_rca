import java.util.*;
import java.util.stream.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<Item> items = new ArrayList<>();
        items.add(new Item());
        rename(items.get(0));
        String all = items.stream().map(Item::label).collect(Collectors.joining());
        LOG.info(all); // LOG
        ping();
    }

    static void rename(Item item) {
        item.name = source();
    }

    static String source() {
        return "ann"; // CAUSE: "ann" -> "bob"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    String name = "none";

    String label() {
        return "<" + name + ">";
    }
}
