import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<Item> items = new ArrayList<>(List.of(new Item(2), new Item(1)));
        Collections.sort(items);
        LOG.info("first " + items.get(0).size); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item implements Comparable<Item>, java.io.Serializable {
    final int size;

    Item(int size) {
        this.size = size;
    }

    public int compareTo(Item other) {
        return size - other.size; // CAUSE: size - other.size -> other.size - size
    }

    Object writeReplace() { // NOT
        return this; // EDIT: return this -> return null
    }
}
