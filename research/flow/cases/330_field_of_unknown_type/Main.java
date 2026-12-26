import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<Item> items = List.of(new Item());
        items.get(0).fill();
        show(items);
        ping();
    }

    static void show(List<Item> items) {
        LOG.info(Collections.max(items).text); // LOG
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item implements Comparable<Item> {
    String text = "";

    void fill() {
        text = source();
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    public int compareTo(Item o) {
        return 0;
    }
}
