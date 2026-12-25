import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class Main {
    static final Logger LOG = new Logger();
    static String state = "";

    public static void main(String[] args) {
        List<Item> items = new ArrayList<>();
        items.add(new Item(2));
        items.add(new Item(1));
        Collections.sort(items);
        LOG.info("first " + Collections.min(items).v); // LOG
    }
}

class Item implements Comparable<Item> {
    final int v;

    Item(int v) {
        this.v = v;
    }

    public int compareTo(Item other) {
        return v - other.v; // CAUSE: v - other.v -> other.v - v
    }

    public int purge() { // NOT
        return 0; // EDIT: return 0 -> return 1
    }
}
