import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<Object> items = new ArrayList<>();
        items.add(new Item());
        LOG.info("all " + items); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    public String toString() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
