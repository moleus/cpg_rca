import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<String> items = new ArrayList<>(List.of("b", "a"));
        LOG.info("" + Collections.max(items, new Order())); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Order implements Comparator<String> {
    public int compare(String a, String b) {
        return a.compareTo(b); // CAUSE: a.compareTo(b) -> b.compareTo(a)
    }

    @Override
    public String toString() {
        return "order";
    }
}
